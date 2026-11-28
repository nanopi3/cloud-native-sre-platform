import os
import time


def settings():
    return os.getenv("KAFKA_BOOTSTRAP", "kafka:9092")


def topic():
    return os.getenv("KAFKA_TOPIC", "network-events")


class Publisher:
    def __init__(self):
        from confluent_kafka import Producer
        self.producer = Producer({"bootstrap.servers": settings(), "enable.idempotence": True,
                                  "delivery.timeout.ms": 5000})

    def send(self, event):
        # Reuse the event ID on every attempt. Ambiguous timeouts can duplicate
        # a message; downstream sinks therefore use the ID as their key.
        last_error = None
        for attempt in range(3):
            errors = []
            try:
                self.producer.produce(topic(), key=str(event.event_id), value=event.model_dump_json(),
                                      on_delivery=lambda error, _, errors=errors: errors.append(error) if error else None)
                pending = self.producer.flush(6)
                if not pending and not errors:
                    return
                last_error = RuntimeError(f"Kafka delivery failed: pending={pending}, errors={errors}")
            except BufferError as exc:
                last_error = exc
            if attempt < 2:
                time.sleep(0.25 * (2 ** attempt))
        raise RuntimeError("Kafka delivery failed after 3 attempts") from last_error
