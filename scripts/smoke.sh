#!/usr/bin/env bash
set -euo pipefail
# Only events created after this script starts can satisfy the check.
start=$(date -u +%Y-%m-%dT%H:%M:%SZ)
for ((i=0;i<120;i++)); do
  if docker compose exec -T -e SMOKE_START="$start" consumer python - <<'PY'
import json, os
from pathlib import Path
from datetime import datetime
import requests
start = datetime.fromisoformat(os.environ['SMOKE_START'].replace('Z', '+00:00'))
for path in Path('/archive').glob('*.json'):
    try:
        event = json.loads(path.read_text())
        if datetime.fromisoformat(event['timestamp'].replace('Z', '+00:00')) < start:
            continue
        response = requests.get('http://elasticsearch:9200/network-events/_doc/' + event['event_id'], timeout=3)
        if response.ok and response.json().get('_source', {}).get('event_id') == event['event_id']:
            requests.get('http://api:8080/readyz', timeout=3).raise_for_status()
            requests.get('http://prometheus:9090/-/ready', timeout=3).raise_for_status()
            print('New matching event:', event['event_id'])
            raise SystemExit(0)
    except (ValueError, KeyError, OSError, requests.RequestException):
        continue
raise SystemExit(1)
PY
  then
    echo 'New event confirmed in archive and Elasticsearch; API and Prometheus are reachable.'
    exit 0
  fi
  sleep 3
done
echo 'No matching new event; inspect docker compose logs' >&2
exit 1
