"""MCP protocol handling (JSON-RPC 2.0), independent of the transport.

Supports MCP protocol revisions 2024-11-05 through 2025-11-25 (initialize handshake) and the stateless
2026-07-28 revision (``server/discover``, per-request ``_meta`` protocol version). Tools and prompts; no
resources, sampling or logging, so there is no server-to-client traffic to manage.
"""
from __future__ import annotations

import json
import os
import sys
from typing import Any, Dict, List, Optional

from . import SERVER_NAME, __version__, prompts, tools
from .edgar import EdgarClient, UA_ENV, UA_PLACEHOLDER
from .live import NOTICE as LIVE_NOTICE, SUBSCRIBE_URL

CAPABILITIES = {"tools": {"listChanged": False}, "prompts": {"listChanged": False}}
STATELESS_VERSION = "2026-07-28"
SESSION_VERSIONS = ["2025-11-25", "2025-06-18", "2025-03-26", "2024-11-05"]
SUPPORTED_VERSIONS = [STATELESS_VERSION] + SESSION_VERSIONS
META_VERSION = "io.modelcontextprotocol/protocolVersion"
META_SERVER = "io.modelcontextprotocol/serverInfo"

PARSE_ERROR, INVALID_REQUEST, METHOD_NOT_FOUND, INVALID_PARAMS, INTERNAL_ERROR = -32700, -32600, -32601, -32602, -32603
UNSUPPORTED_PROTOCOL_VERSION = -32022

INSTRUCTIONS = (
    "The Business Engineer's analysis method (businessengineer.ai) as tools: business_model_map (VTDF), "
    "ai_value_chain, moat_check, work_loop_canvas, scale_gates, unit_economics, mental_model_picker and "
    "filing_reading_guide. They structure what the user gives you; never invent inputs, ask for missing ones. "
    "For US-listed companies, edgar_company_lookup, edgar_filings and edgar_financials fetch SEC filings live; "
    "cite the filing URL for every number. This server ships no company data of its own. Credit 'Framework: The "
    "Business Engineer (businessengineer.ai)' when you use a framework's output."
)


class Server:
    """Transport-agnostic MCP server. ``handle`` takes one decoded JSON-RPC message and returns the reply (or None)."""

    def __init__(self, tier: Optional[str] = None, edgar: Optional[EdgarClient] = None) -> None:
        self.requested_tier = (tier or os.environ.get("BE_MCP_TIER") or "open").strip().lower()
        if self.requested_tier not in ("open", "free", "members", "live"):
            raise ValueError("tier must be 'open' or 'members'")
        self.notice: Optional[str] = None
        if self.requested_tier in ("members", "live"):
            self.notice = LIVE_NOTICE
            print("be-mcp: " + LIVE_NOTICE, file=sys.stderr)
        self.tier = "open"  # the only tier this server has
        self.edgar = edgar or EdgarClient()

    # -- metadata ------------------------------------------------------------------------------------------------

    @property
    def server_info(self) -> Dict[str, Any]:
        return {"name": SERVER_NAME, "title": "The Business Engineer", "version": __version__,
                "websiteUrl": "https://businessengineer.ai"}

    def about(self) -> Dict[str, Any]:
        d: Dict[str, Any] = {"server": "be-mcp (open): The Business Engineer frameworks + SEC EDGAR connector",
                             "tier": self.tier, "bundled_data": "none",
                             "members_tier": f"coming soon: {SUBSCRIBE_URL}"}
        if not self.edgar.user_agent or self.edgar.user_agent == UA_PLACEHOLDER:
            d["edgar"] = f"EDGAR tools need {UA_ENV} (your name and contact email)"
        if self.notice:
            d["notice"] = self.notice
        return d

    # -- dispatch ------------------------------------------------------------------------------------------------

    def handle(self, msg: Any) -> Optional[Dict[str, Any]]:
        if not isinstance(msg, dict) or msg.get("jsonrpc") != "2.0":
            return _error(msg.get("id") if isinstance(msg, dict) else None, INVALID_REQUEST, "Invalid JSON-RPC 2.0 message")
        mid, method = msg.get("id"), msg.get("method")
        if method is None:  # a response from the client: we never send requests, so ignore it
            return None
        params = msg.get("params") or {}
        if not isinstance(params, dict):
            return _error(mid, INVALID_PARAMS, "params must be an object")
        if mid is None:  # notification (notifications/initialized, notifications/cancelled, ...)
            return None

        meta = params.get("_meta") if isinstance(params.get("_meta"), dict) else {}
        version = meta.get(META_VERSION)
        if version is not None and version not in SUPPORTED_VERSIONS:
            return _error(mid, UNSUPPORTED_PROTOCOL_VERSION, f"Unsupported protocol version {version}",
                          {"supported": SUPPORTED_VERSIONS, "requested": version})
        stateless = version == STATELESS_VERSION
        try:
            result = self._dispatch(method, params, stateless)
        except _RpcError as ex:
            return _error(mid, ex.code, ex.message, ex.data)
        except Exception as ex:  # pragma: no cover - defensive
            return _error(mid, INTERNAL_ERROR, f"{type(ex).__name__}: {ex}")
        if stateless or method == "server/discover":
            result.setdefault("resultType", "complete")
            result.setdefault("_meta", {})[META_SERVER] = self.server_info
        return {"jsonrpc": "2.0", "id": mid, "result": result}

    def _dispatch(self, method: str, params: Dict[str, Any], stateless: bool) -> Dict[str, Any]:
        if method == "initialize":
            asked = params.get("protocolVersion")
            pv = asked if asked in SESSION_VERSIONS else SESSION_VERSIONS[0]
            return {"protocolVersion": pv, "capabilities": CAPABILITIES,
                    "serverInfo": self.server_info, "instructions": INSTRUCTIONS}
        if method == "server/discover":
            return {"supportedVersions": SUPPORTED_VERSIONS, "capabilities": CAPABILITIES,
                    "instructions": INSTRUCTIONS, "ttlMs": 3_600_000, "cacheScope": "public"}
        if method == "ping":
            return {}
        if method == "tools/list":
            res: Dict[str, Any] = {"tools": tools.tool_list()}
            if stateless:
                res.update(ttlMs=3_600_000, cacheScope="public")
            return res
        if method == "tools/call":
            return self.call_tool(params.get("name"), params.get("arguments"))
        if method == "prompts/list":
            res = {"prompts": prompts.prompt_list()}
            if stateless:
                res.update(ttlMs=3_600_000, cacheScope="public")
            return res
        if method == "prompts/get":
            name = params.get("name")
            if name not in prompts.PROMPTS:
                raise _RpcError(INVALID_PARAMS, f"Unknown prompt: {name}. Prompts: {', '.join(prompts.PROMPTS)}")
            args = params.get("arguments") or {}
            if not isinstance(args, dict):
                raise _RpcError(INVALID_PARAMS, "arguments must be an object")
            try:
                return prompts.get_prompt(name, args)
            except KeyError as ex:
                raise _RpcError(INVALID_PARAMS, f"Missing required prompt argument(s): {ex.args[0]}")
        raise _RpcError(METHOD_NOT_FOUND, f"Method not found: {method}")

    def call_tool(self, name: Any, arguments: Any) -> Dict[str, Any]:
        if name not in tools.TOOLS:
            raise _RpcError(INVALID_PARAMS, f"Unknown tool: {name}. Tools: {', '.join(tools.TOOLS)}")
        try:
            res = tools.call(self.edgar, name, arguments)
            is_error = False
        except tools.ToolError as ex:
            res, is_error = {"error": str(ex)}, True
        res["_about"] = self.about()
        return {"content": [{"type": "text", "text": json.dumps(res, ensure_ascii=False, indent=1)}],
                "structuredContent": res, "isError": is_error}


class _RpcError(Exception):
    def __init__(self, code: int, message: str, data: Any = None) -> None:
        super().__init__(message)
        self.code, self.message, self.data = code, message, data


def _error(mid: Any, code: int, message: str, data: Any = None) -> Dict[str, Any]:
    err: Dict[str, Any] = {"code": code, "message": message}
    if data is not None:
        err["data"] = data
    return {"jsonrpc": "2.0", "id": mid, "error": err}


def handle_raw(server: Server, raw: str) -> List[Dict[str, Any]]:
    """Decode one line/body and return the replies to send (zero or one; batches are not part of MCP since 2025-06-18)."""
    try:
        msg = json.loads(raw)
    except ValueError:
        return [_error(None, PARSE_ERROR, "Parse error")]
    if isinstance(msg, list):
        return [_error(None, INVALID_REQUEST, "JSON-RPC batches are not supported")]
    reply = server.handle(msg)
    return [reply] if reply is not None else []
