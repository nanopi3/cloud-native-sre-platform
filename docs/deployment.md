# Deployment

## Base Kubernetes profile

Use a disposable Kubernetes cluster with a default dynamic StorageClass (K3s local-path is suitable). Set Linux host `vm.max_map_count=262144`. For Kind, load a local application image before deploying:

```sh
docker build -t sre-lab:dev .
kind load docker-image sre-lab:dev --name <lab-cluster>
kubectl apply -k kubernetes/base
kubectl -n telemetry get pods,pvc
```

For K3s on a separate node, import the image into containerd (`docker save sre-lab:dev | ssh <lab-node> 'sudo k3s ctr images import -'`) or use a published registry image through Argo CD. Check node capacity and PVC binding if Pods remain Pending. Access dashboards with `kubectl -n telemetry port-forward svc/grafana 3000:3000` and Elasticsearch with `kubectl -n telemetry port-forward svc/elasticsearch 9200:9200`. Do not create public ingress.

## Optional cloud node

Hetzner Cloud is the example provider. Review available server types, region capacity and costs before applying. Use a dedicated project/token and a specific admin CIDR. Terraform creates billable resources; state must stay private. The bootstrap pins the K3s version; check its compatibility with the chosen Rook release before continuing. Set `enable_ceph_volume = true` only for a dedicated disposable storage experiment.

```sh
cd infrastructure/terraform
cp terraform.tfvars.example terraform.tfvars
# Edit admin_cidr and the SSH key path; choose a server type with >=16 GB RAM.
read -rs -p 'Cloud token: ' HCLOUD_TOKEN; export HCLOUD_TOKEN; echo
terraform init
terraform plan -out=lab.tfplan
terraform apply lab.tfplan
terraform output
```

SSH to the output IP, wait for `cloud-init status --wait`, then use `sudo k3s kubectl get nodes`. Clone your own repository on that node. For convenience on a dedicated lab node use a shell with access to `/etc/rancher/k3s/k3s.yaml` and set `KUBECONFIG` to that path. Do not copy admin credentials into Git. Use SSH tunnels for forwarded ports.

## Rook-Ceph object storage

Follow the [Rook v1.18 prerequisites](https://rook.io/docs/rook/v1.18/Getting-Started/Prerequisites/prerequisites/) and confirm kernel, Kubernetes and disk compatibility. This profile requires a dedicated blank disk and deliberately uses one OSD, monitor and RGW. It is not redundant. Use a fresh cluster or migrate existing archive data first; switching the overlay removes the filesystem archive claim from desired state.

On the node, inspect `lsblk -f` and `sudo wipefs -n <device>`; use the actual disk returned by Terraform or an explicitly assigned blank device. Never point Ceph at the boot disk or a mounted filesystem. Install Rook only after inspection:

```sh
export LAB_CONTEXT='<disposable-context>'
export CONFIRM_DISPOSABLE_CLUSTER="$LAB_CONTEXT"
export CEPH_NODE='<node-name>'
export CEPH_DEVICE='/dev/disk/by-id/<dedicated-blank-volume>'
export CONFIRM_RAW_DEVICE="$CEPH_DEVICE"
bash scripts/install-rook.sh
kubectl -n rook-ceph get cephcluster,pods
# Wait for the cluster to report Ready and an OSD to be Running.
kubectl apply -f storage/rook/object-store.yaml
kubectl -n rook-ceph get cephobjectstore,pods
```

Once RGW is ready, deploy `kubernetes/overlays/ceph` instead of the base. Check `kubectl -n telemetry get objectbucketclaim` and confirm it is Bound. Rook supplies bucket host, port, bucket name and AWS credentials through a ConfigMap and Secret. Do not print the Secret values. The consumer uses S3 path-style addressing against RGW. Inspect logs for successful indexing and check the bucket from a trusted client. Ceph operation and compatibility have to be verified on the actual node.

## Argo CD

Push the repository to your own Git host. Run the **Publish image** workflow manually, make the GHCR package public (or configure a pull secret), and copy the image tag from the workflow. Use a tag corresponding to the commit or a digest rather than `latest`.

```sh
bash scripts/install-argocd.sh
export GIT_REPO='https://github.com/<owner>/<repository>.git'
export APP_IMAGE='ghcr.io/<owner>/<repository>:<commit-sha>'
export GIT_REVISION=main
export LAB_PATH=kubernetes/base  # or kubernetes/overlays/ceph after Rook setup
bash scripts/deploy-gitops.sh
kubectl -n argocd get application telemetry
```

Replace all angle-bracket placeholders. Use `kubectl -n argocd port-forward svc/argocd-server 8443:443` to access the UI locally. The Application enables pruning and self-healing. Be careful when changing paths or removing PVCs. A new app image is deployed by updating the image override in the Application (rerun the deployment script); manifest changes are reconciled directly from Git. For strict GitOps, commit the concrete image tag to your fork's Kustomize `images` field and remove the Application override.

## Teardown

Export any data you need. Delete the disposable lab resources before destroying the cloud node. `terraform destroy` removes the node and attached disk; review the plan before approving. Cloud resources continue to incur charges until deleted. Never use these commands against an existing operational cluster.
