# SpendWise

A small expense tracker built to demonstrate application delivery and DevOps fundamentals.

## Features
- Add and delete expense records
- All-time spending total and category totals
- FastAPI backend with server-rendered Bootstrap UI
- SQLite for local development; PostgreSQL supported through `DATABASE_URL`
- Docker image runs as a non-root user with a container health check
- GitHub Actions runs tests, smoke-tests the image, publishes it to GHCR, and deploys to Render
- Terraform provisions Render Postgres + the Render web service
- Kubernetes manifests (Kustomize) for kind or any managed cluster
- `/health` endpoint for deployment health checks

## Stack

| Layer | Technology |
| --- | --- |
| App | FastAPI, SQLAlchemy, Jinja2 |
| Local DB | SQLite |
| Production DB | Render Postgres |
| Image | Docker (multi-stage, non-root, health check) |
| CI/CD | GitHub Actions + GHCR + Render deploy hook |
| Infrastructure | Terraform (`render-oss/render`) |
| Portable orchestration | Kubernetes manifests + Kustomize |

> **Render is a PaaS, not a Kubernetes cluster.** The Render deployment uses the
> Docker image and Terraform. The `k8s/` manifests are the portable alternative
> for kind, k3s, EKS, AKS, or GKE. See [k8s/README.md](k8s/README.md).

## Project layout

```
app/                     FastAPI application
tests/                   pytest tests
Dockerfile               Multi-stage production image
docker-compose.yml       Local container run (SQLite volume)
render.yaml              Optional Render Blueprint (alternative to Terraform)
terraform/               Render Postgres + web service as code
k8s/                     Namespace, app, Postgres, Service, Ingress (Kustomize)
scripts/render_deploy.py Deploy hook trigger + optional Render API polling
.github/workflows/       CI, Terraform validation, optional Kubernetes deploy
challenges.txt           Problems hit while building this deployment
next.txt                 Deployment runbook and command reference
```

## Run locally

```bash
python -m venv .venv
# Windows PowerShell:
.venv\Scripts\Activate.ps1
# macOS/Linux:
# source .venv/bin/activate

pip install -r requirements-dev.txt
uvicorn app.main:app --reload
```

Open http://127.0.0.1:8000.

## Test

```bash
pip install -r requirements-dev.txt
pytest -q
```

## Run with Docker

```bash
docker compose up --build
```

Open http://localhost:8000. Data is stored in a named Docker volume. The image
also runs standalone:

```bash
docker build -t spendwise:local .
docker run --rm -p 8000:8000 -e PORT=8000 spendwise:local
```

## Deploy to Render

### 1. Push the repository to GitHub

Render builds the Dockerfile from a Git repository. Terraform also needs the
repository URL.

### 2. Provision Render with Terraform

```bash
cd terraform
cp terraform.tfvars.example terraform.tfvars   # Windows: Copy-Item
# edit repo_url in terraform.tfvars

export RENDER_API_KEY="rnd_..."                # PowerShell: $env:RENDER_API_KEY="rnd_..."
export RENDER_OWNER_ID="usr-..."               # or tea-... for a team

terraform init
terraform fmt
terraform validate
terraform plan -out tfplan
terraform apply tfplan
terraform output service_url
```

Terraform creates:
- `spendwise-db` — Render Postgres (free plan by default)
- `spendwise` — Render web service built from `./Dockerfile`
- a `DATABASE_URL` environment variable using Render's private connection string

Deploys are disabled at the service level (`auto_deploy_trigger = "off"`) so only
the CI pipeline can promote a commit.

### 3. Add the GitHub secrets

| Secret | Purpose |
| --- | --- |
| `RENDER_DEPLOY_HOOK_URL` | Required. Render dashboard → service → Settings → Deploy Hook |
| `RENDER_API_KEY` | Optional. Lets CI poll deploy status |
| `RENDER_SERVICE_ID` | Optional. `terraform output -raw service_id` |
| `RENDER_OWNER_ID` | Optional. Used by the manual Terraform plan workflow |
| `KUBE_CONFIG` | Optional. Base64 kubeconfig for the Kubernetes workflow |

```bash
gh secret set RENDER_DEPLOY_HOOK_URL
gh secret set RENDER_API_KEY
terraform output -raw service_id | gh secret set RENDER_SERVICE_ID
```

### 4. Push to `main`

The pipeline runs:

1. `pytest`
2. Docker build + `/health` smoke test
3. Push `ghcr.io/<owner>/spendwise:<sha>` and `:latest`
4. Validate Kustomize manifests with kubeconform
5. Trigger the Render deploy hook for that exact commit
6. Poll the Render API until the deploy is `live` (when API secrets are present)

You can also deploy manually:

```bash
curl -X POST "$RENDER_DEPLOY_HOOK_URL"
```

### Blueprint alternative

`render.yaml` creates the same service and database from the Render dashboard
without Terraform. Use **either** Terraform **or** the Blueprint, not both. See
[next.txt](next.txt) for the one-click path.

## Kubernetes

See [k8s/README.md](k8s/README.md). Quick local run:

```bash
docker build -t spendwise:local .
kind load docker-image spendwise:local --name spendwise
kubectl apply -k k8s/overlays/kind
kubectl -n spendwise rollout status deployment/spendwise
```

## Free-tier notes
- A free Render Postgres database expires **30 days** after creation.
- Only one free Render Postgres database is allowed per workspace.
- Free web services spin down after inactivity; the first request is slow.
- Free web services do not support persistent disks, so production uses Postgres.

## Security scope and limitations
This is a portfolio demo, not a banking application. It currently has no user
authentication, authorization, CSRF protection, encryption-at-rest configuration,
or multi-tenant isolation. Do not enter real personal financial data. The
scanner/security claims should be limited to controls actually implemented and
tested.
