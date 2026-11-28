#!/usr/bin/env bash
set -euo pipefail
: "${LAB_CONTEXT:?Set LAB_CONTEXT to the disposable context}"
[[ $(kubectl config current-context) == "$LAB_CONTEXT" ]] || { echo 'Wrong context' >&2; exit 1; }
[[ ${CONFIRM_CHAOS:-} == yes ]] || { echo 'Set CONFIRM_CHAOS=yes' >&2; exit 1; }
start=$(date +%s)
kubectl -n telemetry scale deployment worker --replicas=1
for ((i=0;i<120;i++)); do
  replicas=$(kubectl -n telemetry get deployment worker -o jsonpath='{.spec.replicas}')
  if [[ "$replicas" == 2 ]]; then
    echo "drift_reconciliation_seconds=$(( $(date +%s) - start ))"
    exit 0
  fi
  sleep 1
done
echo 'Desired replicas were not restored within 120 seconds' >&2
exit 1
