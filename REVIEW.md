# Business Engineer MCP v2: framework only, no data. Ready for your review

29 Nov 2026 · GA-OPS · folder `~/.claude/harness-general-agent/products/be_mcp_oss/` · one local commit, no remote, nothing pushed or published.
This file is excluded from git (`.git/info/exclude`) and will not be pushed.

## What changed after "do not publish our dataset, that's proprietary"

- v0.1 (never pushed) bundled a sample of our data. All of it is gone from the repo: the sample folder, its build script, its test and the data licence sit in `~/.claude/data/be_mcp_private_quarantine_1129/` (outside the repo, private), and the old git history was deleted.
- v0.2 ships **the method, not the data**: zero rows from our database, trackers, graph, risk factors or filing extracts. The only company numbers in the repo are test fixtures: public SEC EDGAR API responses saved on 29 Nov and trimmed (Microsoft, Nvidia), plus the README examples, which were fetched live from the SEC.
- Rule saved in memory: `feedback_dataset_proprietary_never_publish.md`.

## What is in it

- **Server** `src/be_mcp/`, Python 3.9+ standard library only, command `be-mcp`, stdio + opt-in local HTTP, MCP revisions 2024-11-05 to 2026-07-28. Tools **and prompts**.
- **12 tools**, all read-only with titles and annotations:
  - Frameworks (offline, deterministic, work on what the user gives): `business_model_map` (VTDF), `ai_value_chain` (8 layers, share of revenue / profit, capture ratio), `moat_check` (daily-mechanism test), `work_loop_canvas`, `scale_gates` (+ Work Loop Map), `unit_economics`, `mental_model_picker` (17 core models), `filing_reading_guide`.
  - Public data at run time: `edgar_company_lookup`, `edgar_filings`, `edgar_financials` (SEC's free APIs; needs `BE_MCP_SEC_USER_AGENT` = the user's name + email, as the SEC requires; in-memory cache, 120 ms spacing, `BE_MCP_OFFLINE=1` kill switch).
  - Members: `members_live_dataset` = **coming soon** stub. No endpoint, no keys, no data; returns the status and businessengineer.ai/subscribe.
- **6 prompts**: `analyze_company`, `map_ai_value_chain`, `moat_audit`, `work_loop_session`, `read_filing`, `unit_economics_review`.
- **README** rewritten: install for Claude Code, Claude Desktop, Cursor, VS Code, ChatGPT dev mode (via `--http` behind the user's own HTTPS tunnel); examples with real outputs (Microsoft capex share from its 10-Qs; AI value chain on Nvidia / CoreWeave / Microsoft / Meta 10-Ks; moat check; work loop gate; unit economics).
- `server.json` v0.2.0 (validated against the registry schema 2025-12-11), `pyproject.toml`, `NOTICE`, `CHANGELOG.md`, `CONTRIBUTING.md`, `SECURITY.md`, issue templates (the "data issue" template is removed), CI unchanged.

## Tests (29 Nov)

- `pytest`: **52 passed**, offline, Python 3.9 (frameworks, EDGAR on fixtures incl. "no network without a User-Agent", protocol/stdio/HTTP, prompts, annotations).
- `be-mcp --self-test`: 9 framework calls passed. `--self-test --online` against the live SEC: passed.
- Built wheel + sdist, installed the wheel in a clean virtualenv, `be-mcp --version` and `--self-test` pass. The wheel holds 11 Python files + LICENSE + NOTICE, nothing else.
- Fixed while testing: `NetIncomeLoss` was being read from Nvidia's proxy statement (DEF 14A pay-versus-performance table); EDGAR figures now come only from 10-K/10-Q/20-F/40-F/6-K.

## Decisions (made now, yours to change)

1. **Open vs members.**
   - Open: VTDF map, AI value chain, moat check (short form: the daily-mechanism test, 9 moat types, 6 "not moats any more"), Work Loop Canvas + Scale Gates + Work Loop Map (already open: MIT skill / CC BY book), unit economics, filing guide, 17 core mental models written fresh for this repo, EDGAR connectors.
   - Members-only (mentioned, not shipped): the full 811 mental model library, the live dataset, the full method with worked cases.
   - Not used at all: the paid Business Engineer Skill ($99, `be_master_skill/`) and the seat texts of `be-firm-oss/` (its licence forbids redistribution). The moat check borrows the *idea* of the daily-mechanism test and the "retired moats" list from the Business Architect seat, in new short wording. If you want that idea kept for the Firm kit only, I cut `moat_check` to plain moat types.
2. **Licence: Apache-2.0** for code and framework text (patent grant, NOTICE carries attribution, no trademark rights). No data licence: there is no data.
3. **Repo: `github.com/the-business-engineer/be-mcp`**, registry name `io.github.the-business-engineer/be-mcp`. (`github.com/businessengineer` belongs to someone else.)
4. **EDGAR User-Agent is required.** The server refuses to call the SEC until the user sets their own name and email; the README placeholder is "Your Name you@example.com" and the server rejects that exact string.
5. **Version 0.2.0**; CHANGELOG says 0.1.0 was an internal draft, withdrawn, never released.
6. **HTTP mode kept**, local only, no auth (it is how ChatGPT dev mode and a future hosted tier would connect).
7. **Membership link** plain `https://businessengineer.ai/subscribe` (option: add `?utm_source=github&utm_medium=mcp`).

## Grep proof (committed files)

`git ls-files | xargs grep -il` on the committed tree: `landscape` 0, `export.db` 0, `sample` 0, `DATA_LICENSE` 0, `build_sample` 0, `CC BY-NC` 0. `dataset` appears only in the members stub wording ("The Business Engineer live dataset ... coming soon"), which is what the members tier is called.

## Commands when you are happy (nothing below has been run)

```bash
cd ~/.claude/harness-general-agent/products/be_mcp_oss
git log --oneline
gh repo create the-business-engineer/be-mcp --public --source . --remote origin --push \
  --description "The Business Engineer's analysis frameworks as an MCP server: business models, AI value chain, moats, work loops, live SEC data." \
  --homepage https://businessengineer.ai
gh repo edit the-business-engineer/be-mcp --add-topic mcp,model-context-protocol,mcp-server,business-strategy,sec-edgar,claude
python3 -m build && python3 -m twine upload dist/*      # PyPI, makes "uvx be-mcp" work
mcp-publisher login github && mcp-publisher publish      # official MCP Registry
```

Directory notes from v0.1 still apply: Claude's directory and ChatGPT apps take remote HTTPS servers only (comes with a hosted tier); mcp.so takes the GitHub URL; Glama / PulseMCP pick up the registry entry.

## What I need from you

Reply with: open/members split OK (1), keep or cut the moat-check wording (1), licence OK (2), repo name OK (3). Then run the commands above, or tell me what to change first.

— GA-OPS (General Agent · Ops Desk)
