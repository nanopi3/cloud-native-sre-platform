#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
: "${LAB_CONTEXT:?Set LAB_CONTEXT to the disposable context}"
[[ $(kubectl config current-context) == "$LAB_CONTEXT" ]] || { echo 'Wrong context' >&2; exit 1; }
[[ ${CONFIRM_CHAOS:-} == yes ]] || { echo 'Set CONFIRM_CHAOS=yes' >&2; exit 1; }
case ${1:-} in
  network-delay|pod-failure) experiment=$1 ;;
  *) echo 'Choose network-delay or pod-failure' >&2; exit 1 ;;
esac
case ${2:-} in
  apply|delete) action=$2 ;;
  *) echo 'Choose apply or delete' >&2; exit 1 ;;
esac
kubectl "$action" -f "chaos/$experiment.yaml"
