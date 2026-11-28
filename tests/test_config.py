from pathlib import Path
import json
import yaml

ROOT = Path(__file__).resolve().parents[1]


def test_yaml_parse():
    for path in ROOT.rglob('*.yaml'):
        if '.github' in path.parts:
            continue
        list(yaml.safe_load_all(path.read_text()))
    for path in (ROOT / 'monitoring').rglob('*.yml'):
        list(yaml.safe_load_all(path.read_text()))


def test_kubernetes_services_and_workloads():
    docs = list(yaml.safe_load_all((ROOT / 'kubernetes/base/resources.yaml').read_text()))
    services = {d['metadata']['name'] for d in docs if d['kind'] == 'Service'}
    deployments = {d['metadata']['name'] for d in docs if d['kind'] == 'Deployment'}
    assert services == deployments == {'api', 'worker', 'consumer', 'kafka', 'elasticsearch', 'prometheus', 'grafana'}


def test_dashboard_has_metrics():
    dashboard = json.loads((ROOT / 'monitoring/grafana/dashboards/telemetry.json').read_text())
    assert len(dashboard['panels']) == 6
