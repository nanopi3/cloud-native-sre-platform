import logging
import os
import socket
import signal
import threading
import time

import requests
from prometheus_client import Counter, Histogram, start_http_server

from .broker import Publisher
from .events import Event

log = logging.getLogger(__name__)
probes = Counter("telemetry_probes_total", "Completed probes", ["result"])
latency = Histogram("telemetry_probe_latency_seconds", "HTTP probe duration",
                    buckets=(.01, .025, .05, .1, .25, .5, 1, 2, 5, 10))
published = Counter("telemetry_publish_total", "Broker publication attempts", ["result"])


def measure(url, source, target):
    start = time.monotonic()
    status = None
    try:
        with requests.get(url, timeout=(2, 4), allow_redirects=False, stream=True) as response:
            status = response.status_code
    except requests.RequestException:
        pass
    seconds = time.monotonic() - start
    result = "ok" if status is not None and 200 <= status < 300 else "error"
    return Event(source=source, target=target, latency_ms=seconds * 1000,
                 status=result, http_status=status)


def main():
    logging.basicConfig(level=logging.INFO)
    start_http_server(9100)
    publisher = Publisher()
    url = os.getenv("PROBE_URL", "http://api:8080/probe")
    source = os.getenv("WORKER_ID", socket.gethostname())
    target = os.getenv("TARGET_ID", "demo-api")
    interval = max(1, float(os.getenv("PROBE_INTERVAL", "10")))
    for label in ("ok", "error"):
        probes.labels(label)
        published.labels(label)
    stopping = threading.Event()
    for sig in (signal.SIGINT, signal.SIGTERM):
        signal.signal(sig, lambda *_: stopping.set())
    while not stopping.is_set():
        event = measure(url, source, target)
        probes.labels(event.status).inc()
        latency.observe(event.latency_ms / 1000)
        try:
            publisher.send(event)
            published.labels("ok").inc()
        except Exception:
            published.labels("error").inc()
            log.exception("Publication failed; this probe may be lost")
        stopping.wait(interval)


if __name__ == "__main__":
    main()
