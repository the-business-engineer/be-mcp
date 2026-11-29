# Contributing

Thanks for helping. Three kinds of contribution are most useful.

## Framework issues

If a framework tool gives a verdict, gate or ratio that looks wrong for the inputs, open a
[bug report](../../issues/new?template=bug_report.yml) with the tool call (arguments) and what you expected.
The framework definitions are The Business Engineer's; proposals to change a definition are welcome as issues
first, with the case that motivates them.

## EDGAR issues

If `edgar_financials` picks the wrong XBRL tag or period for a company, open a bug report with the company, the
metric, the value returned and the filing that shows the right figure.

## Code

1. Fork and branch from `main`.
2. `python -m pip install -e ".[test]"`
3. Keep the server dependency-free (standard library only) and Python 3.9 compatible.
4. Add or update tests; `pytest` must pass offline. EDGAR tests use saved public SEC responses in
   `tests/fixtures/edgar/`; add a trimmed fixture rather than calling the network in a test.
5. Tool descriptions are read by models: keep them plain, specific and short, and say when to use another tool.
6. Open a pull request describing the change and how you tested it.

By contributing you agree that your contribution is licensed under the Apache License 2.0.

## Conduct

Be respectful and specific.
