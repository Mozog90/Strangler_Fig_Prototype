# AD371 Week 10 — Strangler Fig Modernization Prototype

A small, self-contained demonstration of **incremental application modernization**. It keeps a simulated monolithic retail backend running while inventory is extracted into a separate service behind one Nginx API gateway.

**This is a new student demonstration project, not a modification of any instructor repository or the RequestTask project.** Nothing in this ZIP requires AWS credentials or a cloud account.

## Architecture

![Author-created Strangler Fig architecture diagram](docs/architecture.svg)

The diagram was authored for this project; its editable source is `docs/architecture.dot`.

| Component                        | Purpose                                                                                   | Public port?     |
| -------------------------------- | ----------------------------------------------------------------------------------------- | ---------------- |
| Nginx gateway                    | Single public route; serves dashboard; switches inventory traffic using a graceful reload | `127.0.0.1:8080` |
| Legacy Python service            | `/api/users`, `/api/orders`, original `/api/inventory`                                    | No               |
| Modern Python service            | Extracted `/api/inventory` returning a different schema and `X-Served-By` header          | No               |
| Two independent SQLite databases | Legacy and modern services own different DB files, on different Docker volumes            | No               |
| Snapshot migration job           | Copies and transforms legacy inventory into modern DB _once_ before cutover               | No               |

**Demo contract:** the customer continues using `http://localhost:8080/api/inventory` before and after cutover. A JSON `served_by` value and `X-Served-By` header identify the backend. The response schema changes from version 1 to version 2 to make the extracted service visible in the exercise. In a real system, compatibility adapters or a versioned API would be needed to avoid breaking existing clients.

## Requirements

- Docker Desktop running, with `docker compose` available
- Windows PowerShell or PowerShell 7 (instructions below)
- Modern browser, optional for dashboard/DevTools checks

## Step 1 — Start the topology

Open **PowerShell in this repository folder**. Start with the legacy gateway route:

```powershell
Copy-Item .\gateway\legacy.conf .\gateway\active.conf -Force
docker compose up --build -d
docker compose ps
```

Open **http://localhost:8080**. The dashboard reports Legacy Monolith for users, orders, and inventory.

Expected route tests (all through one gateway):

```powershell
curl.exe -i http://localhost:8080/health
curl.exe -i http://localhost:8080/api/users
curl.exe -i http://localhost:8080/api/orders
curl.exe -i http://localhost:8080/api/inventory
curl.exe http://localhost:8080/api/routing
```

The endpoint responses contain `served_by: "Legacy Monolith"`, with inventory `schema_version: 1`.

## Step 2 — Migrate data as a one-time snapshot

The modern service has its **own separate SQLite database**. Load its inventory from the legacy database using a temporary migration container:

```powershell
docker compose --profile migration run --rm snapshot
```

Expected output: `Snapshot copied and validated 2 inventory rows; no live CDC configured.`

Verify the two services remain separate: the snapshot job runs only when requested and neither API service directly queries the other's database. **This is a snapshot, not continuous replication.** If legacy inventory changes after the snapshot, the modern copy may become stale. Real zero-data-loss migration would require a CDC/outbox bridge, lag monitoring, and a controlled ownership transfer. See [migration assessment](docs/migration-plan.md).

## Step 3 — Live routing cutover (no gateway restart)

```powershell
.\scripts\cutover.ps1
curl.exe -i http://localhost:8080/api/inventory
curl.exe -i http://localhost:8080/api/users
curl.exe http://localhost:8080/api/routing
```

Expected: inventory comes from `Modernized Microservice` with `schema_version: 2` and `quantity_available`, while users stay on `Legacy Monolith`. The URL remains the same. The script validates the gateway config then sends Nginx a **graceful reload**, so existing requests can finish while new workers use the new config. This demonstrates a _routing_ cutover, not production-grade zero-downtime data migration.

If PowerShell blocks `.ps1` scripts because of an execution policy, use these exact commands instead of running `cutover.ps1`:

```powershell
Copy-Item .\gateway\modern.conf .\gateway\active.conf -Force
docker compose exec gateway nginx -t
docker compose exec gateway nginx -s reload
```

The equivalent manual rollback uses `legacy.conf` in the first command.

**Rollback** the inventory route if needed:

```powershell
.\scripts\rollback.ps1
```

Then cut over again for the failure test:

```powershell
.\scripts\cutover.ps1
```

## Step 4 — Negative test: stop the monolith

With inventory **already routed to modern**, stop only the legacy service:

```powershell
docker compose stop legacy
curl.exe -i --max-time 5 http://localhost:8080/api/users
curl.exe -i --max-time 5 http://localhost:8080/api/inventory
```

Expected: **legacy users returns HTTP 502 with JSON error**, while modern inventory **still returns HTTP 200**. If Nginx resolves the stopped backend differently on your Docker version, review `docker compose logs gateway` and the status. Do not assume a pass without seeing the outputs.

Restore legacy after the test:

```powershell
docker compose start legacy
```

Wait for it to become healthy (`docker compose ps`) before using rollback.

## Step 5 — Browser QA

With the dashboard open at **http://localhost:8080**:

1. Press **F12 → Network**, click **Run routing checks**, and confirm every fetch uses `localhost:8080` (no direct calls to the private services).
2. Check headers: `X-Served-By` identifies the backend. Before cutover, inventory is legacy; afterward, inventory is modern.
3. In **Console**, check for uncaught errors (the intentionally stopped backend will produce an expected HTTP 502 in Network).
4. In responsive device mode, check **1920×1080** and **320px-wide mobile** views. The three cards should collapse to a single column.
5. After stopping legacy, confirm the dashboard still displays inventory results from modern.

> **Testing status:** This project passed 4 local Python + Nginx integration tests in the creation environment (gateway routing, live reload, fault isolation, dashboard/404). Docker Desktop and visual browser QA must still be verified on your own computer. Do not claim those checks passed until you run them.

For a repeatable **local non-Docker** check on a computer that has Python 3 and Nginx installed:

```powershell
python tests/local_integration.py
```

## QA Checklist / Evidence

| Check                                          | Expected                               | Status                                                |
| ---------------------------------------------- | -------------------------------------- | ----------------------------------------------------- |
| Legacy `/api/users`, `/api/orders` via gateway | 200, legacy payload                    | Passed in local Nginx integration test; verify Docker |
| Inventory before cutover                       | 200, legacy schema v1                  | Passed locally; verify Docker                         |
| One-time snapshot import                       | Two rows in separate modern DB         | Passed locally; verify Docker                         |
| Inventory after cutover                        | 200, modern schema v2, same public URL | Passed locally; verify Docker                         |
| Legacy stopped                                 | Users 502 JSON; inventory 200          | Passed locally; verify Docker                         |
| Unknown `/api/` route                          | 404 JSON                               | Passed locally; verify Docker                         |
| Dashboard served by gateway                    | 200 HTML                               | Passed locally; verify Docker                         |
| DevTools single-origin Network                 | Only `localhost:8080`                  | Manual browser check pending                          |
| Browser Console                                | No unhandled JavaScript errors         | Manual browser check pending                          |
| Responsive desktop and mobile                  | Usable 1920 and 320px layouts          | Manual browser check pending                          |

Capture terminal, DevTools, and dashboard evidence while recording your video. Document any failure honestly rather than ticking it off as a pass.

## Migration & Tool Assessment

Detailed phased plan, tool suitability, data synchronization limitations, rollback and monitoring: [docs/migration-plan.md](docs/migration-plan.md).

**Migration strategy:** Assess → establish gateway and baselines → migrate inventory data → extract inventory into its own service → validate through shadow/canary traffic → redirect inventory route → monitor and roll back if necessary → migrate remaining domains → retire monolith when safe.

**Two real migration technologies evaluated:** AWS Application Migration Service (moves servers to AWS with little or no application change; does _not_ extract business domains) and AWS Database Migration Service (database full-load and, where supported, CDC replication; does _not_ split monolith code). Debezium is also discussed as an option for row-level PostgreSQL CDC. The demo uses **Python + SQLite** and does **not** deploy any of these enterprise services.

## AI Use & Modernization Audit

AI tool: **ChatGPT (GPT-6)**. The actual assignment supplied to the assistant is preserved verbatim in [docs/prompt_01_exact_assignment.txt](docs/prompt_01_exact_assignment.txt). The [AI prompt and audit log](docs/AI_PROMPT_LOG.md) records what was generated, the flaws/risks audited, and fixes or limitations. No made-up tool prompts or fictitious manual testing are presented as real work.

## Stop / Reset

```powershell
docker compose down
```

To delete the separate demonstration databases and reset all test data (destructive, **only if desired**):

```powershell
docker compose down -v
```

Then restore legacy routing config before a fresh demo:

```powershell
Copy-Item .\gateway\legacy.conf .\gateway\active.conf -Force
```

## Video Walkthrough

See [docs/video-script.md](docs/video-script.md) for a 5–7 minute walkthrough plan with exact on-screen commands. Show both your **face and screen** while recording. An unlisted YouTube video and this repository's link are still required for Canvas.

## References

- [NGINX graceful reload documentation](https://nginx.org/en/docs/beginners_guide.html)
- [AWS Application Migration Service overview](https://aws.amazon.com/migration-and-modernization/applications/)
- [AWS Database Migration Service CDC tasks](https://docs.aws.amazon.com/dms/latest/userguide/CHAP_Task.CDC.html)
- [Debezium PostgreSQL connector documentation](https://debezium.io/documentation/reference/stable/connectors/postgresql.html)

## Student-Verified Docker QA Results

The following checks were completed using Docker Desktop and Chrome:

- Legacy API routes returned HTTP 200 through Nginx.
- Inventory snapshot copied and validated 2 records.
- Inventory cutover to the modern service passed.
- Stopping the legacy service returned HTTP 502 for users.
- Modern inventory remained available with HTTP 200.
- Restarting the legacy service restored normal operation.
- Rolling inventory back to legacy passed.
- Switching inventory to modern again passed.
- Chrome Network requests returned HTTP 200 through port 8080.
- Chrome Console showed no JavaScript errors.
- Dashboard displayed correctly at 768px.

The 320px mobile layout check is still pending.

The prototype uses a one-time database snapshot, not live synchronization.
