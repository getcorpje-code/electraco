# Electra Industries pilot

Getcorp uses the root Wrangler configuration. The cloudflare/ directory is a separate D1 alternative. Requires Docker BuildKit, Node 24, Cloudflare Containers access and a Workers Paid account. Confirm the Getcorp account before publishing. No credentials or business database are included.

Prepare wheels as described below. Run npm ci, then npx wrangler login and npx wrangler whoami. Set CLOUDFLARE_ACCOUNT_ID to the Getcorp account ID. Run npx wrangler deploy --dry-run before npx wrangler deploy. The Worker returns 503 until you run npx wrangler secret put INITIAL_PASSWORD and enter a unique random password of 24 or more characters from a password manager. The first request creates only admin. Rotate the password in Settings after login. Changing the secret cannot reset an existing account.

Verify /api/health, sign-in, file retrieval and restart persistence with test data before sharing. For another domain, update ELECTRA_PUBLIC_ORIGIN in worker.js. The pilot uses a single container and a SQLite-backed Durable Object. Every write saves the entire database and document set. Keep combined snapshots below 32 MiB. A failed save returns an error and the next request reloads the previous snapshot. Export backups regularly. The local emulator requires a Docker host with iptables socket support.

The wheels directory contains Python 3.12 Linux x86-64 dependencies for the offline Docker build. Refresh with python3.12 -m pip download --only-binary=:all: -r requirements.txt -d wheels on that platform.
