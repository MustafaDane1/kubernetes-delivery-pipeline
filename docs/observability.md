# Observability

Installed with Helm into the `monitoring` namespace; values, alert rules and the dashboard are
in [`k8s/observability/`](../k8s/observability/). Only Grafana is exposed (through the Gateway).

| Component | Role |
|---|---|
| kube-prometheus-stack | Prometheus Operator, Prometheus, Alertmanager, Grafana, kube-state-metrics, node-exporter |
| Loki | Log storage (single pod, local volume, 3-day retention) |
| Alloy | DaemonSet: tails `/var/log/pods` on every node and pushes to Loki |

## Metrics

- HTTP: `flask_http_request_total` (method, status) and `flask_http_request_duration_seconds`,
  grouped by route so short codes don't create new time series.
- Business: `url_shortener_redirects_total`, `url_shortener_links_created_total`.
- The app chart's **ServiceMonitor** makes Prometheus scrape the pods automatically.

## Logs

The app logs one JSON object per line. Loki labels stay low-cardinality (`namespace`, `pod`,
`container`, `app`); fields are parsed at query time:

```logql
{namespace="url-shortener"} | json | level="error"
{namespace="url-shortener"} | json | status >= 400
{namespace="url-shortener"} | json | duration_ms > 1000
```

## Dashboard

*URL Shortener* is loaded automatically from
[`dashboards/url-shortener.json`](../k8s/observability/dashboards/url-shortener.json): request
rate, 5xx error rate, latency p50/p95/p99, redirects and links created, desired vs available
pods, CPU per pod, and warning/error logs.

## Alerts

| Alert | Fires when | Severity |
|---|---|---|
| `UrlShortenerHighErrorRate` | >5% of requests return 5xx for 2 minutes | warning |
| `UrlShortenerDown` | No app pod scraped for 1 minute | critical |

The always-firing `Watchdog` alert is normal: it shows the alerting pipeline works.
