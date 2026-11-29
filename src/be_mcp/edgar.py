"""SEC EDGAR connector: public company data fetched at run time, on the user's machine.

Nothing is bundled. Every figure comes from the SEC's public APIs at the moment a tool is called:

* ``https://www.sec.gov/files/company_tickers.json``      ticker / name -> CIK
* ``https://data.sec.gov/submissions/CIK##########.json``  company profile + recent filings
* ``https://data.sec.gov/api/xbrl/companyfacts/CIK##########.json``  XBRL figures from filings

The SEC asks every automated client to identify itself with a User-Agent that includes a contact
(https://www.sec.gov/os/accessing-edgar-data) and to stay under 10 requests per second. Set
``BE_MCP_SEC_USER_AGENT`` to something like ``"Jane Doe jane@yourcompany.com"``. The connector refuses to call
the SEC without it, keeps an in-memory cache (no files written) and spaces requests at least 120 ms apart.
"""
from __future__ import annotations

import datetime as _dt
import gzip
import json
import os
import threading
import time
import urllib.error
import urllib.request
from typing import Any, Callable, Dict, List, Optional, Tuple

TICKERS_URL = "https://www.sec.gov/files/company_tickers.json"
SUBMISSIONS_URL = "https://data.sec.gov/submissions/CIK{cik:010d}.json"
FACTS_URL = "https://data.sec.gov/api/xbrl/companyfacts/CIK{cik:010d}.json"
ARCHIVE_URL = "https://www.sec.gov/Archives/edgar/data/{cik}/{acc}/"
UA_ENV = "BE_MCP_SEC_USER_AGENT"
UA_PLACEHOLDER = "Your Name you@example.com"
MIN_INTERVAL = 0.12
CACHE_TTL = 3600.0

Fetcher = Callable[[str, str], bytes]


class EdgarError(RuntimeError):
    """A problem the model should explain to the user (missing User-Agent, unknown company, SEC error)."""


# Metric -> candidate us-gaap concepts (first that has data wins; the most recent one if several do).
METRICS: Dict[str, Dict[str, Any]] = {
    "revenue": {"kind": "duration", "concepts": [
        "RevenueFromContractWithCustomerExcludingAssessedTax", "Revenues", "SalesRevenueNet",
        "RevenueFromContractWithCustomerIncludingAssessedTax"], "label": "Revenue"},
    "gross_profit": {"kind": "duration", "concepts": ["GrossProfit"], "label": "Gross profit"},
    "operating_income": {"kind": "duration", "concepts": ["OperatingIncomeLoss"], "label": "Operating income"},
    "net_income": {"kind": "duration", "concepts": ["NetIncomeLoss"], "label": "Net income"},
    "rd_expense": {"kind": "duration", "concepts": ["ResearchAndDevelopmentExpense",
                                                     "ResearchAndDevelopmentExpenseExcludingAcquiredInProcessCost"],
                   "label": "R&D expense"},
    "capex": {"kind": "duration", "concepts": ["PaymentsToAcquirePropertyPlantAndEquipment",
                                               "PaymentsToAcquireProductiveAssets"],
              "label": "Capital expenditure (cash paid for property and equipment)"},
    "operating_cash_flow": {"kind": "duration", "concepts": ["NetCashProvidedByUsedInOperatingActivities"],
                            "label": "Operating cash flow"},
    "cash": {"kind": "instant", "concepts": ["CashAndCashEquivalentsAtCarryingValue"], "label": "Cash and equivalents"},
    "long_term_debt": {"kind": "instant", "concepts": ["LongTermDebtNoncurrent", "LongTermDebt"],
                       "label": "Long-term debt"},
    "rpo": {"kind": "instant", "concepts": ["RevenueRemainingPerformanceObligation"],
            "label": "Remaining performance obligations (contracted, not yet recognised revenue)"},
    "finance_lease_liability": {"kind": "instant", "concepts": ["FinanceLeaseLiability"],
                                "label": "Finance lease liabilities"},
}
DEFAULT_METRICS = ["revenue", "gross_profit", "operating_income", "net_income", "capex", "operating_cash_flow", "rpo"]
ANNUAL_FORMS = {"10-K", "10-K/A", "20-F", "20-F/A", "40-F", "40-F/A", "10-KT"}
# Only financial reports count: proxy statements (DEF 14A pay-versus-performance tables) and registration
# statements also tag figures like NetIncomeLoss and would otherwise win as the "latest filed".
REPORT_FORMS = ANNUAL_FORMS | {"10-Q", "10-Q/A", "10-QT", "6-K", "6-K/A"}

# Public meanings of Form 8-K item numbers (SEC Form 8-K General Instructions).
EIGHT_K_ITEMS = {
    "1.01": "Entry into a material definitive agreement", "1.02": "Termination of a material definitive agreement",
    "1.05": "Material cybersecurity incident", "2.01": "Completion of an acquisition or disposition",
    "2.02": "Results of operations (earnings)", "2.03": "Creation of a direct financial obligation",
    "2.05": "Exit or restructuring costs", "2.06": "Material impairments",
    "3.01": "Delisting notice", "3.02": "Unregistered sale of equity", "4.01": "Change of auditor",
    "4.02": "Non-reliance on previous financial statements", "5.01": "Change in control",
    "5.02": "Director or officer departure / appointment / compensation", "5.03": "Charter or bylaw amendment",
    "5.07": "Shareholder vote results", "7.01": "Regulation FD disclosure", "8.01": "Other events",
    "9.01": "Financial statements and exhibits",
}


def _http_fetch(url: str, user_agent: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": user_agent, "Accept-Encoding": "gzip",
                                               "Accept": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            raw = r.read()
            if r.headers.get("Content-Encoding") == "gzip":
                raw = gzip.decompress(raw)
            return raw
    except urllib.error.HTTPError as e:
        if e.code == 404:
            raise EdgarError(f"SEC returned 404 for {url}: the company may not file XBRL data with the SEC.")
        if e.code in (403, 429):
            raise EdgarError(f"SEC refused the request ({e.code}). Check that {UA_ENV} names you and a real contact "
                             "email, and slow down; the SEC allows at most 10 requests per second.")
        raise EdgarError(f"SEC error {e.code} for {url}")
    except urllib.error.URLError as e:
        raise EdgarError(f"Could not reach the SEC ({e.reason}). EDGAR tools need an internet connection.")


class EdgarClient:
    """Small EDGAR client. ``fetch`` is injectable so tests run offline on saved public responses."""

    def __init__(self, user_agent: Optional[str] = None, fetch: Optional[Fetcher] = None) -> None:
        self.user_agent = (user_agent if user_agent is not None else os.environ.get(UA_ENV, "")).strip()
        self._fetch = fetch or _http_fetch
        self._cache: Dict[str, Tuple[float, Any]] = {}
        self._lock = threading.Lock()
        self._last = 0.0

    @property
    def offline(self) -> bool:
        return os.environ.get("BE_MCP_OFFLINE", "").strip() in ("1", "true", "yes")

    def _get_json(self, url: str) -> Any:
        now = time.time()
        hit = self._cache.get(url)
        if hit and now - hit[0] < CACHE_TTL:
            return hit[1]
        if self.offline:
            raise EdgarError("BE_MCP_OFFLINE is set, so EDGAR tools are disabled. The framework tools still work.")
        if not self.user_agent or self.user_agent == UA_PLACEHOLDER:
            raise EdgarError(f"Set {UA_ENV} to your name and contact email (for example \"Jane Doe jane@company.com\") "
                             "in the MCP server's env. The SEC requires it for automated access. See the README.")
        with self._lock:
            wait = MIN_INTERVAL - (time.time() - self._last)
            if wait > 0:
                time.sleep(wait)
            self._last = time.time()
        raw = self._fetch(url, self.user_agent)
        try:
            data = json.loads(raw.decode("utf-8"))
        except ValueError:
            raise EdgarError(f"SEC returned something that is not JSON for {url}")
        self._cache[url] = (time.time(), data)
        return data

    # -- lookups -------------------------------------------------------------------------------------------------

    def search(self, query: str, limit: int = 10) -> List[Dict[str, Any]]:
        q = query.strip()
        if not q:
            raise EdgarError("Give a ticker, a company name or a CIK.")
        rows = list(self._get_json(TICKERS_URL).values())
        if q.isdigit():
            cik = int(q)
            return [_row(r) for r in rows if int(r["cik_str"]) == cik][:limit] or [{"cik": cik, "ticker": None, "name": None}]
        up = q.upper()
        exact = [r for r in rows if r["ticker"].upper() == up]
        low = q.lower()
        named = [r for r in rows if low in r["title"].lower() and r not in exact]
        named.sort(key=lambda r: (not r["title"].lower().startswith(low), len(r["title"])))
        seen, out = set(), []
        for r in exact + named:
            key = (r["cik_str"], r["ticker"])
            if key not in seen:
                seen.add(key)
                out.append(_row(r))
        return out[:limit]

    def resolve(self, company: str) -> Dict[str, Any]:
        hits = self.search(company, 5)
        if not hits:
            raise EdgarError(f"No SEC registrant matches '{company}'. Try the ticker or the legal name; "
                             "private companies do not file with the SEC.")
        return hits[0]

    def filings(self, company: str, forms: Optional[List[str]] = None, limit: int = 20) -> Dict[str, Any]:
        who = self.resolve(company)
        cik = int(who["cik"])
        sub = self._get_json(SUBMISSIONS_URL.format(cik=cik))
        r = sub.get("filings", {}).get("recent", {})
        want = {f.upper() for f in forms} if forms else None
        out = []
        for i, form in enumerate(r.get("form", [])):
            if want and form.upper() not in want:
                continue
            acc = r["accessionNumber"][i]
            folder = ARCHIVE_URL.format(cik=cik, acc=acc.replace("-", ""))
            doc = r.get("primaryDocument", [""] * (i + 1))[i]
            item = {"form": form, "filed": r["filingDate"][i], "period": r.get("reportDate", [""] * (i + 1))[i] or None,
                    "accession": acc, "url": folder + doc if doc else folder, "index_url": folder,
                    "description": (r.get("primaryDocDescription", [""] * (i + 1))[i] or None)}
            items = (r.get("items", [""] * (i + 1))[i] or "").strip()
            if items:
                item["items"] = [{"item": it, "meaning": EIGHT_K_ITEMS.get(it, "see Form 8-K instructions")}
                                 for it in items.split(",") if it]
            out.append(item)
            if len(out) >= limit:
                break
        profile = {k: sub.get(k) for k in ("name", "tickers", "exchanges", "sic", "sicDescription", "fiscalYearEnd",
                                           "stateOfIncorporation", "website", "investorWebsite")}
        profile["cik"] = cik
        return {"company": profile, "filings": out,
                "source": {"url": SUBMISSIONS_URL.format(cik=cik), "publisher": "U.S. SEC EDGAR",
                           "fetched_at": _now()}}

    def financials(self, company: str, metrics: Optional[List[str]] = None, period: str = "annual",
                   limit: int = 5) -> Dict[str, Any]:
        if period not in ("annual", "quarterly"):
            raise EdgarError("period must be 'annual' or 'quarterly'")
        metrics = metrics or DEFAULT_METRICS
        bad = [m for m in metrics if m not in METRICS]
        if bad:
            raise EdgarError(f"Unknown metric(s) {bad}. Available: {', '.join(METRICS)}")
        who = self.resolve(company)
        cik = int(who["cik"])
        facts = self._get_json(FACTS_URL.format(cik=cik))
        gaap = facts.get("facts", {}).get("us-gaap", {})
        series: Dict[str, Any] = {}
        missing = []
        for m in metrics:
            spec = METRICS[m]
            best: Optional[Tuple[str, str, List[Dict[str, Any]]]] = None
            for concept in spec["concepts"]:
                units = gaap.get(concept, {}).get("units", {})
                if "USD" not in units:
                    continue
                pts = _pick(units["USD"], spec["kind"], period)
                if pts and (best is None or pts[0]["end"] > best[2][0]["end"]):
                    best = (concept, "USD", pts)
            if not best:
                missing.append(m)
                continue
            concept, unit, pts = best
            series[m] = {"label": spec["label"], "xbrl_concept": "us-gaap:" + concept, "unit": unit,
                         "values": [_cite(p, cik) for p in pts[:limit]]}
        return {"company": {"name": facts.get("entityName"), "cik": cik, "ticker": who.get("ticker")},
                "period": period, "series": series, "not_reported": missing,
                "derived": _derive(series, period),
                "source": {"url": FACTS_URL.format(cik=cik), "publisher": "U.S. SEC EDGAR (XBRL company facts)",
                           "fetched_at": _now()},
                "notes": ["Figures are as tagged by the company in its filings; each value links to the filing.",
                          "'derived' values are arithmetic done by be-mcp on those SEC figures at run time.",
                          "Quarterly series skip fiscal Q4: companies report it only inside the annual 10-K."]}


def _row(r: Dict[str, Any]) -> Dict[str, Any]:
    return {"cik": int(r["cik_str"]), "ticker": r["ticker"], "name": r["title"]}


def _now() -> str:
    return _dt.datetime.now(_dt.timezone.utc).replace(microsecond=0).isoformat()


def _days(a: str, b: str) -> int:
    return (_dt.date.fromisoformat(b) - _dt.date.fromisoformat(a)).days


def _pick(points: List[Dict[str, Any]], kind: str, period: str) -> List[Dict[str, Any]]:
    """Keep one value per period (the latest filed, so restatements win), newest period first."""
    keep: Dict[Tuple[Optional[str], str], Dict[str, Any]] = {}
    for p in points:
        if "end" not in p or "val" not in p or p.get("form") not in REPORT_FORMS:
            continue
        if kind == "duration":
            if "start" not in p:
                continue
            d = _days(p["start"], p["end"])
            if period == "annual" and not (350 <= d <= 380):
                continue
            if period == "quarterly" and not (80 <= d <= 100):
                continue
        else:
            if period == "annual" and p.get("form") not in ANNUAL_FORMS:
                continue
        key = (p.get("start") if kind == "duration" else None, p["end"])
        if key not in keep or p.get("filed", "") > keep[key].get("filed", ""):
            keep[key] = p
    return sorted(keep.values(), key=lambda p: p["end"], reverse=True)


def _cite(p: Dict[str, Any], cik: int) -> Dict[str, Any]:
    acc = p.get("accn", "")
    out = {"start": p.get("start"), "end": p["end"], "value": p["val"], "form": p.get("form"),
           "fiscal_year": p.get("fy"), "fiscal_period": p.get("fp"), "filed": p.get("filed"), "accession": acc,
           "filing_url": ARCHIVE_URL.format(cik=cik, acc=acc.replace("-", "")) if acc else None}
    if out["start"] is None:
        del out["start"]
    return out


def _derive(series: Dict[str, Any], period: str) -> Dict[str, Any]:
    def by_end(m: str) -> Dict[str, float]:
        return {v["end"]: v["value"] for v in series.get(m, {}).get("values", [])}

    rev = by_end("revenue")
    out: Dict[str, Any] = {}
    for m, name in (("gross_profit", "gross_margin_pct"), ("operating_income", "operating_margin_pct"),
                    ("net_income", "net_margin_pct"), ("capex", "capex_to_revenue_pct"),
                    ("rd_expense", "rd_to_revenue_pct")):
        num = by_end(m)
        vals = [{"end": e, "value": round(100.0 * num[e] / rev[e], 1)} for e in sorted(num, reverse=True)
                if e in rev and rev[e]]
        if vals:
            out[name] = vals
    ocf, capex = by_end("operating_cash_flow"), by_end("capex")
    fcf = [{"end": e, "value": ocf[e] - capex[e]} for e in sorted(ocf, reverse=True) if e in capex]
    if fcf:
        out["free_cash_flow"] = fcf
    growth = []
    ends = sorted(rev, reverse=True)
    for e in ends:
        prior = [p for p in ends if 350 <= _days(p, e) <= 380]
        if prior and rev[prior[0]]:
            growth.append({"end": e, "vs": prior[0], "value": round(100.0 * (rev[e] / rev[prior[0]] - 1), 1)})
    if growth:
        out["revenue_growth_yoy_pct"] = growth
    if out:
        out["method"] = ("margins = metric / revenue for the same period; free cash flow = operating cash flow - capex; "
                         "growth = revenue vs the period ending about one year earlier")
    return out
