# Scalable Document Processing and Analysis Pipeline on Kubernetes

## Project Overview

This project is a scalable document processing and analysis pipeline deployed on Kubernetes.

Users submit text documents through an application programming interface (API). Documents move through separate services for preprocessing, analysis, and storage. The analysis service extracts characteristics such as word count, sentence count, frequently occurring words, and basic sentiment.

The project demonstrates cloud-native concepts including:

- Multi-pod application architecture
- Multi-container pods using a sidecar container
- Kubernetes service discovery
- Horizontal scaling
- Self-healing
- Persistent storage
- Health monitoring
- Container resource management

## Architecture

```
browser -> frontend (nginx) -> gateway -> preprocessing
                  -> analysis (3 replicas, each with a log sidecar)
                  -> storage -> PostgreSQL (PersistentVolumeClaim)
```

| Component | Kubernetes resources | Purpose |
|---|---|---|
| `frontend` | Deployment, NodePort Service | nginx serves the web page and forwards `/api/` to the gateway. |
| `gateway` | Deployment, ClusterIP Service | Entry point. `POST /analyze` calls the other services in order; `GET /results` and `GET /results/{id}` read saved results. |
| `preprocessing` | Deployment, ClusterIP Service | Normalizes whitespace in submitted text. |
| `analysis` | Deployment (3 replicas), ClusterIP Service | Word, character, sentence and unique-word counts, top words, and sentiment. Each pod has a `log-sidecar` (busybox) container that streams the shared log file. |
| `storage` | Deployment, ClusterIP Service | Saves each result in PostgreSQL and reads results back by id or as a recent list. |
| `postgres` | Deployment, ClusterIP Service, PVC | Separate database pod. Credentials come from the `postgres-secret` Secret. |
| `pipeline-config` | ConfigMap | Service URLs used by the gateway. |

All application services use the same image (`tbellegue/document-pipeline`) with a different start command. Each application service has readiness and liveness probes on `/health`. PostgreSQL has a readiness probe. Every container has CPU/memory limits.

Design change from Deliverable 1: results are stored in a separate PostgreSQL pod instead of JSON files, based on instructor feedback.

### Repository layout

- `app/processing.py`: text analysis functions
- `app/storage.py`: PostgreSQL access
- `app/services/`: gateway, preprocessing, analysis and storage services
- `app/main.py`: original single-app version, kept for local development
- `frontend/`: web page, nginx config and Dockerfile
- `k8s/`: Kubernetes manifests
- `tests/`: pytest tests
- `Dockerfile`: container image

## Documentation

The technical reports are included in this repository: the Project Deliverable 1 PDF and the final technical report (`CSC581 Final Technical Report - Bellegue.pdf`).

## Run locally

Requires Python 3.11+. On macOS:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
pytest -q
```

The single-app version needs a PostgreSQL instance and the `POSTGRES_USER`, `POSTGRES_PASSWORD` and `POSTGRES_DB` environment variables:

```bash
uvicorn app.main:app --reload
```

Swagger docs are at http://127.0.0.1:8000/docs. A `TestClient` deprecation warning during tests is harmless.

## Build the image

The cluster nodes are x86, so build for `linux/amd64` (required when building on an Apple Silicon Mac):

```bash
docker buildx build --platform linux/amd64 -t tbellegue/document-pipeline:retrieval --push .
```

The web front end has its own image:

```bash
docker buildx build --platform linux/amd64 -t tbellegue/document-pipeline-frontend:v2 --push frontend
```

## Deploy to Kubernetes (RKE2 on FABRIC)

Run on the control-plane node.

1. Install a default StorageClass (new clusters have none):

```bash
kubectl apply -f https://raw.githubusercontent.com/rancher/local-path-provisioner/v0.0.30/deploy/local-path-storage.yaml
kubectl patch storageclass local-path -p '{"metadata": {"annotations":{"storageclass.kubernetes.io/is-default-class":"true"}}}'
```

2. Create the database secret. Choose your own values; nothing is stored in the repo.

```bash
read -p "Database user: " PGUSER
read -s -p "Database password: " PGPASS; echo
read -p "Database name: " PGDB
kubectl create secret generic postgres-secret \
  --from-literal=POSTGRES_USER="$PGUSER" \
  --from-literal=POSTGRES_PASSWORD="$PGPASS" \
  --from-literal=POSTGRES_DB="$PGDB"
```

3. Deploy and check:

```bash
kubectl apply -f k8s/
kubectl get pods
```

Expected: `postgres`, `gateway`, `preprocessing` and `storage` at `1/1`, and three `analysis` pods at `2/2`. The services may restart once or twice while PostgreSQL starts.

## Demonstrations

### Viewing the web page

The frontend is a NodePort (30080) on the cluster, which is only reachable through FABRIC's bastion host, so I use an SSH tunnel from my Mac:

1. In FABRIC JupyterLab, download `~/work/fabric_config/fabric_ssh_tunnel_tools.tgz` to the Mac. It contains private keys, so it is never committed to this repo.
2. On the Mac, unpack it and restrict key permissions:

   ```bash
   cd ~/Downloads && tar -xzf fabric_ssh_tunnel_tools.tgz
   cd fabric_ssh_tunnel_tools
   chmod 600 fabric-bastion-key slice_key
   ```

3. Get node1's management IP in the slice notebook with `slice.get_node("node1").get_management_ip()`.
4. Open the tunnel (run from inside that folder, because `ssh_config` uses relative key paths) and leave it running:

   ```bash
   ssh -F ssh_config -i slice_key -L 8080:localhost:30080 ubuntu@<node1-management-ip>
   ```

5. Visit http://localhost:8080 in the Mac browser.

Send a request through the gateway:

```bash
kubectl exec deploy/gateway -- python -c "import urllib.request,json; r=urllib.request.Request('http://127.0.0.1:8000/analyze', data=json.dumps({'text':'I love this great project.'}).encode(), headers={'Content-Type':'application/json'}); print(urllib.request.urlopen(r).read().decode())"
```

- **Sidecar logging:** `kubectl logs -l app=analysis -c log-sidecar --tail=5 --prefix`
- **Load balancing:** send several requests, then run the log command above. Lines come from different analysis pods.
- **Self-healing:** `kubectl delete pod <analysis-pod-name>`, then `kubectl get pods -l app=analysis`. A replacement appears.
- **Scaling:** `kubectl scale deployment/analysis --replicas=5`, then back to `3`.
- **Retrieval:** `curl localhost:30080/api/results/1` returns one saved result (404 if missing); `curl localhost:30080/api/results?limit=5` lists the newest. The web page shows the same list under "Recent results".
- **Persistence:** analyze text, run `kubectl rollout restart deployment/postgres`, then query `analysis_results`. The rows remain.

```bash
kubectl exec deploy/postgres -- sh -c 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -c "SELECT id, word_count, sentiment FROM analysis_results;"'
```

## Backup and restore

The database lives on a node-local volume, so it survives pod restarts but not the loss of a FABRIC slice (slices expire). Before a slice expires, on node1:

```bash
./scripts/backup.sh > backup.sql
```

Copy `backup.sql` off the slice (for example `scp` through the bastion). On a new slice, after deploying with `kubectl apply -f k8s/` and the storage pod is running:

```bash
./scripts/restore.sh < backup.sql
```

Dumps are git-ignored because they contain stored results.

## Troubleshooting notes

- Kubernetes injects `POSTGRES_PORT=tcp://...` for the `postgres` Service, which broke the app's port setting. The manifests set `enableServiceLinks: false`.
- A new slice had no StorageClass, so the database PVC stayed `Pending` until local-path was installed.
- One slice had broken cross-node pod networking (pings between pods failed). Recreating the slice fixed it.

## AI Use Disclosure

I used AI tools during this project, as the course allows: GitHub Copilot Chat in VS Code and a GitHub Copilot coding agent.

**What AI helped with**
- Drafting the FastAPI services, text-analysis functions and pytest tests
- Drafting the Kubernetes manifests and the Dockerfile
- Writing the code comments and docstrings
- Explaining errors while I debugged

**What I did myself**
- Designed the project and wrote the Deliverable 1 report
- Created the Dockerfile in my repo, and built and pushed the `linux/amd64` images from my Apple Silicon Mac with `docker buildx`
- Reserved the FABRIC slices and ran the RKE2 cluster. This took a fair amount of troubleshooting in the RKE2 Jupyter notebook, including repeatedly excluding hosts (such as TACC) from the slice request
- Deployed every component, ran each command, and verified the results on the cluster
- Debugged the problems listed above
- Decided on the PostgreSQL database (instructor feedback) and the four-service split
- Reviewed, tested and committed the code

AI-generated output was run and checked by me before I committed it.
