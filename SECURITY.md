# Security policy

## Supported versions

Security fixes go into the latest release.

## Reporting a vulnerability

Please report vulnerabilities privately through GitHub: **Security > Report a vulnerability** on this repository
(private vulnerability reporting). Do not open a public issue for security problems.

Include the version, the transport (stdio or HTTP), steps to reproduce and the impact. We aim to acknowledge reports
within five working days.

## Scope and design notes

- The framework tools are pure functions: no network calls, no files written.
- The EDGAR tools make HTTPS GET requests to `www.sec.gov` and `data.sec.gov` only, with the User-Agent the user
  configures; responses are cached in memory, never on disk. `BE_MCP_OFFLINE=1` disables them.
- The stdio transport is launched by your MCP client and talks only to it.
- The HTTP transport (`--http`) has **no authentication**. It binds to `127.0.0.1` by default and rejects browser
  requests whose `Origin` is not local or explicitly allowed (DNS-rebinding protection). Do not expose it to a network
  without a proxy that handles authentication and TLS.
- All tools are read-only. There is no database and no shell or file access.
- The members tier is not implemented; no keys or credentials are read or sent.
