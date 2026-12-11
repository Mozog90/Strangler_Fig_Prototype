# AI Disclosure, Exact Prompt Log, and Architecture Audit

**AI assistant:** OpenAI ChatGPT, GPT-6. **Student verification status:** local Nginx/Python checks run successfully by the assistant; Docker Desktop, DevTools, browser viewport, repository push, and video must still be verified by the student.

## Exact AI prompt submitted

**Prompt #1: User supplied the assignment details verbatim.** See [`prompt_01_exact_assignment.txt`](prompt_01_exact_assignment.txt) for the complete exact text supplied to ChatGPT. This file is copied without rewriting it. There were no additional user-authored prompts for this task at the time this project package was prepared. Do not claim other prompts were submitted.

## What AI generated

- New standalone Python service source for a simulated legacy monolith and extracted inventory service.
- Dockerfiles, a Docker Compose setup with private services and one public Nginx gateway.
- A two-phase gateway routing configuration and reversible PowerShell scripts.
- A small responsive dashboard, independent SQLite schemas, and a one-time snapshot migration job.
- Original Graphviz architecture diagram, migration assessment, README, test harness, and video script.

## Reality-check audit

| Architecture concern | Check and action | Status |
| --- | --- | --- |
| **Big-bang rewrite** | Rejected. Legacy users and orders stay operational as inventory is moved by a single route. | Addressed |
| **Unified ingress** | No direct backend public ports; dashboard fetches only `localhost:8080`. Nginx maps routes to services. | Implemented and locally tested |
| **Database-sharing trap** | Both services have different SQLite files and schemas. Extracted inventory is seeded through a controlled one-time snapshot, not a direct shared database query. | Addressed for prototype |
| **Missing continuous data synchronization** | One-time snapshot does **not** handle writes made afterward. Flagged as a serious production migration gap. Production requires a CDC/outbox mechanism, idempotency and ownership controls; not falsely claimed implemented. | Known limitation; future work |
| **Misuse of migration tools** | AWS MGN rehosts server workloads; AWS DMS migrates/replicates supported databases. Neither automatically splits business logic. The demo does not use AWS or Debezium. | Corrected scope/claims |
| **Proxy routing failure** | Stage-specific configurations plus `nginx -t` and `nginx -s reload`; modern route remains working when legacy is stopped. | Implemented and locally tested |
| **Missing rollback** | `scripts/rollback.ps1` restores the inventory route to legacy. Documented that production rollback after modern-owned writes requires data reconciliation. | Implemented for routing only |
| **False zero-downtime claims** | A graceful Nginx reload can switch new requests without a gateway restart, but does not by itself guarantee zero business downtime or zero data loss. | Limited claim documented |
| **Session sharing / security** | Demo has no login or shared sessions. Production roadmap calls out cookie/session handling, TLS, secrets, audits. | Out of scope for prototype |
| **Browser QA** | Source has same-origin fetches and responsive CSS, but browser Console/Network must be checked manually in recording. | Manual verification required |

## Test evidence (assistant environment)

Executed `python tests/local_integration.py` against two Python services and a locally installed Nginx binary. Result: **4 passed, 0 failed**. Tests cover initial legacy routing, modern cutover via graceful reload, stopping legacy with modern remaining available and gateway JSON 502, and dashboard/404 behavior. This does **not** prove the Docker Compose file works on the student's computer.

## Tools and references checked

- [NGINX graceful reload](https://nginx.org/en/docs/beginners_guide.html) — new workers accept requests while old workers complete current requests.
- [AWS MGN overview](https://aws.amazon.com/migration-and-modernization/applications/) — lift-and-shift server migration, not domain extraction.
- [AWS DMS CDC](https://docs.aws.amazon.com/dms/latest/userguide/CHAP_Task.CDC.html) — ongoing replication options and constraints.
- [Debezium PostgreSQL connector](https://debezium.io/documentation/reference/stable/connectors/postgresql.html) — streams row changes from PostgreSQL logical decoding.

These sources were used as **research references**, not as tools actually deployed in the project.
