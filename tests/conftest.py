import os
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))

from be_mcp.edgar import EdgarClient  # noqa: E402
from be_mcp.server import Server  # noqa: E402

# No SEC responses are stored in this repo: any network call in a test fails loudly.
URL_TO_FIXTURE = {}


class FixtureFetcher:
    def __init__(self):
        self.calls = []

    def __call__(self, url, user_agent):
        self.calls.append((url, user_agent))
        name = URL_TO_FIXTURE.get(url)
        if not name:
            from be_mcp.edgar import EdgarError
            raise EdgarError(f"SEC returned 404 for {url}")
        raise AssertionError("unexpected network call in tests")


@pytest.fixture()
def fetcher():
    return FixtureFetcher()


@pytest.fixture()
def server(fetcher, monkeypatch):
    monkeypatch.delenv("BE_MCP_OFFLINE", raising=False)
    monkeypatch.setattr("be_mcp.edgar.MIN_INTERVAL", 0)
    return Server(tier="open", edgar=EdgarClient(user_agent="Test Runner test@example.org", fetch=fetcher))


def call(server, name, **args):
    """Run a tool through the protocol layer and return (structuredContent, isError)."""
    reply = server.handle({"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": name, "arguments": args}})
    assert "result" in reply, reply
    return reply["result"]["structuredContent"], reply["result"]["isError"]
