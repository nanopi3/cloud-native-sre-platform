import json
from unittest.mock import Mock
from uuid import UUID

import pytest
from pydantic import ValidationError
from fastapi.testclient import TestClient

from sre_platform.api import app
from sre_platform.consumer import handle, persist
from sre_platform.events import Event
from sre_platform.storage import FileArchive, SearchIndex
from sre_platform.worker import measure


@pytest.fixture
def event():
    return Event(source="test-worker", target="demo", latency_ms=12, status="ok", http_status=200)


def test_roundtrip(event):
    assert Event.model_validate_json(event.model_dump_json()) == event


@pytest.mark.parametrize("changes", [{"latency_ms": -1}, {"latency_ms": float('nan')}, {"source": "../bad"}, {"timestamp": "2025-01-01T12:00:00"}, {"extra": 1}])
def test_invalid(event, changes):
    with pytest.raises(ValidationError):
        Event.model_validate({**event.model_dump(), **changes})


def test_idempotent_archive(tmp_path, event):
    archive = FileArchive(tmp_path)
    archive.put(event)
    archive.put(event)
    files = list(tmp_path.iterdir())
    assert len(files) == 1
    assert Event.model_validate_json(files[0].read_text()) == event


def test_partial_failure_does_not_commit(event):
    message, consumer, archive, index = Mock(), Mock(), Mock(), Mock()
    consumer.commit.return_value = []
    message.value.return_value = event.model_dump_json().encode()
    index.put.side_effect = RuntimeError("index down")
    with pytest.raises(RuntimeError):
        handle(message, consumer, archive, index)
    archive.put.assert_called_once_with(event)
    consumer.commit.assert_not_called()
    index.put.side_effect = None
    handle(message, consumer, archive, index)
    consumer.commit.assert_called_once_with(message=message, asynchronous=False)


def test_invalid_record_is_skipped():
    message, consumer, archive, index = Mock(), Mock(), Mock(), Mock()
    consumer.commit.return_value = []
    message.value.return_value = b'invalid'
    handle(message, consumer, archive, index)
    archive.put.assert_not_called()
    consumer.commit.assert_called_once()


def test_search_document_id(monkeypatch, event):
    put = Mock()
    monkeypatch.setattr('sre_platform.storage.requests.put', put)
    SearchIndex('http://example.test:9200').put(event)
    assert put.call_args.args[0].endswith(str(event.event_id))
    assert put.call_args.kwargs['json']['status'] == 'ok'


def test_probe_success(monkeypatch):
    get = Mock()
    get.return_value.__enter__ = Mock(return_value=Mock(status_code=200))
    get.return_value.__exit__ = Mock(return_value=False)
    monkeypatch.setattr('sre_platform.worker.requests.get', get)
    assert measure('http://example.test', 'worker', 'demo').status == 'ok'


def test_probe_failure(monkeypatch):
    import requests
    monkeypatch.setattr('sre_platform.worker.requests.get', Mock(side_effect=requests.Timeout))
    assert measure('http://example.test', 'worker', 'demo').status == 'error'


def test_ingest_disabled(monkeypatch, event):
    monkeypatch.delenv('INGEST_TOKEN', raising=False)
    client = TestClient(app)
    assert client.get('/healthz').status_code == 200
    assert client.post('/events', json=event.model_dump(mode='json')).status_code == 503


def test_ingest_auth(monkeypatch, event):
    monkeypatch.setenv('INGEST_TOKEN', 'test-only')
    publisher = Mock()
    monkeypatch.setattr('sre_platform.api.Publisher', publisher)
    client = TestClient(app)
    assert client.post('/events', json=event.model_dump(mode='json')).status_code == 401
    r = client.post('/events', json=event.model_dump(mode='json'), headers={'Authorization':'Bearer test-only'})
    assert r.status_code == 202
    publisher.return_value.send.assert_called_once_with(event)


def test_commit_partition_error_propagates(event):
    message, consumer, archive, index = Mock(), Mock(), Mock(), Mock()
    consumer.commit.return_value = []
    message.value.return_value = event.model_dump_json().encode()
    partition = Mock()
    partition.error = 'commit failed'
    consumer.commit.return_value = [partition]
    with pytest.raises(RuntimeError, match='offset commit failed'):
        handle(message, consumer, archive, index)


def test_temporary_archive_file_removed_on_write_failure(tmp_path, event, monkeypatch):
    def fail(_):
        raise OSError('disk failure')
    monkeypatch.setattr('sre_platform.storage.os.fsync', fail)
    with pytest.raises(OSError):
        FileArchive(tmp_path).put(event)
    assert list(tmp_path.iterdir()) == []


def test_publisher_retries_same_event_id(monkeypatch, event):
    from sre_platform.broker import Publisher
    producer = Mock()
    producer.flush.side_effect = [1, 0]
    publisher = Publisher.__new__(Publisher)
    publisher.producer = producer
    monkeypatch.setattr('sre_platform.broker.time.sleep', lambda _: None)
    publisher.send(event)
    assert producer.produce.call_count == 2
    assert [c.kwargs['key'] for c in producer.produce.call_args_list] == [str(event.event_id)] * 2


def test_publisher_retries_are_bounded(monkeypatch, event):
    from sre_platform.broker import Publisher
    publisher = Publisher.__new__(Publisher)
    publisher.producer = Mock()
    publisher.producer.flush.return_value = 1
    monkeypatch.setattr('sre_platform.broker.time.sleep', lambda _: None)
    with pytest.raises(RuntimeError, match='after 3 attempts'):
        publisher.send(event)
    assert publisher.producer.produce.call_count == 3


def test_readiness_reports_broker_status(monkeypatch):
    publisher = Mock()
    publisher.return_value.producer.list_topics.return_value.brokers = {1: object()}
    monkeypatch.setattr('sre_platform.api.Publisher', publisher)
    client = TestClient(app)
    assert client.get('/readyz').status_code == 200
    publisher.return_value.producer.list_topics.side_effect = RuntimeError('offline')
    assert client.get('/readyz').status_code == 503
