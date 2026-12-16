# Architecture and operating notes

## Application

`server.py` serves the application on port 3000. `static/index.html` embeds its CSS and JavaScript with no frontend build dependency. A separate downloadable prototype uses the same screen code and browser-local sample state. The live application never uses the prototype's role selector as authorization.

API requests use HTTP-only SameSite=Strict session cookies and a CSRF header for writes. Passwords use salted PBKDF2-SHA256 (310,000 iterations). Session tokens are stored as hashes and expire after eight hours. Responses are filtered by role; operator responses omit customer, personnel and financial data. HR receives personnel/task records rather than order finances. Creating or disabling users and database backup require Management.

## Persistence and concurrency

SQLite WAL stores users, sessions, a versioned operational state aggregate, uploaded-document metadata and append-only audit entries. Order quantities and finances are separated by order; master registers, stock, machine readiness and schedule assignments are shared. An immediate transaction protects each mutation. The client sends the version it read; stale updates return HTTP 409 and require reviewing refreshed records. The aggregate model is appropriate for a small pilot; larger deployments should normalize high-volume ledgers, add indexes and benchmark concurrent use.

Quantities remain integral and transaction amounts are integer cents. Inspections cannot release more than completed assembly; shipments cannot exceed released units; invoices cannot exceed delivered value; payments cannot exceed open balances and require unique references. Accepted order value is unaffected by a draft quotation amendment.

## API overview

- `/api/login`, `/api/me`, `/api/logout`, `/api/password`
- `/api/state?order=SO-1048`, `/api/actions` (version, action, data, order)
- `/api/orders` GET/POST
- `/api/users`, `/api/users/status`, `/api/audit`, `/api/backup`
- `/api/documents?order=SO-1048` GET/POST; `/api/documents/{id}?order=SO-1048` GET
- `/api/health`

Engineering document uploads are limited to 10 MB PDF, PNG or JPEG with checked signatures and randomized storage names. They are served as attachments after authentication. Antivirus scanning, a formal document-approval process and per-record assignment policies are not supplied.

## Deployment

Run behind TLS and set `ELECTRA_SECURE_COOKIE=1`. This setting is opt-in for local HTTP compatibility. Only same-origin browser writes are accepted. CSP, nosniff and frame restrictions are applied. Use one process while the login rate limiter is process-local; scale with a shared limiter/session service if needed. Monitor disk usage, logs, backups and account access. No default passwords, live credentials, database files or uploaded business documents belong in Git.

## Backup and restore

Settings can download a consistent database snapshot (Management only). That download includes credentials and sessions in hashed form and must be protected. It does not include uploaded file bytes. For the full system, pause writes and run `python tools/backup.py /private/path/backup.zip --data data`; this backs up the database plus document files. Keep backups outside the repository with restricted permissions and encryption at rest appropriate to the host.

To restore: stop the service; preserve the current data directory; extract a trusted backup into the configured data directory; remove stale SQLite WAL/SHM files only while the service is stopped; verify ownership and permissions; start the service; reconcile users, balances, stock and attached documents. Clear restored sessions with a controlled administrator database operation before reopening access. The automated tests verify restoring a snapshot and reading the saved production quantity.

## Boundaries requiring business validation

The product family, routing, machine names, dates, documents, tolerances and all seed figures are illustrative. The operational workflow is working software, but legal accounting, tax, payroll and production certification are not inferred from this prototype. New orders use the cabinet-family workflow and require explicit engineering readiness confirmation. Changes reviewed in the change register do not silently replace active manufacturing revision B.

## Embedded Cloud preview

Default deployments send `X-Frame-Options: DENY` and CSP `frame-ancestors 'none'`. A preview opened inside ChatGPT needs an explicit exception. Run `sh tools/run_cloud_preview.sh` for the authenticated Cloud preview. This permits only the configured ChatGPT hosts, omits the conflicting X-Frame-Options header, and uses Secure, HTTP-only, SameSite=None, Partitioned session cookies so authentication can work inside the cross-site frame. CSRF and same-origin write checks remain active. Ordinary deployments keep the default unless explicitly configured. Direct-tab access also works.

Cloudflare Pages cannot run this Python/SQLite backend merely by importing its HTML files. A permanent Cloudflare-native deployment needs a compatible backend and durable storage (for example a Workers/D1 adaptation), or a separately hosted persistent Python server behind Cloudflare. The Cloud preview is temporary and owner-authenticated; it is not a permanent public deployment.

For a reverse proxy that rewrites the Host header, configure `ELECTRA_PUBLIC_ORIGIN` to the exact external HTTPS origin. Only that configured origin and the application request origin can submit writes; arbitrary origins remain rejected. The direct Cloudflare Worker uses `PUBLIC_ORIGIN` for the same purpose.
