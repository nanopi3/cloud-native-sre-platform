#!/usr/bin/env bash
set -euo pipefail
# Run only against a disposable cluster. A context guard prevents accidental production use.
: "${LAB_CONTEXT:?Set LAB_CONTEXT to the disposable kubectl context}"
[[ $(kubectl config current-context) == "$LAB_CONTEXT" ]] || { echo 'Wrong context'; exit 1; }
[[ ${CONFIRM_CHAOS:-} == yes ]] || { echo 'Set CONFIRM_CHAOS=yes to delete one lab worker'; exit 1; }
replicas=$(kubectl -n telemetry get deployment worker -o jsonpath='{.spec.replicas}')
[[ "$replicas" -ge 2 ]] || { echo 'Need at least two worker replicas'; exit 1; }
kubectl -n telemetry rollout status deployment/worker --timeout=120s
before=$(kubectl -n telemetry get pods -l app=worker -o jsonpath='{range .items[*]}{.metadata.name}{"\n"}{end}')
pod=$(printf '%s\n' "$before" | head -n 1)
start=$(date +%s)
kubectl -n telemetry delete pod "$pod" --wait=true --timeout=90s
for ((i=0;i<120;i++)); do
  ready=$(kubectl -n telemetry get deployment worker -o jsonpath='{.status.readyReplicas}')
  count=$(kubectl -n telemetry get pods -l app=worker --field-selector=status.phase=Running -o name | wc -l)
  if [[ ${ready:-0} -ge $replicas && $count -ge $replicas ]]; then
    # A Ready pod is not sufficient: require an indexed event from its hostname.
    replacement=$(kubectl -n telemetry get pods -l app=worker -o jsonpath='{range .items[*]}{.metadata.name}{"\n"}{end}' | grep -Fvx -f <(printf '%s\n' "$before") | head -n 1 || true)
    if [[ -n "$replacement" ]] && kubectl -n telemetry exec deployment/consumer -- python -c       'import requests,sys; q={"size":1,"query":{"bool":{"filter":[{"term":{"source":sys.argv[1]}},{"range":{"timestamp":{"gte":int(sys.argv[2])*1000,"format":"epoch_millis"}}}]}}}; r=requests.post("http://elasticsearch:9200/network-events/_search",json=q,timeout=3); r.raise_for_status(); sys.exit(0 if r.json()["hits"]["hits"] else 1)' "$replacement" "$start" >/dev/null 2>&1; then
      echo "worker_recovery_seconds=$(( $(date +%s) - start )) replacement=$replacement event=indexed"
      exit 0
    fi
  fi
  sleep 1
done
echo 'Recovery timed out' >&2; exit 1
