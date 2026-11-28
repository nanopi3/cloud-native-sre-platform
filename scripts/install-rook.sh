#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
: "${LAB_CONTEXT:?Set LAB_CONTEXT to the disposable cluster context}"
[[ $(kubectl config current-context) == "$LAB_CONTEXT" ]] || { echo 'Wrong cluster context' >&2; exit 1; }
[[ ${CONFIRM_DISPOSABLE_CLUSTER:-} == "$LAB_CONTEXT" ]] || { echo 'Confirm the disposable context in CONFIRM_DISPOSABLE_CLUSTER' >&2; exit 1; }
: "${CEPH_NODE:?Set CEPH_NODE to the Kubernetes node name}"
: "${CEPH_DEVICE:?Set CEPH_DEVICE to the dedicated unused raw block device on that node}"
[[ "$CEPH_NODE" =~ ^[a-zA-Z0-9.-]+$ && "$CEPH_DEVICE" =~ ^/dev/[a-zA-Z0-9_./:-]+$ ]] || { echo 'Invalid node/device'; exit 1; }
kubectl get node "$CEPH_NODE" >/dev/null
[[ ${CONFIRM_RAW_DEVICE:-} == "$CEPH_DEVICE" ]] || { echo 'Inspect lsblk and wipefs -n on the node first. Set CONFIRM_RAW_DEVICE to the exact unused disk; Ceph will consume it.'; exit 1; }
version=${ROOK_VERSION:-v1.18.0}
url="https://raw.githubusercontent.com/rook/rook/$version/deploy/examples"
for file in crds.yaml common.yaml operator.yaml; do kubectl apply -f "$url/$file"; done
kubectl -n rook-ceph rollout status deployment/rook-ceph-operator --timeout=300s
sed -e "s|__NODE__|$CEPH_NODE|g" -e "s|__DEVICE__|$CEPH_DEVICE|g" storage/rook/cluster.yaml.tmpl | kubectl apply -f -
echo 'Wait for CephCluster Ready and verify an OSD exists before applying the object store.'
echo 'kubectl -n rook-ceph get cephcluster,pods'
echo 'kubectl apply -f storage/rook/object-store.yaml'
