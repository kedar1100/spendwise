# SpendWise on Kubernetes

> Render is a PaaS, not a Kubernetes cluster. Render deployments use the
> Dockerfile plus a Render deploy hook. These manifests are the portable
> deployment path for kind, k3s, EKS, AKS, GKE, or any other Kubernetes cluster.

## Layout

```
k8s/
  base/                 Namespace, app Deployment, Service, Ingress, Postgres StatefulSet
  overlays/kind/        Local demo: local image tag + generated dev-only Secret
  overlays/prod/        Registry image + production hostname patch
```

The app runs as UID 10001 with a read-only root filesystem. Postgres stores data
in a `volumeClaimTemplates` PVC.

## 1. Create the database secret (real cluster only)

The `kind` overlay generates its own throwaway Secret, so skip this section for
local kind. For any real cluster:

```bash
PASSWORD="$(openssl rand -hex 16)"

kubectl create namespace spendwise --dry-run=client -o yaml | kubectl apply -f -
kubectl -n spendwise create secret generic spendwise-secrets \
  --from-literal=POSTGRES_DB=spendwise \
  --from-literal=POSTGRES_USER=spendwise \
  --from-literal=POSTGRES_PASSWORD="$PASSWORD" \
  --from-literal=DATABASE_URL="postgresql+psycopg://spendwise:${PASSWORD}@spendwise-db:5432/spendwise" \
  --dry-run=client -o yaml | kubectl apply -f -
```

For production, use Sealed Secrets, External Secrets Operator, or a cloud secret
manager. Rotate the password if it was ever written to a file or shell history.

## 2. Local kind demo

Prerequisites: Docker, kind, kubectl.

```bash
kind create cluster --name spendwise

# ingress-nginx for kind
kubectl apply -f https://raw.githubusercontent.com/kubernetes/ingress-nginx/main/deploy/static/provider/kind/deploy.yaml
kubectl -n ingress-nginx wait --for=condition=ready pod \
  --selector=app.kubernetes.io/component=controller --timeout=180s

docker build -t spendwise:local .
kind load docker-image spendwise:local --name spendwise

kubectl apply -k k8s/overlays/kind
kubectl -n spendwise rollout status deployment/spendwise --timeout=180s
```

Add `127.0.0.1 spendwise.local` to your hosts file, then open
`http://spendwise.local/health`. On Windows the hosts file is
`C:\Windows\System32\drivers\etc\hosts` (edit as Administrator).

## 3. Production-like cluster

1. Build and push an image to a registry you control.
2. Edit `k8s/overlays/prod/kustomization.yaml` with that image.
3. Edit `k8s/overlays/prod/ingress-patch.yaml` with your hostname.
4. Create the secret as shown above.
5. Install an ingress controller and (optionally) cert-manager.
6. Apply:

```bash
kubectl apply -k k8s/overlays/prod
kubectl -n spendwise rollout status deployment/spendwise --timeout=300s
```

Private GHCR packages need an `imagePullSecret`. Public packages work without
one. The GitHub Actions "Kubernetes (optional)" workflow pins the Deployment to
the image tag built for the current commit.

## Notes and limits

- The cluster needs a default StorageClass for the Postgres PVC.
- The kubeconfig used by CI must authenticate non-interactively. Exec-based
  auth plugins (aws/gcloud/az) require those CLIs to be installed on the runner;
  a token or client-certificate kubeconfig is simpler.
- The in-cluster Postgres is single-replica and uses `ReadWriteOnce` storage.
  Use a managed database in real production.
- The app runs `Base.metadata.create_all()` on every pod start. With multiple
  replicas, use an Alembic migration Job before rollout instead of relying on
  concurrent startup schema creation.
- No HPA, PodDisruptionBudget, NetworkPolicy, or TLS certificates are included.
  Add them per cluster/provider.
- `/health` is intentionally DB-independent so liveness probes do not fail
  during a short database blip.
