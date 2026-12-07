# Testing

## Unit tests and lint

No database needed (in-memory store). CI runs the same on every app change.

```bash
cd app
python -m venv ../.venv && ../.venv/Scripts/pip install -r requirements-dev.txt   # bin/ on Linux/macOS
../.venv/Scripts/python -m pytest -v && ../.venv/Scripts/ruff check .
```

## Cluster tests

Need the Kubernetes environment (`scripts/setup.sh`). Watch them on the *URL Shortener*
dashboard at http://grafana.localhost.

### 1. Autoscaling (HPA)

```bash
kubectl get hpa -n url-shortener -w     # terminal 1
scripts/load-test.sh                    # terminal 2: ~4.5 min k6 test, runs in Docker
```

CPU passes the 60% target and the HPA scales from 2 up to 6 pods; about a minute after the
test it scales back to 2. k6 should pass its thresholds (`<1%` errors, `p95 < 500ms`).
Reference run: ~315 req/s, p95 8.6 ms, 2 → 6 pods.

### 2. Self-healing

```bash
kubectl get pods -n url-shortener -w    # terminal 1
while true; do curl -s -o /dev/null -w "%{http_code}\n" http://shortener.localhost/health; sleep 0.25; done   # terminal 2
kubectl delete pod -n url-shortener \
  $(kubectl get pods -n url-shortener -l app.kubernetes.io/name=url-shortener -o jsonpath='{.items[0].metadata.name}')   # terminal 3
```

A replacement pod is ready within seconds, and terminal 2 keeps printing `200` throughout.

### 3. Database restart

```bash
CODE=$(curl -s -X POST http://shortener.localhost/links -H "Content-Type: application/json" \
  -d '{"url":"https://kubernetes.io"}' | sed -E 's/.*"code":"([^"]+)".*/\1/')
kubectl delete pod -n url-shortener url-shortener-postgresql-0
kubectl wait -n url-shortener --for=condition=Ready pod/url-shortener-postgresql-0 --timeout=120s
curl http://shortener.localhost/links/$CODE/stats
```

The link is still there (same PersistentVolumeClaim). App pods are not restarted; they are
briefly not ready and reconnect on their own.

### 4. Error-rate alert

```bash
for i in $(seq 600); do curl -s -o /dev/null http://shortener.localhost/error; curl -s -o /dev/null http://shortener.localhost/links/x/stats; sleep 0.3; done
```

After 2–3 minutes `UrlShortenerHighErrorRate` fires (Grafana → Alerting → Alert rules), and
the dashboard's log panel shows the error lines from Loki.
