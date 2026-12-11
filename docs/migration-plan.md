# Modernization and Migration Assessment

## Legacy context and risk

**Scenario:** a simulated retail monolith owns users, orders, and inventory in one process and one SQLite database. One change risks affecting unrelated domains. The initial demo workload is tiny and synthetic; these are **design risks**, not measured production outages.

**Target:** extract inventory into its own service and data store while customers continue to reach all endpoints through one API gateway. Users and orders remain on the old service until they can be migrated safely. This is a controlled Strangler Fig migration rather than a big-bang rewrite.

## Phased roadmap

| Phase | Technical action | Gate to advance | Rollback |
| --- | --- | --- | --- |
| 0. Assess | Inventory dependencies, authentication and sessions, contracts, latency, data ownership, SLA/RTO/RPO | Owners identify critical contracts and transactions | No traffic change |
| 1. Introduce gateway | Send all clients to gateway; routes still target monolith | Route parity, logs/metrics, same-origin compatibility | Restore old ingress |
| 2. Extract inventory | Build new independent service/database; migrate snapshot; design future CDC | Data parity, validation, ownership boundaries, compatibility tests | Leave inventory routed to legacy |
| 3. Cut over | Update gateway mapping for inventory and gracefully reload; canary/shadow in production first | No unexpected 4xx/5xx, acceptable p95, no replication lag, rollback tested | Route inventory to legacy |
| 4. Expand | Migrate orders/users by value and coupling, including sessions and transaction boundaries | End-to-end QA, security, monitoring | Per-route rollback |
| 5. Retire | Remove old paths only when no clients or data dependencies remain | Business signoff, backup/retention, audit requirements | Keep archived restore plan |

## Data decoupling and real migration limitations

The demonstration keeps **two separate SQLite database files on separate Docker volumes**. A one-time Python snapshot transfers legacy inventory rows into a modern-owned schema. It maps `stock_count` to `quantity_available` and `name` to `display_name` and checks the row count.

**Not solved by the prototype:** if inventory changes while the snapshot is being copied or afterward, there is no ongoing replication; source and target can diverge. This is intentional and documented, not a claim that dual-writing/CDC is implemented. Production migration requires a clear owner of writes, schema mapping, change capture and lag monitoring, idempotency, versioned events or outbox, replay/recovery, consistency checks, and a short controlled ownership switchover. Avoid unsynchronized dual writes: they can succeed on one side and fail on the other.

Also investigate how legacy auth cookies, session storage, distributed transactions, and error handling behave through the gateway; the demo has no authentication and does not prove session continuity. Repeated requests should use contract and integration tests. For API backward compatibility, the demo deliberately changes schema versions to prove cutover, but real clients would need a stable adapter or versioned routes.

## Evaluated tools (match tool to problem)

| Tool | Appropriate use | Not appropriate for |
| --- | --- | --- |
| **AWS Application Migration Service (MGN)** | Server replication and rehosting from an on-premises workload to AWS; good for initial infrastructure relocation | Automatically decomposing business logic, rewriting API contracts, or extracting a microservice |
| **AWS Database Migration Service (DMS)** | Full-load data migration and ongoing CDC for supported database engines/configurations | Refactoring monolith source code or extracting domain logic; it is not being used by the SQLite demo |
| **Debezium** | Streaming supported DB changes through CDC connectors, e.g., PostgreSQL logical decoding | Automatically resolving business ownership, schema contracts, or bidirectional conflicts |
| **Docker Compose + Nginx** | Local reproducible split-service routing, testing and controlled proxy cutover | Production migration orchestration or server replication on their own |

Sources: [AWS MGN](https://aws.amazon.com/migration-and-modernization/applications/), [AWS DMS CDC](https://docs.aws.amazon.com/dms/latest/userguide/CHAP_Task.CDC.html), [Debezium PostgreSQL](https://debezium.io/documentation/reference/stable/connectors/postgresql.html), [NGINX reload](https://nginx.org/en/docs/beginners_guide.html).

## Operating and rollback decisions

- **Ingress continuity:** Client public origin is unchanged; only Nginx upstream mapping changes, followed by a graceful reload.
- **Failure isolation:** Modern inventory does not call legacy at request time and owns separate data. Legacy failure still breaks legacy routes (expected HTTP 502).
- **Cutover checkpoints:** Snapshot complete; source-target parity; compatibility tests; p95, error rates, routing logs; operation on rollback; no hidden state coupling.
- **Production fallback:** Toggle route to legacy if the legacy data copy is still valid and writes have not moved ownership. After new writes begin on the modern service, blind rollback may lose data; use reverse synchronization or a planned freeze, not just a proxy switch.
- **Observability:** Monitor per-route error percentage, latency percentiles, 502 rate, source-target drift, CDC lag (once implemented), and rollback signals.
- **Security:** Real setup would require auth/session continuity, TLS, secrets, data access control, backup, and audit logging. The demo is localhost-only.
