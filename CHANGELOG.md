# Changelog

All notable changes are listed here. Versions follow [Semantic Versioning](https://semver.org).

## 0.2.0 (unreleased)

First public release: The Business Engineer's analysis method as an MCP server. No company data is bundled.

**Added**
- Eight framework tools, offline and deterministic: `business_model_map` (VTDF), `ai_value_chain`, `moat_check`,
  `work_loop_canvas`, `scale_gates`, `unit_economics`, `mental_model_picker` (open core set of 17 models),
  `filing_reading_guide`.
- Three SEC EDGAR tools that fetch public data at run time on the user's machine: `edgar_company_lookup`,
  `edgar_filings`, `edgar_financials`. Requires `BE_MCP_SEC_USER_AGENT` (the SEC's fair-access rule); in-memory
  cache, at most about 8 requests per second, `BE_MCP_OFFLINE=1` to disable.
- `members_live_dataset`: members tier stub, coming soon. Returns status and the membership link, no data.
- Six MCP prompts: `analyze_company`, `map_ai_value_chain`, `moat_audit`, `work_loop_session`, `read_filing`,
  `unit_economics_review`.
- Tool titles and annotations (`readOnlyHint`, `destructiveHint`, `idempotentHint`, `openWorldHint`).
- Protocol revisions 2024-11-05 to 2025-11-25 (initialize) and 2026-07-28 (stateless, `server/discover`).
- Optional Streamable HTTP transport (`be-mcp --http`), local by default, with Origin checks.
- `be-mcp --self-test [--online]`, offline pytest suite (no stored SEC data; EDGAR tools checked by `be-mcp --self-test --online`), GitHub Actions CI.
- `server.json` for the official MCP Registry.

## 0.1.0 (never released)

An internal draft that bundled data. Withdrawn before publication; nothing from it ships.
