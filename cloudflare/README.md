# Direct Getcorp Cloudflare deployment

This deployment runs directly in the account identified by `CLOUDFLARE_ACCOUNT_ID`, using Cloudflare Workers, D1 and R2. It does not use Sites, ChatGPT-managed hosting, or ChatGPT sign-in. The platform uses its own username/password sessions and role permissions.

## Accounts

Sadmin is Super Admin. Admin1 and Admin2 are administrators. User1, User2 and User3 are employees. Passwords and group defaults are supplied through the private initial-account file and Cloudflare secrets, never through source code. Super Admin creates additional numbered accounts. Regular administrators cannot administer accounts.

## Validate

```sh
node tests/worker.test.mjs
python tools/build.py
node --check dist/index.js
```

The Worker tests exercise 98 authentication, authorization, data-persistence and workflow assertions using a SQLite-backed D1 adapter. Browser QA of the direct deployment must be run after it is accessible.

## Deploy to the actual Cloudflare account

Configure environment secrets `CLOUDFLARE_API_TOKEN` and `CLOUDFLARE_ACCOUNT_ID`, and set `ELECTRA_CREDENTIALS_FILE` to the private initial-account file. Do not paste or commit credentials.

The token must permit Workers Scripts edit, D1 edit, R2 edit and reading the account's Workers subdomain. The script targets the exact configured account, reuses named resources, applies unapplied schema migrations and uploads the Worker and encrypted account configuration:

```sh
node tools/deploy.mjs
```

It prints the actual `https://electraco.<account-subdomain>.workers.dev` URL only after Cloudflare confirms the upload. `wrangler.jsonc` is updated with the real account and database IDs. A custom domain can subsequently be attached in that same Cloudflare account.

Deployment is blocked until direct account access is available. A `chatgpt.site` URL is not a substitute for this deployment.
