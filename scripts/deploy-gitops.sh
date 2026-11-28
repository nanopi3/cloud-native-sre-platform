#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
: "${GIT_REPO:?Set GIT_REPO to your public Git repository HTTPS URL}"
: "${APP_IMAGE:?Set APP_IMAGE to a published container image (tag or digest)}"
GIT_REVISION=${GIT_REVISION:-main}
LAB_PATH=${LAB_PATH:-kubernetes/base}
[[ "$LAB_PATH" == kubernetes/base || "$LAB_PATH" == kubernetes/overlays/ceph ]] || exit 1
[[ "$GIT_REPO" =~ ^https://[A-Za-z0-9._/:-]+$ && "$APP_IMAGE" =~ ^[A-Za-z0-9._/@:-]+$ && "$GIT_REVISION" =~ ^[A-Za-z0-9._/-]+$ ]] || { echo 'Invalid Git/image reference'; exit 1; }
sed -e "s|__REPO__|$GIT_REPO|g" -e "s|__REVISION__|$GIT_REVISION|g" -e "s|__PATH__|$LAB_PATH|g" -e "s|__IMAGE__|$APP_IMAGE|g" gitops/application.yaml.tmpl | kubectl apply -f -
