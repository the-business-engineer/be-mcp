"""MCP prompts: ready-made analysis recipes that chain the framework tools and the public EDGAR tools."""
from __future__ import annotations

from typing import Any, Dict, List

PROMPTS: Dict[str, Dict[str, Any]] = {
    "analyze_company": {
        "title": "Analyze a listed company (Business Engineer method)",
        "description": "VTDF business model map, moat check and AI value chain position for a US-listed company, "
                       "on its own SEC filings.",
        "arguments": [{"name": "company", "description": "Ticker or name", "required": True}],
        "template": (
            "Analyze {company} with The Business Engineer method.\n"
            "1. edgar_filings for {company} (forms 10-K, 10-Q, 8-K): note the latest annual and quarterly reports.\n"
            "2. edgar_financials for {company}, annual, then quarterly: revenue, margins, capex, cash flow, RPO.\n"
            "3. business_model_map: fill Value, Technology, Distribution and Financial from the filings (Item 1 and "
            "MD&A) and the figures. Leave out what the filings do not say.\n"
            "4. moat_check on the advantages the company itself claims, with the mechanism and evidence from the filings.\n"
            "5. ai_value_chain: place the company (and its main suppliers and customers if they are listed) on the layers.\n"
            "Cite the SEC filing URL for every number. End with: the one mechanism that matters most, and what would "
            "prove the reading wrong.")},
    "map_ai_value_chain": {
        "title": "Map where AI moves the money in a market",
        "description": "Places the listed players of a market on the AI value chain and computes where profit pools.",
        "arguments": [{"name": "market", "description": "e.g. 'AI infrastructure'", "required": True},
                      {"name": "companies", "description": "Comma-separated tickers to include", "required": False}],
        "template": (
            "Map the AI value chain for {market}.\n"
            "For each of these listed companies: {companies}\n"
            "- edgar_financials (annual, limit 1) for revenue, operating_income and capex for the latest fiscal year;\n"
            "- choose its main layer.\n"
            "Then call ai_value_chain with all players (and their filing URLs as source). Explain which layer captures "
            "the most profit per dollar of revenue, which layer's capex is another layer's revenue, and where the "
            "bottleneck is likely to move next. Note that fiscal years differ between companies.")},
    "moat_audit": {
        "title": "Moat audit",
        "description": "Runs the daily-mechanism test on every advantage a business claims.",
        "arguments": [{"name": "business", "description": "The business (yours or a listed company)", "required": True}],
        "template": (
            "Audit the moats of {business}. List every advantage it claims (ask me, or read its 10-K Item 1 and risk "
            "factors via edgar_filings if it is listed). For each, write the mechanism (what repeats every day or "
            "every customer) and the evidence (the number that rises), and whether it depends on something rented. "
            "Run moat_check. Then give the build order for the missing mechanisms.")},
    "work_loop_session": {
        "title": "Work Loop Canvas session",
        "description": "Walks a team through the twelve nodes for one process and returns the gate it reaches.",
        "arguments": [{"name": "process", "description": "The process to map, e.g. 'invoice approval'", "required": True}],
        "template": (
            "Run a Work Loop Canvas session for '{process}'. Call work_loop_canvas with only the process to get the "
            "canvas. Ask me one node at a time, in order, starting with the outcome. After each answer, record it and "
            "its status (draft or signed with an owner). Sort every decision into mechanical, bounded, consequential "
            "or contested. When all twelve are done, call work_loop_canvas with everything and tell me the gate, the "
            "nodes blocking the next gate, and the first three actions.")},
    "read_filing": {
        "title": "Read an SEC filing",
        "description": "Finds a company's latest filing of a given form and reads it with the filing guide.",
        "arguments": [{"name": "company", "description": "Ticker or name", "required": True},
                      {"name": "form", "description": "10-K, 10-Q, 8-K ...", "required": False}],
        "template": (
            "Read the latest {form} of {company}. Call filing_reading_guide for {form}, then edgar_filings for "
            "{company} with that form to get the document URL, and edgar_financials for the figures. Follow the "
            "guide's reading order and red flags. Quote the filing with its URL for every claim.")},
    "unit_economics_review": {
        "title": "Unit economics review",
        "description": "Asks for the inputs and computes contribution, LTV/CAC, payback and AI cost share.",
        "arguments": [{"name": "business", "description": "The product or business", "required": True}],
        "template": (
            "Review the unit economics of {business}. Ask me for the price per month, cost to serve, AI inference "
            "cost per customer per month, CAC and monthly churn (do not invent any). Call unit_economics, explain "
            "each result in one line, and say which single input moves the result most.")},
}


def prompt_list() -> List[Dict[str, Any]]:
    return [{"name": n, "title": p["title"], "description": p["description"], "arguments": p["arguments"]}
            for n, p in PROMPTS.items()]


def get_prompt(name: str, arguments: Dict[str, Any]) -> Dict[str, Any]:
    p = PROMPTS[name]
    args = {a["name"]: str(arguments.get(a["name"]) or "").strip() for a in p["arguments"]}
    missing = [a["name"] for a in p["arguments"] if a["required"] and not args[a["name"]]]
    if missing:
        raise KeyError(", ".join(missing))
    if "form" in args and not args["form"]:
        args["form"] = "10-K"
    if "companies" in args and not args["companies"]:
        args["companies"] = "(ask me which companies to include)"
    return {"description": p["description"],
            "messages": [{"role": "user", "content": {"type": "text", "text": p["template"].format(**args)}}]}
