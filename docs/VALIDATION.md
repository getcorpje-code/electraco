# Validation record

- 22 API checks passed using an isolated temporary SQLite database.
- A browser journey created a separate five-unit order, verified manufacturing release, rejected excess output, completed folding/finishing/assembly, released inspection, dispatched all units, issued the invoice and allocated its full payment.
- Reload persistence, direct-route operator restrictions and escaped customer input passed.
- 20 desktop workspaces were captured with no horizontal page overflow at 1440 px.
- Order detail, production planning and operator views passed horizontal-overflow checks at 390 px.
- Operator layout passed at 1024 px tablet width.
- No unhandled browser errors were recorded.
- The 30-page PDF was rendered for inspection; text bounds and bookmarks were checked.
- Database restore was checked by reading a production quantity from a restored snapshot.

These checks cover the named behavior, not arbitrary accounting, payroll, scheduling optimization or machinery integrations. The browser suite creates test records; run it against an isolated development database. Seed data is illustrative.

Embedded-preview regression: a cross-site browser frame successfully signs in and retains the session after reloading. Default frame blocking and explicitly configured trusted ancestors are covered by the API checks.

The direct Cloudflare package independently passes 98 Worker assertions, including username/password login, Super Admin account controls and regular-admin restrictions. Its deployment requires direct Cloudflare account credentials; no direct Cloudflare URL has been created yet.
