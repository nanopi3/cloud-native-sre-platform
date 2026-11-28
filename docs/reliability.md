# Reliability runbook

Use a disposable environment. Record the start time, baseline, observed recovery time and whether the experiment met its target. No measured results are included in this repository.

## Consumer outage (Compose)

1. Run `make smoke`; record the index count and recent event IDs.
2. `docker compose stop consumer`; wait 60 seconds. The worker should continue publishing while Kafka is available.
3. `docker compose start consumer`; wait until the count increases and processing-age metrics return to baseline.
4. Inspect `docker compose logs consumer` and the Grafana consumer panels. A rising index count alone is not proof that no events were lost; compare broker offsets and event IDs for a loss audit.

A write failure exits the consumer without committing the failed record. The restart policy retries from committed offsets. Use `docker compose logs --tail=100 consumer elasticsearch kafka` for diagnosis.

## Worker recovery (Kubernetes)

With two ready worker replicas, run the guarded experiment:

```sh
kubectl config current-context
LAB_CONTEXT='<disposable-context>' CONFIRM_CHAOS=yes bash scripts/chaos-test.sh
```

It deletes one worker and reports seconds until the desired number is ready and an event from a replacement is indexed. Suggested lab target: recovery within 60 seconds; actual timing depends on scheduling and image cache. Inspect probe metrics as well.

## GitOps drift

With the base Application synced and healthy, run `LAB_CONTEXT=<disposable-context> CONFIRM_CHAOS=yes bash scripts/gitops-drift.sh` in the lab. With automated self-healing enabled, Argo CD should restore two replicas. Inspect the Application sync status and record the observed time. Change replica count in Git for legitimate scaling.

## Chaos Mesh (optional)

Install Chaos Mesh following its official [installation instructions](https://chaos-mesh.org/docs/production-installation-using-helm/), selecting containerd and the actual runtime socket (K3s typically uses `/run/k3s/containerd/containerd.sock`). It requires privileged components; do not install it on a shared or production cluster for this lab.

Apply one experiment at a time only after confirming the current context and namespace:

```sh
LAB_CONTEXT=<disposable-context> CONFIRM_CHAOS=yes bash scripts/chaos-mesh.sh network-delay apply
# Inspect p95 latency and probe error rate; the experiment lasts 30 seconds.
LAB_CONTEXT=<disposable-context> CONFIRM_CHAOS=yes bash scripts/chaos-mesh.sh network-delay delete
LAB_CONTEXT=<disposable-context> CONFIRM_CHAOS=yes bash scripts/chaos-mesh.sh pod-failure apply
LAB_CONTEXT=<disposable-context> CONFIRM_CHAOS=yes bash scripts/chaos-mesh.sh pod-failure delete
```

Do not simulate a Ceph disk failure in the single-OSD profile: there is no redundant copy. To test Ceph resilience, design a separate three-node cluster with replication and verify recoverability before any fault injection.

## Example service objective

For illustration, use successful probes divided by all completed probes as the SLI, with a 99% objective over a rolling 30-day window. The error budget is 1% of the total number of probes; subtract failed probes to calculate the remaining budget. A period with no probes has no valid SLI. This example is not a measured SLA. The local Prometheus rules include missing telemetry, stalled consumers, publication failures and elevated latency and the bundled Kubernetes ConfigMap contains the same rules.
