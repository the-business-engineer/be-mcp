"""Protocol tests: the real entry point over stdio, the JSON-RPC handler, and the HTTP transport."""
import json
import os
import subprocess
import sys
import threading
import urllib.error
import urllib.request

import pytest

from be_mcp import __version__
from be_mcp.server import SUPPORTED_VERSIONS, Server, handle_raw
from be_mcp.transports import make_http_server

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EXPECTED_TOOLS = ["business_model_map", "ai_value_chain", "moat_check", "work_loop_canvas", "scale_gates",
                  "unit_economics", "mental_model_picker", "filing_reading_guide", "edgar_company_lookup",
                  "edgar_filings", "edgar_financials", "members_live_dataset"]


def rpc(server, method, params=None, mid=1):
    return server.handle({"jsonrpc": "2.0", "id": mid, "method": method, "params": params or {}})


# ---- handler ----------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("version", ["2025-11-25", "2025-06-18", "2025-03-26", "2024-11-05"])
def test_initialize_echoes_supported_version(server, version):
    r = rpc(server, "initialize", {"protocolVersion": version, "capabilities": {}, "clientInfo": {"name": "t", "version": "0"}})
    assert r["result"]["protocolVersion"] == version
    assert r["result"]["serverInfo"]["version"] == __version__
    assert "tools" in r["result"]["capabilities"] and "prompts" in r["result"]["capabilities"]


def test_initialize_unknown_version_falls_back(server):
    r = rpc(server, "initialize", {"protocolVersion": "1999-01-01"})
    assert r["result"]["protocolVersion"] == "2025-11-25"


def test_stateless_discover_and_meta(server):
    meta = {"io.modelcontextprotocol/protocolVersion": "2026-07-28", "io.modelcontextprotocol/clientCapabilities": {}}
    d = rpc(server, "server/discover", {"_meta": meta})["result"]
    assert "2026-07-28" in d["supportedVersions"] and d["resultType"] == "complete"
    assert d["_meta"]["io.modelcontextprotocol/serverInfo"]["name"] == "business-engineer"
    t = rpc(server, "tools/list", {"_meta": meta})["result"]
    assert t["ttlMs"] > 0 and t["cacheScope"] == "public" and t["resultType"] == "complete"
    c = rpc(server, "tools/call", {"_meta": meta, "name": "work_loop_canvas", "arguments": {"process": "p"}})["result"]
    assert c["resultType"] == "complete" and not c["isError"]


def test_unsupported_request_version(server):
    r = rpc(server, "tools/list", {"_meta": {"io.modelcontextprotocol/protocolVersion": "2099-01-01"}})
    assert r["error"]["code"] == -32022
    assert r["error"]["data"]["supported"] == SUPPORTED_VERSIONS


def test_tools_list_order_is_stable(server):
    a = [t["name"] for t in rpc(server, "tools/list")["result"]["tools"]]
    b = [t["name"] for t in rpc(server, "tools/list")["result"]["tools"]]
    assert a == b == EXPECTED_TOOLS


def test_tools_have_annotations_and_schemas(server):
    for t in rpc(server, "tools/list")["result"]["tools"]:
        assert t["title"] and t["description"] and t["inputSchema"]["type"] == "object"
        ann = t["annotations"]
        assert ann["readOnlyHint"] is True and ann["destructiveHint"] is False
        assert ann["openWorldHint"] is t["name"].startswith("edgar_")


def test_prompts(server):
    names = [p["name"] for p in rpc(server, "prompts/list")["result"]["prompts"]]
    assert names == ["analyze_company", "map_ai_value_chain", "moat_audit", "work_loop_session", "read_filing",
                     "unit_economics_review"]
    g = rpc(server, "prompts/get", {"name": "analyze_company", "arguments": {"company": "NVDA"}})["result"]
    text = g["messages"][0]["content"]["text"]
    assert g["messages"][0]["role"] == "user" and "NVDA" in text and "edgar_financials" in text
    g = rpc(server, "prompts/get", {"name": "read_filing", "arguments": {"company": "MSFT"}})["result"]
    assert "10-K" in g["messages"][0]["content"]["text"]
    assert rpc(server, "prompts/get", {"name": "analyze_company", "arguments": {}})["error"]["code"] == -32602
    assert rpc(server, "prompts/get", {"name": "nope"})["error"]["code"] == -32602


def test_errors(server):
    assert rpc(server, "nope/nope")["error"]["code"] == -32601
    assert rpc(server, "tools/call", {"name": "nope"})["error"]["code"] == -32602
    assert handle_raw(server, "{not json")[0]["error"]["code"] == -32700
    assert handle_raw(server, "[]")[0]["error"]["code"] == -32600
    assert server.handle({"jsonrpc": "2.0", "method": "notifications/initialized"}) is None
    assert rpc(server, "ping")["result"] == {}


def test_members_tier_is_coming_soon():
    s = Server(tier="members")
    r = s.call_tool("work_loop_canvas", {"process": "p"})["structuredContent"]
    assert r["_about"]["tier"] == "open" and r["_about"]["bundled_data"] == "none"
    assert "coming soon" in r["_about"]["notice"]


# ---- stdio (the installed entry point) ---------------------------------------------------------------------------

def test_stdio_end_to_end():
    env = dict(os.environ, PYTHONPATH=os.path.join(ROOT, "src"), BE_MCP_OFFLINE="1")
    p = subprocess.Popen([sys.executable, "-m", "be_mcp"], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                         stderr=subprocess.PIPE, text=True, env=env)
    msgs = [
        {"jsonrpc": "2.0", "id": 1, "method": "initialize",
         "params": {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "pytest", "version": "0"}}},
        {"jsonrpc": "2.0", "method": "notifications/initialized"},
        {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
        {"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "unit_economics",
                                                                      "arguments": {"price_per_month": 100,
                                                                                    "gross_margin_pct": 70}}},
    ]
    out, err = p.communicate("\n".join(json.dumps(m) for m in msgs) + "\n", timeout=60)
    replies = [json.loads(line) for line in out.splitlines()]
    assert [r["id"] for r in replies] == [1, 2, 3]  # the notification gets no reply
    assert [t["name"] for t in replies[1]["result"]["tools"]] == EXPECTED_TOOLS
    body = json.loads(replies[2]["result"]["content"][0]["text"])
    assert body["results"]["contribution_per_month"] == 70.0
    assert p.returncode == 0


# ---- Streamable HTTP ---------------------------------------------------------------------------------------------

@pytest.fixture(scope="module")
def http_url():
    httpd = make_http_server(Server(tier="open"), "127.0.0.1", 0, "/mcp")
    t = threading.Thread(target=httpd.serve_forever, daemon=True)
    t.start()
    yield f"http://127.0.0.1:{httpd.server_address[1]}"
    httpd.shutdown()
    httpd.server_close()


def post(url, body, headers=None):
    data = json.dumps(body).encode() if not isinstance(body, bytes) else body
    req = urllib.request.Request(url, data=data, method="POST", headers={
        "Content-Type": "application/json", "Accept": "application/json, text/event-stream", **(headers or {})})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            raw = r.read()
            return r.status, (json.loads(raw) if raw else None)
    except urllib.error.HTTPError as e:
        raw = e.read()
        return e.code, (json.loads(raw) if raw else None)


def test_http_round_trip(http_url):
    code, body = post(http_url + "/mcp", {"jsonrpc": "2.0", "id": 1, "method": "initialize",
                                          "params": {"protocolVersion": "2025-11-25", "capabilities": {}}})
    assert code == 200 and body["result"]["protocolVersion"] == "2025-11-25"
    code, body = post(http_url + "/mcp", {"jsonrpc": "2.0", "method": "notifications/initialized"})
    assert code == 202 and body is None
    code, body = post(http_url + "/mcp", {"jsonrpc": "2.0", "id": 2, "method": "tools/call",
                                          "params": {"name": "moat_check", "arguments": {
                                              "business": "x", "claims": [{"moat": "brand"}]}}},
                      {"MCP-Protocol-Version": "2025-11-25"})
    assert code == 200 and not body["result"]["isError"]


def test_http_rejects_foreign_origin(http_url):
    code, _ = post(http_url + "/mcp", {"jsonrpc": "2.0", "id": 1, "method": "ping"}, {"Origin": "https://evil.example"})
    assert code == 403
    code, _ = post(http_url + "/mcp", {"jsonrpc": "2.0", "id": 1, "method": "ping"}, {"Origin": "http://localhost:3000"})
    assert code == 200


def test_http_bad_version_header(http_url):
    code, body = post(http_url + "/mcp", {"jsonrpc": "2.0", "id": 1, "method": "ping"}, {"MCP-Protocol-Version": "1.0"})
    assert code == 400 and body["error"]["code"] == -32022


def test_http_get_and_health(http_url):
    with urllib.request.urlopen(http_url + "/healthz", timeout=10) as r:
        assert r.status == 200
    with pytest.raises(urllib.error.HTTPError) as e:
        urllib.request.urlopen(http_url + "/mcp", timeout=10)
    assert e.value.code == 405
