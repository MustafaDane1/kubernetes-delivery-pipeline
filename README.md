# kubernetes-delivery-pipeline

End-to-end delivery of a small URL shortener API: **code → container → CI → Kubernetes →
observability**. The app is deliberately simple; the infrastructure around it is the point.

```mermaid
flowchart LR
    dev([git push]) --> ci[GitHub Actions<br/>test · build] -- SHA + latest --> ghcr[(GHCR)]
    user([Browser / curl]) --> gw

    subgraph kind["Kubernetes (kind: 1 control plane + 2 workers)"]
        gw[Envoy Gateway<br/>Gateway API] -- shortener.localhost --> api[API pods<br/>Deployment + HPA]
        gw -- grafana.localhost --> graf[Grafana]
        api --> pg[(PostgreSQL<br/>StatefulSet + PVC)]
        prom[Prometheus] -- ServiceMonitor --> api
        alloy[Alloy DaemonSet] -- pod logs --> loki[(Loki)]
        graf --> prom & loki
    end

    ghcr -- image pull --> api
```

## Highlights

- **CI to registry:** every app change is linted, tested and pushed to GHCR, tagged with the
  commit SHA; manifest changes are validated separately without rebuilding the image.
- **Own Helm chart:** probes, resource limits, hardened non-root pods, generated secrets
  (nothing in the repo), HPA, PodDisruptionBudget and a PostgreSQL StatefulSet.
- **Gateway API** (Envoy Gateway) as the single entry point; everything else is ClusterIP.
- **Observability as code:** ServiceMonitor, Loki + Alloy log pipeline, provisioned Grafana
  dashboard and Prometheus alert rules.
- **Liveness ≠ readiness:** a database outage removes pods from traffic but never restarts them.
- **`/metrics` stays private:** the gateway returns 404; Prometheus scrapes pods in-cluster.

## Tech stack

| Area | Tools |
|---|---|
| App | Python 3.13, Flask, gunicorn, PostgreSQL 17 |
| Build & CI | Docker, GitHub Actions, GHCR |
| Local development | Docker Compose |
| Deployment | kind, Kubernetes 1.37, Helm, Gateway API (Envoy Gateway) |
| Observability | Prometheus, Alertmanager, Grafana, Loki, Alloy, metrics-server |
| Testing | pytest, ruff, k6 |

## Quick start

**Local development** (app + PostgreSQL only):

```bash
cp .env.example .env              # set DB_PASSWORD
docker compose up -d --build --wait
curl localhost:8000/health
```

**Kubernetes** (needs Docker, kind, kubectl, Helm; free port 80; ~5 GB RAM for Docker):

```bash
scripts/setup.sh                  # cluster + gateway + observability + app, ~10 min
curl http://shortener.localhost/health
# Grafana: http://grafana.localhost (setup.sh prints the admin password)
scripts/load-test.sh              # watch the HPA scale out on the dashboard
scripts/teardown.sh               # delete everything
```

## Documentation

| Doc | Contents |
|---|---|
| [Setup and reference](docs/setup.md) | Repository layout, API, Compose, step-by-step Kubernetes install, CI |
| [Testing](docs/testing.md) | Unit tests, HPA load test, self-healing, database restart, alert test |
| [Observability](docs/observability.md) | Metrics, logs, dashboard, alerts |
| [Design decisions](docs/design-decisions.md) | Why things are built this way, and known limitations |
