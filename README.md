# kubernetes-delivery-pipeline

End-to-end delivery of a small URL shortener API: code → container → CI → Kubernetes → observability.

> The full README (architecture, setup for Docker Compose and Kubernetes) is coming in the next stage.

## Scaling and resilience tests

These tests assume the kind cluster, the app chart, the Gateway, the observability stack and
metrics-server are installed. Open the **URL Shortener** dashboard at
http://grafana.localhost to watch them.

### 1. Horizontal Pod Autoscaler (load test)

The app has a CPU-based HPA: it targets 60% of the pods' CPU request and scales between
2 and 6 pods locally (`k8s/charts/url-shortener/values-local.yaml`).

```bash
# Terminal 1: watch the autoscaler
kubectl get hpa -n url-shortener -w

# Terminal 2: ~4.5 minute k6 load test (runs k6 in Docker, nothing to install)
scripts/load-test.sh
```

What to expect:

- CPU climbs above the 60% target within the first minute and the HPA adds pods (up to 6).
- Grafana: *CPU usage per pod* rises, *Pods: desired vs available* steps up, request rate
  spreads across more pods while latency stays low.
- k6 ends with its thresholds passed (`http_req_failed < 1%`, `p95 < 500ms`).
- About a minute after the test the HPA scales back to 2 pods.

Reference run on a laptop: 40 virtual users, ~315 req/s, p95 latency 8.6 ms, scaled 2 → 6 pods.

### 2. Self-healing (pod deletion)

```bash
# Terminal 1: watch the pods
kubectl get pods -n url-shortener -w

# Terminal 2: keep calling the API while a pod is deleted
while true; do curl -s -o /dev/null -w "%{http_code}\n" http://shortener.localhost/health; sleep 0.25; done

# Terminal 3: delete one API pod
kubectl delete pod -n url-shortener \
  $(kubectl get pods -n url-shortener -l app.kubernetes.io/name=url-shortener -o jsonpath='{.items[0].metadata.name}')
```

What to expect: the ReplicaSet immediately creates a replacement pod, which receives traffic
once its readiness probe passes (a few seconds). Terminal 2 keeps printing `200`: the other
replica serves all requests in the meantime.

### 3. Database restart (data persistence)

```bash
CODE=$(curl -s -X POST http://shortener.localhost/links -H "Content-Type: application/json" \
  -d '{"url":"https://kubernetes.io"}' | sed -E 's/.*"code":"([^"]+)".*/\1/')
kubectl delete pod -n url-shortener url-shortener-postgresql-0
kubectl wait -n url-shortener --for=condition=Ready pod/url-shortener-postgresql-0 --timeout=120s
curl http://shortener.localhost/links/$CODE/stats   # the link is still there
```

What to expect: the StatefulSet recreates `url-shortener-postgresql-0` with the same
PersistentVolumeClaim, so no data is lost. The API pods are *not* restarted (liveness does not
depend on the database); they are briefly marked not ready and reconnect on their own.

### 4. Error-rate alert

```bash
for i in $(seq 600); do curl -s -o /dev/null http://shortener.localhost/error; curl -s -o /dev/null http://shortener.localhost/links/x/stats; sleep 0.3; done
```

What to expect: after about 2–3 minutes `UrlShortenerHighErrorRate` fires
(Grafana → Alerting → Alert rules, or Prometheus → Alerts via
`kubectl port-forward -n monitoring svc/kube-prometheus-stack-prometheus 9090:9090`).
The *Warning and error logs* panel shows the matching log lines from Loki.

### Notes

- Switching an existing Deployment to an HPA: removing `replicas` from the manifest makes
  Kubernetes fall back to 1 replica once, until the HPA raises it to `minReplicas` again.
  Plan that transition (or set `replicas` to the current count first) on a live system.
- The PostgreSQL volume uses kind's node-local storage, so the database pod cannot move to
  another node if its node fails. Cloud clusters use network-attached disks instead.
