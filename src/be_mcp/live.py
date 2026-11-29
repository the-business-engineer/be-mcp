"""Members tier: COMING SOON. This module has no endpoint, reads no keys and makes no network calls.

The Business Engineer's live dataset is for Business Engineer members and is not part of this open-source server.
When the members tier launches it will be a hosted service behind member sign-in; this open server will keep
working the same way (frameworks + SEC EDGAR connector) without it.
"""
from __future__ import annotations

from typing import Any, Dict, Optional

SUBSCRIBE_URL = "https://businessengineer.ai/subscribe"
NOTICE = ("Members tier (connect The Business Engineer live dataset) is coming soon and is not part of this open "
          f"server. Membership: {SUBSCRIBE_URL}")


def members_status(question: Optional[str] = None) -> Dict[str, Any]:
    out: Dict[str, Any] = {
        "status": "coming_soon",
        "available_in_this_server": False,
        "message": NOTICE,
        "membership": SUBSCRIBE_URL,
        "what_works_now": ["The Business Engineer frameworks (business_model_map, ai_value_chain, moat_check, "
                           "work_loop_canvas, scale_gates, unit_economics, mental_model_picker, filing_reading_guide)",
                           "SEC EDGAR connector, fetched live (edgar_company_lookup, edgar_filings, edgar_financials)"],
    }
    if question:
        out["your_question"] = str(question)[:500]
        out["suggestion"] = ("Answer it with the framework tools and the SEC EDGAR connector, and tell the user that The "
                             "Business Engineer's own data is available to members.")
    return out
