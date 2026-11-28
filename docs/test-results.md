# Validation results

Checks run on 2026-11-28 against the supplied archive in an isolated directory:

- `python -m pytest -q`: 19 passed, one third-party deprecation warning.
- `python -m compileall -q sre_platform tests`: passed.
- `bash -n` on each file in `scripts/`: passed.
- `docker compose config -q`: passed.
- `docker compose -p isolated-sre-review build`: passed.
- `kustomize build kubernetes/base` and `kustomize build kubernetes/overlays/ceph`: passed; rendered Ceph overlay has no filesystem archive PVC.
- `gitleaks dir --no-banner --redact .`: no findings. This does not replace manual review.

No cloud resources, clusters, Ceph devices, or production systems were accessed. Further results are recorded only after the relevant experiment completes. CI has not been run.
- `terraform fmt -check -recursive`, `terraform init -backend=false` and `terraform validate`: passed after formatting and pinning provider 1.70.2. No apply or destroy.
- `pip-audit -r requirements.txt`: initially reported vulnerable dependencies; after updating FastAPI and requests, no known vulnerabilities were reported by that scan.
- Local isolated Compose integration: Kafka 3.9.1, Elasticsearch 8.17.3, API, worker, consumer and Prometheus ran. The improved smoke script found a new event with the same ID in the archive and Elasticsearch and confirmed API and Prometheus readiness.
- Consumer recovery: while the consumer was stopped, a partition showed committed offset 2 and log-end offset 4. After restart, all three partitions reported lag 0, and a newly archived event was found in Elasticsearch. This is one local experiment, not a proof of loss-free operation in all failure modes.
- `docker stats --no-stream`, one idle-ish snapshot: Kafka 336.3 MiB / 4.01% CPU, Elasticsearch 746.9 MiB / 1.42%, API 40.28 MiB, worker 27.64 MiB, consumer 30.76 MiB, Prometheus 21.02 MiB. Each figure is a momentary observation, not a capacity benchmark.

The updated producer retry behaviour is covered by unit tests; 21 tests passed after the change. Kafka consumer lag was inspected with its command-line group tool, not exposed as a Prometheus metric. Ceph, K3s, Rook, Argo CD, Terraform provisioning and GitHub Actions have not been runtime verified.

The final unit-test run contained 22 passing tests. A subsequent local smoke test using the updated readiness endpoint passed with a newly generated matching event. `promtool check rules` accepted all seven local alert rules. The final resource snapshot above is from before these last changes. Chaos scripts and Kubernetes readiness behaviour have not been exercised on a cluster.

- `trivy image --severity HIGH,CRITICAL sre-lab:dev` reported 71 HIGH and 3 CRITICAL findings in Debian packages and none in Python packages, using the vulnerability database available on 2026-11-28. Findings include packages without available fixes. This image is not a production-ready security baseline; rebuild from updated images and re-scan before use. The scanner reports findings, not confirmed exploitability.
