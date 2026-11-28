import logging
import os
import signal
import threading
import time
import requests

from pydantic import ValidationError
from prometheus_client import Counter, Histogram, start_http_server

from .broker import settings, topic
from .events import Event
from .storage import SearchIndex, archive_from_env

log = logging.getLogger(__name__)
processed = Counter("telemetry_consumer_events_total", "Consumer processing attempts", ["result"])
age = Histogram("telemetry_event_age_seconds", "Event age at successful processing",
                buckets=(1, 5, 10, 30, 60, 120, 300, 600, 1800))


def persist(event, archive, index):
    # Deterministic object and document IDs allow re-delivery after partial failure.
    archive.put(event)
    index.put(event)


def commit_record(consumer, message):
    # A synchronous commit can return partition-specific errors without raising.
    partitions = consumer.commit(message=message, asynchronous=False) or []
    errors = [str(partition.error) for partition in partitions if partition.error]
    if errors:
        raise RuntimeError("Kafka offset commit failed: " + "; ".join(errors))


def handle(message, consumer, archive, index):
    try:
        event = Event.model_validate_json(message.value())
    except ValidationError:
        log.error("Invalid event at partition %s offset %s; skipping", message.partition(), message.offset())
        processed.labels("invalid").inc()
        commit_record(consumer, message)
        return
    persist(event, archive, index)
    commit_record(consumer, message)
    processed.labels("ok").inc()
    age.observe(max(0, time.time() - event.timestamp.timestamp()))


def main():
    from confluent_kafka import Consumer
    logging.basicConfig(level=logging.INFO)
    start_http_server(9100)
    for label in ("ok", "error", "invalid"):
        processed.labels(label)
    stopping = threading.Event()
    for sig in (signal.SIGINT, signal.SIGTERM):
        signal.signal(sig, lambda *_: stopping.set())
    archive = archive_from_env()
    index = SearchIndex(os.getenv("ELASTIC_URL", "http://elasticsearch:9200"))
    while not stopping.is_set():
        try:
            index.initialize()
            break
        except requests.RequestException:
            log.exception("Waiting for Elasticsearch")
            stopping.wait(5)
    if stopping.is_set():
        return
    consumer = Consumer({"bootstrap.servers": settings(), "group.id": "archive-index-v1",
                         "auto.offset.reset": "earliest", "enable.auto.commit": False,
                         "enable.auto.offset.store": False, "max.poll.interval.ms": 300000})
    consumer.subscribe([topic()])
    try:
        while not stopping.is_set():
            message = consumer.poll(1)
            if message is None:
                continue
            if message.error():
                log.warning("Kafka: %s", message.error())
                continue
            try:
                handle(message, consumer, archive, index)
            except Exception:
                processed.labels("error").inc()
                log.exception("Processing failed; exiting without committing this record")
                # Restart from the last committed offset; do not advance past failed writes.
                raise
    finally:
        consumer.close()



if __name__ == "__main__":
    main()
