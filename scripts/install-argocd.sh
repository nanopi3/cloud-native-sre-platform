#!/usr/bin/env bash
set -euo pipefail
: "${ARGO_VERSION:=v2.14.11}"
kubectl create namespace argocd --dry-run=client -o yaml | kubectl apply -f -
kubectl apply -n argocd -f "https://raw.githubusercontent.com/argoproj/argo-cd/$ARGO_VERSION/manifests/install.yaml"
kubectl -n argocd rollout status deployment/argocd-server --timeout=300s
