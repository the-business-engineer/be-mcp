"""Command line: ``be-mcp`` (stdio), ``be-mcp --http`` (Streamable HTTP), ``be-mcp --self-test [--online]``."""
from __future__ import annotations

import argparse
import json
import os
import sys
from typing import List, Optional

from . import __version__, tools
from .server import Server

SELF_TEST = [
    ("business_model_map", {"business": "Example SaaS", "value": {"customer": "finance teams"},
                            "financial": {"revenue_model": "seats"}}),
    ("ai_value_chain", {"market": "example market", "players": [
        {"name": "A", "layer": "silicon", "revenue": 100, "operating_income": 60},
        {"name": "B", "layer": "applications", "revenue": 100, "operating_income": 10}]}),
    ("moat_check", {"business": "Example", "claims": [{"moat": "workflow context", "type": "accumulated_fit",
                    "mechanism": "every correction a customer makes is stored and reused", "evidence": "retention 95%"}]}),
    ("work_loop_canvas", {"process": "invoice approval"}),
    ("scale_gates", {"loops": [{"name": "invoice approval", "value": 4, "nodes": {"outcome": "draft"}}]}),
    ("unit_economics", {"price_per_month": 50, "gross_margin_pct": 80, "ai_cost_per_month": 5, "cac": 300,
                        "monthly_churn_pct": 3}),
    ("mental_model_picker", {"situation": "GPU shortage and data centre power constraints"}),
    ("filing_reading_guide", {"form": "10-K", "question": "how much is capex"}),
    ("members_live_dataset", {}),
]
ONLINE_TEST = [
    ("edgar_company_lookup", {"query": "MSFT", "limit": 1}),
    ("edgar_filings", {"company": "MSFT", "forms": ["10-K"], "limit": 1}),
    ("edgar_financials", {"company": "MSFT", "metrics": ["revenue"], "limit": 1}),
]


def self_test(server: Server, show: bool = False, online: bool = False) -> int:
    fails = 0
    print(f"be-mcp {__version__} | {len(tools.TOOLS)} tools | bundled data: none")
    for name, args in SELF_TEST + (ONLINE_TEST if online else []):
        r = server.call_tool(name, args)
        ok = not r["isError"]
        fails += not ok
        print(("ok   " if ok else "FAIL ") + name, json.dumps(args)[:90])
        if show or not ok:
            print(r["content"][0]["text"][:1500])
    if not online:
        print("(EDGAR tools not called; run --self-test --online with BE_MCP_SEC_USER_AGENT set to check them)")
    print("self-test:", "passed" if not fails else f"{fails} failed")
    return 1 if fails else 0


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(prog="be-mcp", description="The Business Engineer's analysis frameworks as an MCP server, with an SEC EDGAR connector data.")
    ap.add_argument("--version", action="version", version=f"be-mcp {__version__}")
    ap.add_argument("--tier", choices=["open", "members"], default=os.environ.get("BE_MCP_TIER", "open"),
                    help="open = frameworks + SEC EDGAR connector (default); members = live dataset (coming soon)")
    ap.add_argument("--http", action="store_true", help="serve Streamable HTTP instead of stdio (no auth; local by default)")
    ap.add_argument("--host", default=os.environ.get("BE_MCP_HOST", "127.0.0.1"))
    ap.add_argument("--port", type=int, default=int(os.environ.get("BE_MCP_PORT", "8765")))
    ap.add_argument("--path", default="/mcp")
    ap.add_argument("--allow-origin", action="append", default=[], help="extra browser Origin to accept (repeatable)")
    ap.add_argument("--self-test", action="store_true", help="run every framework tool once (offline) and exit")
    ap.add_argument("--online", action="store_true", help="with --self-test, also call the SEC EDGAR tools")
    ap.add_argument("--show", action="store_true", help="with --self-test, print each answer")
    ap.add_argument("--list-tools", action="store_true", help="print the tool definitions as JSON and exit")
    a = ap.parse_args(argv)

    if a.list_tools:
        print(json.dumps(tools.tool_list(), indent=2))
        return 0
    server = Server(tier=a.tier)
    if a.self_test:
        return self_test(server, a.show, a.online)
    if a.http:
        from .transports import serve_http
        serve_http(server, a.host, a.port, a.path, a.allow_origin)
    else:
        from .transports import serve_stdio
        serve_stdio(server)
    return 0


if __name__ == "__main__":
    sys.exit(main())
