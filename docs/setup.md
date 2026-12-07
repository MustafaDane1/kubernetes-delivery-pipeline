# Setup and reference

## Repository structure

```
app/                       Flask app, Dockerfile, gunicorn config, pytest suite
docker-compose.yml         local development: app + PostgreSQL (.env.example for settings)
.github/workflows/         ci.yml (app: test, build, push) · chart.yml (k8s: lint, render)
k8s/
  kind-config.yaml         1 control plane + 2 workers, host port 80 → gateway
  charts/url-shortener/    Helm chart (values.yaml + values-local.yaml)
  gateway/                 GatewayClass, Gateway, Envoy proxy settings
  observability/           Helm values, alert rules, Grafana route and dashboard
  metrics-server-values.yaml
scripts/                   setup.sh, teardown.sh, load-test.sh
```

## API

| Method | Path | Description |
|---|---|---|
| `POST` | `/links` | `{"url": "https://..."}` → `201` with `code` and `short_url` |
| `GET` | `/<code>` | `302` to the original URL, counts the click |
| `GET` | `/links/<code>/stats` | URL, click count, creation time |
| `GET` | `/health` · `/health/live` | Readiness (checks the database) · liveness |
| `GET` | `/slow` · `/error` | Random 0.1–2 s delay · always `500` (demos) |
| `GET` | `/metrics` | Prometheus metrics (404 through the gateway) |

Configuration comes only from environment variables: `DB_HOST`, `DB_PORT`, `DB_NAME`,
`DB_USER`, `DB_PASSWORD`, `LOG_LEVEL`, `GUNICORN_THREADS`.

## Local development (Docker Compose)

```bash
cp .env.example .env                    # set DB_PASSWORD
docker compose up -d --build --wait
CODE=$(curl -s -X POST localhost:8000/links -H "Content-Type: application/json" \
  -d '{"url":"https://kubernetes.io"}' | sed -E 's/.*"code":"([^"]+)".*/\1/')
curl -i localhost:8000/$CODE            # 302
docker compose logs -f app              # JSON logs
docker compose down -v                  # stop and delete the data
```

PostgreSQL only reads the password when it creates its volume: after changing it, run
`docker compose down -v` once.

## Kubernetes (kind)

Requirements: Docker (~5 GB RAM), kind, kubectl, Helm 3.8+, free port 80. Commands are for
Git Bash / Linux / macOS.

```bash
scripts/setup.sh       # ~10 min on the first run; safe to re-run (helm upgrade --install)
scripts/teardown.sh    # delete the cluster and everything in it
```

[`setup.sh`](../scripts/setup.sh) is short and meant to be read. It runs, in order:

1. `kind create cluster` with `k8s/kind-config.yaml`
2. metrics-server (CPU metrics for the HPA)
3. Envoy Gateway (with the Gateway API CRDs), then `k8s/gateway/gateway.yaml`
4. kube-prometheus-stack, Loki and Alloy, then `kubectl apply -k k8s/observability`;
   before the app, because the app chart uses the ServiceMonitor CRD
5. The app chart with `values-local.yaml`, then a smoke test

On the first install the app pods may restart once while the PostgreSQL image downloads.

**Access**

- App: http://shortener.localhost · Grafana: http://grafana.localhost (user `admin`)
- Grafana password:
  `kubectl get secret -n monitoring kube-prometheus-stack-grafana -o jsonpath='{.data.admin-password}' | base64 -d`
- Prometheus: `kubectl port-forward -n monitoring svc/kube-prometheus-stack-prometheus 9090:9090`

`*.localhost` resolves to 127.0.0.1 in browsers and curl; no hosts-file changes needed.

**Deploy a new image or chart change:** re-run `scripts/setup.sh`, or just
`helm upgrade url-shortener k8s/charts/url-shortener -f k8s/charts/url-shortener/values-local.yaml -n url-shortener`.

## CI

| Workflow | Runs on changes to | Does |
|---|---|---|
| `ci.yml` | `app/**` | ruff + pytest, then build and push `ghcr.io/mustafadane1/url-shortener:<commit SHA>` (and `:latest` on `main`); PRs build without pushing |
| `chart.yml` | `k8s/**` | `helm lint` and `helm template` with every values file, `kubectl kustomize`, dashboard JSON check |

Each workflow also runs when its own file changes.
