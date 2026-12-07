#!/usr/bin/env bash
# Creates the local kind cluster and installs everything: metrics-server, Envoy Gateway,
# the observability stack and the app. Safe to re-run: existing parts are upgraded in place.
# Usage: scripts/setup.sh        (from anywhere; takes ~10 minutes on the first run)
set -euo pipefail

cd "$(dirname "$0")/.."

CLUSTER=delivery
CHART=k8s/charts/url-shortener

step() { printf '\n\033[1m==> %s\033[0m\n' "$*"; }

for tool in docker kind kubectl helm; do
  command -v "$tool" >/dev/null || { echo "Missing required tool: $tool" >&2; exit 1; }
done
docker info >/dev/null 2>&1 || { echo "Docker is not running" >&2; exit 1; }

step "Cluster"
if kind get clusters | grep -qx "$CLUSTER"; then
  echo "kind cluster '$CLUSTER' already exists"
else
  kind create cluster --config k8s/kind-config.yaml
fi
kubectl config use-context "kind-$CLUSTER" >/dev/null
kubectl wait --for=condition=Ready nodes --all --timeout=180s

step "Helm repositories"
helm repo add prometheus-community https://prometheus-community.github.io/helm-charts --force-update
helm repo add grafana https://grafana.github.io/helm-charts --force-update
helm repo add grafana-community https://grafana-community.github.io/helm-charts --force-update
helm repo add metrics-server https://kubernetes-sigs.github.io/metrics-server/ --force-update
helm repo update

step "metrics-server (CPU metrics for the HPA)"
helm upgrade --install metrics-server metrics-server/metrics-server --version 3.14.0 \
  -n kube-system -f k8s/metrics-server-values.yaml --wait

step "Envoy Gateway and the shared Gateway"
helm upgrade --install eg oci://docker.io/envoyproxy/gateway-helm --version 1.10.0 \
  -n envoy-gateway-system --create-namespace --wait
kubectl apply -f k8s/gateway/gateway.yaml
kubectl wait -n gateway --for=condition=Programmed gateway/public --timeout=180s

# Before the app: its chart uses the ServiceMonitor CRD that kube-prometheus-stack installs.
step "Observability: kube-prometheus-stack, Loki, Alloy"
helm upgrade --install kube-prometheus-stack prometheus-community/kube-prometheus-stack \
  --version 94.5.0 -n monitoring --create-namespace \
  -f k8s/observability/kube-prometheus-stack-values.yaml --wait --timeout 10m
helm upgrade --install loki grafana-community/loki --version 21.6.6 \
  -n monitoring -f k8s/observability/loki-values.yaml --wait --timeout 10m
helm upgrade --install alloy grafana/alloy --version 1.16.0 \
  -n monitoring -f k8s/observability/alloy-values.yaml --wait --timeout 10m
kubectl apply -k k8s/observability

step "URL shortener app"
helm upgrade --install url-shortener "$CHART" -f "$CHART/values-local.yaml" \
  -n url-shortener --create-namespace --wait --timeout 5m

step "Smoke test"
for _ in $(seq 30); do
  if curl -sf http://shortener.localhost/health >/dev/null; then break; fi
  sleep 2
done
curl -sf http://shortener.localhost/health && echo

GRAFANA_PASSWORD=$(kubectl get secret -n monitoring kube-prometheus-stack-grafana \
  -o jsonpath='{.data.admin-password}' | base64 -d)

cat <<EOF

Done.
  App:      http://shortener.localhost
  Grafana:  http://grafana.localhost   (user: admin, password: ${GRAFANA_PASSWORD})
  Tests:    docs/testing.md
  Remove:   scripts/teardown.sh
EOF
