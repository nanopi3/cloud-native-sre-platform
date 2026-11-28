import os
from pathlib import Path
from tempfile import NamedTemporaryFile

import requests


class FileArchive:
    def __init__(self, directory):
        self.directory = Path(directory)
        self.directory.mkdir(parents=True, exist_ok=True)

    def put(self, event):
        path = self.directory / f"{event.event_id}.json"
        name = None
        try:
            with NamedTemporaryFile(dir=self.directory, delete=False) as temp:
                name = temp.name
                temp.write(event.model_dump_json().encode())
                temp.flush()
                os.fsync(temp.fileno())
            os.replace(name, path)
        finally:
            if name is not None:
                Path(name).unlink(missing_ok=True)


class S3Archive:
    def __init__(self):
        import boto3
        from botocore.config import Config
        endpoint = os.environ.get("S3_ENDPOINT") or (
            f"http://{os.environ['BUCKET_HOST']}:{os.environ['BUCKET_PORT']}")
        self.bucket = os.environ["BUCKET_NAME"]
        self.client = boto3.client("s3", endpoint_url=endpoint, region_name="us-east-1",
                                   config=Config(signature_version="s3v4", s3={"addressing_style": "path"},
                                                 connect_timeout=3, read_timeout=5,
                                                 retries={"total_max_attempts": 2}))

    def put(self, event):
        self.client.put_object(Bucket=self.bucket, Key=f"events/{event.event_id}.json",
                               Body=event.model_dump_json().encode(), ContentType="application/json")


class SearchIndex:
    def __init__(self, endpoint):
        self.endpoint = endpoint.rstrip("/")

    def initialize(self):
        url = f"{self.endpoint}/network-events"
        mapping = {"settings": {"number_of_shards": 1, "number_of_replicas": 0},
                   "mappings": {"properties": {"timestamp": {"type": "date"},
                   "source": {"type": "keyword"}, "target": {"type": "keyword"},
                   "status": {"type": "keyword"}, "latency_ms": {"type": "double"}}}}
        response = requests.put(url, json=mapping, timeout=5)
        if response.status_code == 400 and response.json().get("error", {}).get("type") == "resource_already_exists_exception":
            return
        response.raise_for_status()

    def put(self, event):
        response = requests.put(f"{self.endpoint}/network-events/_doc/{event.event_id}",
                                json=event.model_dump(mode="json"), timeout=5)
        response.raise_for_status()


def archive_from_env():
    backend = os.getenv("ARCHIVE_BACKEND", "file")
    if backend == "s3":
        return S3Archive()
    if backend == "file":
        return FileArchive(os.getenv("ARCHIVE_DIR", "/archive"))
    raise ValueError(f"Unknown archive backend: {backend}")
