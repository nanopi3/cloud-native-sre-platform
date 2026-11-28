import os
import secrets
import time

from fastapi import FastAPI, HTTPException, Header
from prometheus_client import Counter, make_asgi_app

from .broker import Publisher
from .events import Event

app = FastAPI(title="Network telemetry")
app.mount("/metrics", make_asgi_app())
accepted = Counter("telemetry_ingest_events_total", "External events", ["result"])


@app.get("/healthz")
def health():
    return {"status": "ok"}


@app.get("/readyz")
def readiness():
    # Liveness does not imply the broker is reachable.
    try:
        metadata = Publisher().producer.list_topics(timeout=2)
        if not metadata.brokers:
            raise RuntimeError("No broker metadata")
    except Exception:
        raise HTTPException(503, "Broker unavailable")
    return {"status": "ready", "broker": "available"}


@app.get("/probe")
def probe():
    # A controlled target for the default lab; delay is bounded.
    time.sleep(min(2, max(0, float(os.getenv("DEMO_DELAY_MS", "25")) / 1000)))
    return {"status": "ok"}


@app.post("/events", status_code=202)
def ingest(event: Event, authorization: str = Header(default="")):
    token = os.getenv("INGEST_TOKEN", "")
    if not token:
        raise HTTPException(503, "External ingestion is disabled")
    if not secrets.compare_digest(authorization, f"Bearer {token}"):
        raise HTTPException(401, "Invalid token")
    try:
        Publisher().send(event)
    except Exception:
        accepted.labels("error").inc()
        raise HTTPException(503, "Broker unavailable")
    accepted.labels("ok").inc()
    return {"event_id": str(event.event_id)}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8080)
