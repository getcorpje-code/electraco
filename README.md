# Electraco

**Getcorp deployment** uses the [container release guide](CLOUDFLARE.md) and root Wrangler configuration.

**Alternative D1 deployment** — use the [Cloudflare Worker package](cloudflare/README.md). It uses ordinary company accounts, D1 and R2, and does not require ChatGPT sign-in or ChatGPT-managed hosting. A direct Cloudflare account connection is required to publish it.

A working operational ERP pilot for Electra Industries, using the reviewed V0.2 industrial interface. Python/FastAPI, SQLite, and a standalone browser UI. Seed records are illustrative.

[Read the illustrated user guide](docs/Electra-V2-User-Guide.pdf) · [Architecture](docs/ARCHITECTURE.md) · [Design structure](docs/DESIGN.md) · [Validation](docs/VALIDATION.md)

## Run locally

```sh
python -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
python server.py --bootstrap --credentials ../electra-credentials.txt
python server.py --port 3000
```

Open `http://localhost:3000`. Bootstrap generates random passwords for nine role accounts and writes them to the **private local credentials file**. It never overwrites existing users. `admin` is the initial Management username. Use Settings to create/disable accounts and change your password. No fixed production password is included in the repository.

The application stores data in `data/electraco.sqlite3` and uploaded documents in `data/documents/`. Both are excluded from Git. Set `ELECTRA_DATA_DIR` to change their location. The HTTP service binds to `0.0.0.0`; the compose example exposes only localhost.

## Working workflows

- Authenticated sessions, server-side role checks, filtered responses, CSRF checks, audit history and optimistic concurrency.
- Multiple accepted sales orders. New orders require engineering release before manufacturing begins.
- Customer and opportunity registers; editable quotation amendments and approval-to-send, preserving accepted-order amounts.
- Engineering drawing/BOM review, change requests and controlled manufacturing release.
- Production planning, job assignments, operator pause/resume/output, finishing and assembly completion.
- Quantity-limited inspections with sample measurements, quality holds, reinspection and release.
- Partial dispatches restricted to released quantities; invoices restricted to delivered value.
- Unique payment references, allocation limits and persistent receivables.
- Steel replenishment receipts against PO-0720 and issues against MO-3056, with quantity controls.
- Employee attendance/shift records, campaigns, service cases, tasks and maintenance records.
- Authenticated PDF/image upload/download for engineering documents, CSV reports, account administration, and database backup.

The pilot models the cabinet product family used in the design. The replenishment PO and future material demand are the supplied inventory scenario; purchasing is not yet a general supplier-bill/landed-cost engine. General ledger, statutory tax, payroll, bank feeds, external messages, full finite-capacity scheduling and machine control are **not implemented integrations**. Do not mistake the operational receivables ledger for a complete accounting package. Validate actual drawings, BOMs, tolerances, costing, roles, currency and approval policy with Electra before using real business data.

## User permissions on the Getcorp container

From Settings, choose Create user. Choose Employee for business workflows or Admin for delegated administration. New accounts have no modules until the Super Admin opens Settings → Users → Open profile and saves permissions. Role defaults and the 13 presets are starting points. Applying a preset replaces the checked actions but preserves visibility settings. Disabling a module clears its actions. Save permissions commits both tabs, records the change in the audit log and invalidates the affected user's sessions. Stale saves are rejected. Only the Super Admin can grant access. Super Admin accounts are protected.

Visibility supports all, own, assigned and department records. Orders use one scope across linked modules, documents and exports. The seven editable registers have independent scopes. All is the default scope for an enabled module. Explicitly select Assigned and tick individual records for limited access. Department matching uses the department at creation and requires an exact non-empty match. Older records without an owner or department must be assigned explicitly or viewed under All. Plant inventory and machine status are shared. Displaying both prices and costs lets a person calculate margin independently.

The audit and backup grants expose company-wide information. Backups include credentials in hashed form and other sensitive data. Restrict these grants to trusted administrators. Delegated password reset only applies to employees without grants. Resetting a working account requires the Super Admin. Profile activity includes sign-ins, changes and recorded operations. The standalone HTML and alternate D1 deployment do not implement this server's access model.

## Design and tutorial

- `docs/Electra-Platform-V2.html`: downloadable standalone design prototype. It uses browser-local illustrative data and a demo role selector; it is separate from authenticated application storage.
- `docs/Electra-V2-User-Guide.pdf`: screen-by-screen tutorial and sample workflows.
- `docs/ARCHITECTURE.md`: API, persistence, boundaries and deployment notes.

## Checks

```sh
python -m unittest discover -s tests -v
npm install
# Start a local app with bootstrap credentials first, then:
ELECTRA_URL=http://127.0.0.1:3000 ELECTRA_CREDENTIALS=../electra-credentials.txt npm run test:browser
```

Set `CHROMIUM` if Chromium is installed elsewhere. The browser suite creates clearly labelled UI test orders and one customer in the target database. Run it only against an isolated development database. It validates the order-to-payment journey, invalid quantity feedback, persistence, operator restrictions, output escaping and layout snapshots.

## Containers and hosting

```sh
docker compose build
docker compose run --rm electraco python server.py --bootstrap --credentials /app/data/initial-credentials.txt
docker compose up -d
# Retrieve the generated private credentials from your local container storage.
```

Use an HTTPS reverse proxy for a network deployment and set `ELECTRA_SECURE_COOKIE=1`. Keep a single app process for the current in-memory login rate limiter. Use the named volume for persistence. See the architecture guide for backups and restore. Publication of this source code is not deployment of a public service.

## Rebuild the interface and guide

Edit `ui/app.js`, `ui/styles.css` and `ui/drawing.svg`, then run `python tools/build_ui.py`. To regenerate the PDF, install the development Python dependencies and DejaVu Sans fonts, run the browser captures into `test-results/designs`, then run `python tools/build_guide.py`. The build needs no external design service.

## Cloud preview compatibility

For the authenticated ChatGPT preview container, run `sh tools/run_cloud_preview.sh`. This allows the trusted preview frame and configures partitioned HTTPS session cookies. Ordinary direct-access hosting keeps frame blocking enabled by default. See the architecture guide for the exact policy and Cloudflare deployment requirements.
