"""Tool definitions (what the model sees) and dispatch.

Three groups:
* framework tools: The Business Engineer's analysis method, offline, on what the user provides;
* EDGAR tools: an SEC EDGAR connector that fetches filings at run time on the user's machine (needs BE_MCP_SEC_USER_AGENT);
* members tier: a stub that says the Business Engineer live dataset is coming soon. It returns no data.
"""
from __future__ import annotations

from typing import Any, Callable, Dict, List

from . import frameworks as fw
from .edgar import DEFAULT_METRICS, METRICS, EdgarClient, EdgarError
from .live import members_status

READ_ONLY = {"readOnlyHint": True, "destructiveHint": False, "idempotentHint": True}


class ToolError(Exception):
    """Reported to the model as a tool result with isError=true, so it can correct the call."""


def _obj(props: Dict[str, Any], required: List[str] = ()) -> Dict[str, Any]:
    return {"type": "object", "properties": props, "required": list(required), "additionalProperties": False}


S = {"type": "string"}
N = {"type": "number"}
FREE_OBJ = {"type": "object", "additionalProperties": True}

VTDF_BLOCK = lambda fields, desc: {"type": "object", "description": desc, "additionalProperties": True,  # noqa: E731
                                   "properties": {f: {"type": "string"} for f in fields}}

NODE_PROP = {"description": "Either a status string (blank, draft, signed) or {text, status, owner}. Signed needs an owner.",
             "anyOf": [{"type": "string"}, {"type": "object", "properties": {
                 "text": S, "status": {"type": "string", "enum": ["blank", "draft", "signed"]}, "owner": S},
                 "additionalProperties": True}]}
NODES_SCHEMA = {"type": "object", "additionalProperties": False, "description": "The twelve nodes, any subset.",
                "properties": {k: NODE_PROP for k in fw.NODE_KEYS}}

TOOLS: Dict[str, Dict[str, Any]] = {
    # ---------------------------------------------------------------- framework tools (offline)
    "business_model_map": {
        "title": "Business model map (VTDF)",
        "description": "Build a VTDF business model canvas (Value, Technology, Distribution, Financial) from what the "
                       "user tells you or what a filing says. Returns the four blocks, missing fields with the question "
                       "to ask, and consistency checks (own vs rent, rented distribution, AI cost vs pricing unit). "
                       "Pass only what you know; leave the rest out and ask the user. For a listed company, get the "
                       "numbers from edgar_financials and pass them in 'figures'.",
        "inputSchema": _obj({
            "business": {"type": "string", "description": "Name or one-line description of the business"},
            "value": VTDF_BLOCK([f for f, _ in fw.VTDF[0][3]], "customer, problem, value_proposition, alternatives, why_now"),
            "technology": VTDF_BLOCK([f for f, _ in fw.VTDF[1][3]], "core_technology, owned, rented, ai_role"),
            "distribution": VTDF_BLOCK([f for f, _ in fw.VTDF[2][3]],
                                       "channels, acquisition_motion, relationship_owner, platform_dependencies"),
            "financial": VTDF_BLOCK([f for f, _ in fw.VTDF[3][3]],
                                    "revenue_model, pricing, cost_structure, capital_intensity, key_metrics"),
            "figures": {"type": "object", "additionalProperties": {"type": "number"},
                        "description": "Optional numbers for one period, e.g. {revenue, gross_profit, operating_income, capex}"},
        }, ["business"]),
        "fn": lambda a, c: fw.business_model_map(**a)},
    "ai_value_chain": {
        "title": "AI value chain",
        "description": "Map a market onto the eight layers of the AI value chain (energy, infrastructure, silicon, "
                       "compute, models, platforms, applications, distribution) and show where the money pools. Pass "
                       "players with their layer and, if known, revenue and operating income for the same period "
                       "(from edgar_financials for listed companies, or the user's numbers); the tool computes each "
                       "layer's share of revenue, share of profit and capture ratio. Without figures it returns the map "
                       "and the questions to ask.",
        "inputSchema": _obj({
            "market": {"type": "string", "description": "The market, e.g. 'AI infrastructure' or 'AI coding tools'"},
            "players": {"type": "array", "items": _obj({
                "name": S, "layer": {"type": "string", "enum": fw._LAYER_KEYS}, "revenue": N,
                "operating_income": N, "capex": N,
                "source": {"type": "string", "description": "Where the figures came from (filing URL)"}}, ["name", "layer"])},
            "constrained_layer": {"type": "string", "enum": fw._LAYER_KEYS,
                                  "description": "The layer you believe is the bottleneck today, if any"},
        }, ["market"]),
        "fn": lambda a, c: fw.ai_value_chain(**a)},
    "moat_check": {
        "title": "Moat check",
        "description": "Run the daily-mechanism test on what a business says protects it. For each claimed moat give "
                       "the mechanism (the recurring operation whose by-product is defensibility), the evidence (the "
                       "number that rises as it runs) and whether the business owns what it depends on. Verdicts: "
                       "compounding, unproven, metaphor, retired (no longer a moat: model quality, feature velocity, "
                       "raw data volume...), rented.",
        "inputSchema": _obj({
            "business": S,
            "claims": {"type": "array", "minItems": 1, "items": _obj({
                "moat": {"type": "string", "description": "The claim, e.g. 'our proprietary data'"},
                "mechanism": {"type": "string", "description": "What happens every day / every customer that strengthens it"},
                "evidence": {"type": "string", "description": "The number that shows it accrues"},
                "type": {"type": "string", "enum": list(fw.MOAT_TYPES)},
                "owned": {"type": "boolean", "description": "false if it depends on something rented"}}, ["moat"])},
        }, ["business", "claims"]),
        "fn": lambda a, c: fw.moat_check(**a)},
    "work_loop_canvas": {
        "title": "Work Loop Canvas",
        "description": "Map one business process (a work loop: one outcome, owned end to end) for AI with the Work Loop "
                       "Canvas: twelve nodes filled in order (outcome, compensations, rules, context, actions, decisions, "
                       "junctions, exceptions, handoffs, standard, people, economics). Returns the canvas with statuses, "
                       "readiness out of 24, the Scale Gate reached and what blocks the next one, and decision classes. "
                       "Call with only 'process' to get the blank canvas and the 90-minute session agenda.",
        "inputSchema": _obj({
            "process": {"type": "string", "description": "e.g. 'invoice approval' or 'claims assessment'"},
            "nodes": NODES_SCHEMA,
            "decisions": {"type": "array", "items": _obj({
                "decision": S, "class": {"type": "string", "enum": list(fw.DECISION_CLASSES)},
                "junction": {"type": "string", "description": "For consequential: who decides, what they see, how to reverse"},
                "settle_with": {"type": "string", "description": "For contested: who can settle it"}}, ["decision", "class"])},
        }, ["process"]),
        "fn": lambda a, c: fw.work_loop_canvas(**a)},
    "scale_gates": {
        "title": "Scale Gates and Work Loop Map",
        "description": "Gate check and portfolio view for one or more work loops: for each loop the gate it has really "
                       "reached (G0 Mapped to G4 Core), the nodes blocking the next gate, readiness, and its quadrant on "
                       "the Work Loop Map (value x readiness), plus a recommended sequence. A loop with a contested "
                       "decision open cannot pass G1.",
        "inputSchema": _obj({"loops": {"type": "array", "minItems": 1, "items": _obj({
            "name": S, "value": {"type": "number", "minimum": 1, "maximum": 5, "description": "Value to the core, 1-5"},
            "nodes": NODES_SCHEMA, "contested_decisions": {"type": "integer", "minimum": 0},
            "handoffs_to": {"type": "array", "items": S}}, ["name"])}}, ["loops"]),
        "fn": lambda a, c: fw.scale_gates(**a)},
    "unit_economics": {
        "title": "Unit economics calculator",
        "description": "Compute unit economics from the user's numbers: contribution per month and margin (including AI "
                       "inference cost), LTV, LTV/CAC, CAC payback; or cost per accepted outcome for an AI work loop "
                       "(cost per attempt / acceptance rate) against a measured baseline. States its assumptions. "
                       "Never invent inputs: ask the user for the ones that are missing.",
        "inputSchema": _obj({
            "price_per_month": N, "gross_margin_pct": N, "cost_to_serve_per_month": N, "ai_cost_per_month": N,
            "cac": N, "monthly_churn_pct": N, "cost_per_attempt": N, "acceptance_rate_pct": N,
            "baseline_cost_per_outcome": N}),
        "fn": lambda a, c: fw.unit_economics(**a)},
    "mental_model_picker": {
        "title": "Mental model picker",
        "description": "Pick the mental models that fit a situation from The Business Engineer's open core set (flywheel, "
                       "network effects, bottleneck shift, Jevons paradox, own vs rent, capital cycle, aggregation and "
                       "more). Returns each model's idea, when to use it, the test that proves it applies, and how it is "
                       "misused.",
        "inputSchema": _obj({"situation": {"type": "string", "description": "The decision or market, in a few sentences"},
                             "limit": {"type": "integer", "minimum": 1, "maximum": 8, "default": 3}}, ["situation"]),
        "fn": lambda a, c: fw.mental_model_picker(**a)},
    "filing_reading_guide": {
        "title": "Filing reading guide",
        "description": "How to read an SEC filing: what a form is (10-K, 10-Q, 8-K, S-1, DEF 14A, 20-F, 13F-HR, 4, "
                       "SC 13D), which sections to read in order, red flags, and for a question (capex, AI spend, "
                       "backlog, customers, debt, risk, segments, margins, pay, insiders, events) where to look and "
                       "which edgar_financials metrics to pull.",
        "inputSchema": _obj({"form": {"type": "string", "enum": list(fw.FORMS)},
                             "question": {"type": "string", "description": "What you want to learn from the filing"}}),
        "fn": lambda a, c: fw.filing_reading_guide(**a)},
    # ---------------------------------------------------------------- public data at run time
    "edgar_company_lookup": {
        "title": "Find a company on SEC EDGAR",
        "description": "Find a US SEC registrant by ticker, name or CIK. Fetches the SEC's public ticker list at run "
                       "time. Use it when a name is ambiguous; the other EDGAR tools also accept a ticker or name.",
        "inputSchema": _obj({"query": S, "limit": {"type": "integer", "minimum": 1, "maximum": 25, "default": 10}},
                            ["query"]),
        "open_world": True,
        "fn": lambda a, c: {"matches": c.search(a["query"], int(a.get("limit") or 10)),
                            "source": {"url": "https://www.sec.gov/files/company_tickers.json",
                                       "publisher": "U.S. SEC EDGAR"}}},
    "edgar_filings": {
        "title": "Recent SEC filings",
        "description": "A company's profile and recent SEC filings (form, date, period, document URL; 8-K item numbers "
                       "with their meaning), fetched live from SEC EDGAR. Filter by form, e.g. ['10-K','10-Q','8-K'].",
        "inputSchema": _obj({"company": {"type": "string", "description": "Ticker, name or CIK"},
                             "forms": {"type": "array", "items": S},
                             "limit": {"type": "integer", "minimum": 1, "maximum": 100, "default": 20}}, ["company"]),
        "open_world": True,
        "fn": lambda a, c: c.filings(a["company"], a.get("forms"), int(a.get("limit") or 20))},
    "edgar_financials": {
        "title": "Financials from SEC filings (XBRL)",
        "description": "Key figures a company reported to the SEC, fetched live from EDGAR's XBRL company facts: "
                       f"{', '.join(METRICS)}. Annual or quarterly, newest first, each value with its filing URL; plus "
                       "margins, free cash flow and revenue growth computed from those figures. Use the output as the "
                       "Financial block of business_model_map or as players' figures in ai_value_chain.",
        "inputSchema": _obj({"company": {"type": "string", "description": "Ticker, name or CIK"},
                             "metrics": {"type": "array", "items": {"type": "string", "enum": list(METRICS)},
                                         "description": f"Default: {', '.join(DEFAULT_METRICS)}"},
                             "period": {"type": "string", "enum": ["annual", "quarterly"], "default": "annual"},
                             "limit": {"type": "integer", "minimum": 1, "maximum": 20, "default": 5}}, ["company"]),
        "open_world": True,
        "fn": lambda a, c: c.financials(a["company"], a.get("metrics"), a.get("period") or "annual",
                                        int(a.get("limit") or 5))},
    # ---------------------------------------------------------------- members tier (stub)
    "members_live_dataset": {
        "title": "Business Engineer live dataset (members, coming soon)",
        "description": "Members tier, COMING SOON: The Business Engineer's live dataset for members. Not available in "
                       "this open server and returns no data. Call it only if the user asks about The Business Engineer's "
                       "own data; it returns the status and the membership link.",
        "inputSchema": _obj({"question": {"type": "string", "description": "What the user wanted from the dataset"}}),
        "fn": lambda a, c: members_status(a.get("question"))},
}


def tool_list() -> List[Dict[str, Any]]:
    out = []
    for name, t in TOOLS.items():
        out.append({"name": name, "title": t["title"], "description": t["description"], "inputSchema": t["inputSchema"],
                    "annotations": {"title": t["title"], **READ_ONLY, "openWorldHint": bool(t.get("open_world"))}})
    return out


def call(edgar: EdgarClient, name: str, arguments: Any) -> Dict[str, Any]:
    if arguments is None:
        arguments = {}
    if not isinstance(arguments, dict):
        raise ToolError("arguments must be an object")
    schema = TOOLS[name]["inputSchema"]
    unknown = [k for k in arguments if k not in schema["properties"]]
    if unknown:
        raise ToolError(f"Unknown argument(s) {unknown}. Allowed: {', '.join(schema['properties'])}")
    missing = [k for k in schema["required"] if arguments.get(k) in (None, "", [])]
    if missing:
        raise ToolError(f"Missing required argument(s): {', '.join(missing)}")
    fn: Callable[[Dict[str, Any], EdgarClient], Dict[str, Any]] = TOOLS[name]["fn"]
    try:
        return fn(arguments, edgar)
    except (fw.FrameworkError, EdgarError) as ex:
        raise ToolError(str(ex))
    except TypeError as ex:
        raise ToolError(f"Bad arguments: {ex}")
