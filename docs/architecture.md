# Design notes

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


## Event contract

One event represents an HTTP request measured from a worker to a configured target. A sample payload:

```json
{
  "event_id": "ff454338-3094-4f07-bfdc-5fdb4ca36c1e",
  "timestamp": "2025-01-01T12:00:00Z",
  "source": "worker-1",
  "target": "demo-api",
  "latency_ms": 25.4,
  "status": "ok",
  "http_status": 200
}
```

The request measures time to response headers. It does not measure transfer throughput. No target URLs are accepted through the ingestion API. The worker reads its target URL from its own trusted runtime configuration. A 2xx response counts as a successful probe.

For a generic integration, set `INGEST_TOKEN` in `.env` and recreate the API. The `/events` endpoint accepts this schema with `Authorization: Bearer <token>`. It returns 202 only after Kafka acknowledges delivery. Use a stable event ID for retries of the same event. The API is disabled by default. For a Kubernetes deployment provide the token through a separately managed Secret, not Git.

## Persistence

A consumer writes the raw record first and then indexes it. The Kafka offset is committed only after both operations succeed. A crash between operations may repeat a write, but the object name and Elasticsearch document ID derive from the event ID. Invalid messages are skipped explicitly. Producers use idempotent Kafka writes; this is not an end-to-end exactly-once guarantee.

## Why two archive profiles?

The file backend lets a laptop exercise the data path without managing a storage cluster. The S3 backend targets a real Ceph RGW bucket when available. The adapter can also be pointed at another S3-compatible service, but that is not a Ceph test.

## Metrics

Probe latency, probe success, publication attempts, consumer attempts, event processing age and scrape health are exposed. Worker replicas are discovered individually by Prometheus in Kubernetes. The 99% probe-success alert is a demonstration target evaluated over five minutes, not a customer SLA. Missing samples are not counted as successful requests.

## Boundaries and failure modes

The worker probes only its configured endpoint. The API and worker publish records to Kafka; the consumer writes to the archive and Elasticsearch before committing the offset. If either write or the offset commit fails, the consumer exits so an orchestrator can restart it from the last committed position. Repeated delivery can overwrite the same archive object and Elasticsearch document. Kafka producer acknowledgement does not make the two storage systems transactional. An extended broker outage can lose worker probes because no durable producer spool is configured.

The filesystem archive is a local development profile. Rook-Ceph is a separate, unverified Kubernetes profile; a single OSD cannot demonstrate host or disk fault tolerance. Elasticsearch security is disabled in the local example and must remain isolated. Event age is not Kafka consumer offset lag.
