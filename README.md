# Cloud-native SRE tooling

Lab consisting of various components to probe over HTTP via a worker, publish these to Kafka, index into Elasticsearch, and store all events to an archive. Various system metrics would be available from Prometheus, and a range of information about probes and subsequent processing is plotted by Grafana. All of this can be run on the local machine or deployed to any suitable form of Kubernetes, using Ceph for the archive.

An optional single node and volume can be created on Hetzner Cloud using Terraform. Various aspects of the Kubernetes deployment are managed via Git using ArgoCD. Various failures may be induced under controlled conditions, as described under chaos/. As the name suggests, this should be run on only one node, and there is no redundancy.
## Architecture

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

## Run on local machine

Requires Docker with the compose plugin. Approximately 6-8GB of memory, 20GB of disk space. May be necessary to increase vm.max_map_count to at least 262144 with sudo, for Elasticsearch. All ports should listen only on 127.0.0.1. Various container images and other dependencies will be fetched as required during initial startup.

```sh
make up
make smoke
```

The out-of-the-box configuration will probe URLs served within the system itself, so nothing else is required. Expect it to take several minutes before all components, especially Kafka and Elasticsearch, are ready.

| Component | URL |
| --- | --- |
| API | http://127.0.0.1:8080/docs |
| Elasticsearch | http://127.0.0.1:9200 |
| Prometheus | http://127.0.0.1:9090 |
| Grafana | http://127.0.0.1:3000 (admin / local-demo-only) |

Password can and should be changed via GRAFANA_PASSWORD prior to initial start-up. There is a pre-defined dashboard "Network telemetry". Various, currently 7, trivial alerts are defined against Prometheus data, but no alert notification mechanism.

Events can be viewed directly with, for example:
```sh
curl -s http://127.0.0.1:9200/network-events/_search?pretty
```
and in the archive:
```sh
docker compose exec consumer ls /archive
```
Shut down with:
```sh
make down
```
which leaves all volumes intact. docker compose down -v removes all volumes created by this system, that is, all data; it should therefore only be used with care.
## Deploy to Kubernetes and optionally to the cloud

Various notes on running with Kubernetes locally, creating cloud nodes, setting up Ceph via Rook, and aspects of GitOps. By default this would use a simple volume (PVC) to store the archive, whereas the addition of Ceph would use Object storage, and associated user and password, created and managed by Rook. It is assumed there will be at least one spare block device available. At least 16GB RAM seems appropriate for a cloud node, although this is in no way definitive. Obvious costs will be incurred for resources created.
## Failures

Notes on causing various failures, principally to the consumer, observing reconciliation, and returning workers to normal operation. These should be self-explanatory and only carried out on an appropriate throw-away system. In particular, no replication of any kind is set up for Kafka or Ceph, so these should not be regarded as indicative of behaviour in any more robust system.
## Unit tests, CI

Create a Python environment, install prerequisites and run:
```sh
make test
```
There are various tests of message schemas, making probes, authorisation to publish to Kafka, continuation following failure part way through archiving and indexing an event. Further targets under CI include running under Compose as above, checking rendered manifests, and some checks of Terraform. Publishing images would be run manually as required.
## Caveats

Events may fail to publish to Kafka, although this would be evident from logs. There is no attempt to queue such events for subsequent retry. Consumers may receive some events more than once. All events have a unique ID, so re-archiving and re-indexing is idempotent.
Any invalid event received from Kafka would be logged and ignored, that is, there is no error queue. The "age" of an event reflects time taken to complete all action following it being issued by the worker.
Failure while writing to the archive and index could result in inconsistency between them, although repeated attempts would complete any outstanding operations. No attempt is made to make these atomically consistent.
All URLs to be probed in the example configuration are simple unencrypted HTTP, there is no authorisation mechanism for publishing to Kafka, all security features of Elasticsearch are switched off, and so on. It is essential that access to all components of this system is tightly controlled and it would be wholly inappropriate to make any interface available to third parties. Suitable mechanisms, including secrets and encryption, would need to be introduced.
No mechanism to limit disk space consumed by archived events and by Elasticsearch. Events will remain in Kafka for only 24 hours, and Prometheus data for only 2 days. Appropriate monitoring is necessary and the whole system should be decommissioned as soon as no longer required.
The provision of a single node in the cloud, and related Ceph configuration of replication over 1 drive only, are all expected to result in poor availability in return for lower cost. Nothing should be read into any performance measurements, and obviously no SLA or similar.

Further description of messages exchanged and rationale for various features and omissions.
A range of checks and measurements under various conditions can be found under Test results. Various deployments, in particular involving Ceph and cloud resources, have not actually been tried.
## Outstanding

Various tests, in particular involving Ceph, on a suitable K3s installation, including ArgoCD response to out-of-band changes, and other failure modes, to be carried out on appropriate cluster. No tests directly against available block devices with the current Rook parameters.
Investigate and fix, or justify, various high and critical issues reported on underlying images, re-run scans.
Consumer failures and subsequent restart, to check offsets and event IDs, currently only manually as described under Test results, to be automated.
Mechanisms to restrict data retained by Elasticsearch; queue events pending successful transfer to Kafka; periodic scan of deployed images; monitoring of actual offsets of Kafka consumers. Note difference between the latter and event age.
Further appropriate restrictions on inter-communication between components, monitoring and alerts on resources available to processes, and health checks within Kubernetes. Emphasised again that all manner of checks would be needed before exposing any interface, and that many parameters are set purely for ease of demonstration.
