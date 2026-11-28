# Cloud-native SRE platform

A small network telemetry lab. It sends HTTP probe results through Kafka, indexes them in Elasticsearch and keeps the original events in an archive. Prometheus collects operational metrics; Grafana displays probe health and processing behaviour. The same application can run locally or on Kubernetes, with a Ceph-backed archive in the latter case.

```mermaid
flowchart LR
    W[Python probes] --> K[Kafka]
    A[Optional ingestion API] --> K
    K --> C[Consumer]
    C --> E[Elasticsearch]
    C --> S[File or Ceph RGW archive]
    W -. metrics .-> P[Prometheus]
    C -. metrics .-> P
    A -. metrics .-> P
    P --> G[Grafana]
```

Terraform defines an optional Hetzner Cloud node and an optional dedicated volume. Argo CD reconciles Kubernetes configuration from Git. The `chaos/` directory contains scoped fault experiments. This is a single-node engineering lab, not a production or high-availability deployment.

## Local run

Requirements: Docker Engine and Compose v2, about 6–8 GB free RAM and 20 GB free disk. Elasticsearch may require `sudo sysctl -w vm.max_map_count=262144` on Linux. Keep all ports on loopback. Images and Python packages are downloaded on the first build.

```sh
make up
make smoke
```

The default worker probes an internal HTTP endpoint. No external service or account is needed. Allow a few minutes for the broker and search engine to initialize.

| Component | Local URL |
| --- | --- |
| API | http://127.0.0.1:8080/docs |
| Elasticsearch | http://127.0.0.1:9200 |
| Prometheus | http://127.0.0.1:9090 |
| Grafana | http://127.0.0.1:3000 |

Grafana uses `admin` / `local-demo-only` by default; change `GRAFANA_PASSWORD` before the first startup. Select the **Network telemetry** dashboard. Prometheus evaluates seven sample alert rules; no notification receiver is configured.

```sh
curl -s http://127.0.0.1:9200/network-events/_search?pretty
# Raw records:
docker compose exec consumer ls /archive
make down
```

`make down` preserves volumes. `docker compose down -v` deletes the lab's volumes and data. Do not use it for routine shutdown.

## Kubernetes and cloud

See [deployment notes](docs/deployment.md) for local Kubernetes, Terraform, Rook-Ceph and GitOps. The base uses a filesystem PVC; the Ceph overlay uses a real Rook object bucket and its generated credentials. The Ceph deployment needs an unused raw block device. A 16 GB node is a starting point, not a guaranteed minimum. The cloud profile incurs charges.

## Reliability experiments

See [runbook](docs/reliability.md) for consumer interruption, reconciliation and worker recovery. All experiments are restricted to a disposable lab. Kafka and Ceph are configured without replication here; do not use their failure as evidence of high availability.

## Tests

```sh
python3 -m venv .venv
. .venv/bin/activate
pip install -r requirements-dev.txt
make test
```

Unit tests cover schema validation, HTTP probes, ingestion authentication and offset handling after partial persistence failure. The CI workflow also defines a Compose smoke test, manifest rendering and Terraform validation. The image publication workflow is manual.

## Scope and limitations

- Kafka delivery is acknowledged by the producer, but a failed probe publication is logged and not durably spooled. Consumer delivery is at least once. Deterministic event IDs allow archive and index writes to be repeated without creating additional records.
- Malformed broker messages are logged and skipped. There is no dead-letter topic. Event age measures processing delay, not Kafka offset lag.
- The archive and index are not transactional; retrying can repair partial writes. No distributed transaction is attempted.
- Demo endpoints use plain HTTP, Kafka has no authentication, and Elasticsearch security is disabled. Keep the lab isolated; never expose it as a public service. Use a real secret and TLS if accepting data from other systems.
- No automatic disk cleanup for Elasticsearch or archive data is implemented. Kafka retention is 24 hours and Prometheus retention is two days. Watch disk usage and tear down the lab when finished.
- The single-node cloud profile and Ceph replication factor of one deliberately trade resilience for cost. No SLA, benchmark result or production claim is implied.

See [architecture and decisions](docs/architecture.md) for the event contract and trade-offs.

Validation is documented in [test results](docs/test-results.md). Kubernetes, Ceph and cloud provisioning remain unverified at runtime.

### Work still to verify or implement

- Run Ceph, K3s, Argo CD, GitOps drift reconciliation and Kubernetes fault experiments in an explicitly authorized disposable cluster. The Rook configuration has not been tested against actual devices.
- Remediate or assess the high and critical base-image findings recorded in the test results, then rescan.
- Automate the consumer-stop/restart offset-and-event-ID recovery experiment; the experiment recorded in the test results was performed manually.
- Add Elasticsearch retention, a durable producer spool, automated image scanning and an exporter for actual Kafka consumer offset lag. Event processing age is not consumer lag.
- Extend and validate network policies, resource alerts and Kubernetes probes for all services. The demo must remain isolated; its default security settings are not suitable for public deployment.
