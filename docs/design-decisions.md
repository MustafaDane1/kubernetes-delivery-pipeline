# Design decisions

## Application

- **Liveness ≠ readiness.** Readiness (`/health`) checks the database, so a pod without it
  gets no traffic. Liveness (`/health/live`) does not: restarting pods would not fix a
  database outage.
- **One gunicorn worker per container, with threads.** Scale by adding pods; Prometheus
  metrics stay simple (no multiprocess mode).
- **Metrics by route, not path**, so each short code doesn't become a new time series.
- **Schema created at startup under a PostgreSQL advisory lock**, because several pods start
  at once. One table, so no migration tool.
- **Atomic click counting** with `UPDATE ... RETURNING`; **302 instead of 301** so browsers
  don't cache redirects and skip the count.
- **Fail fast.** Missing config or an unreachable database stops the container; the
  orchestrator restarts it.

## Delivery and Kubernetes

- **Immutable image tags:** every image is tagged with its commit SHA.
- **No secrets in the repo.** Compose uses a git-ignored `.env`; the chart generates the
  database password, keeps it on upgrades (`lookup`) and on uninstall (the volume outlives
  the release).
- **Hardened pods:** non-root, read-only root filesystem, no capabilities, seccomp, no API
  token, requests and limits.
- **PostgreSQL as a single-replica StatefulSet** with its own PVC; can be swapped for a
  managed database (`postgresql.enabled=false`).
- **HPA owns the replica count**, so `helm upgrade` never resets it; a PodDisruptionBudget
  and topology spread keep the app up during drains.
- **One values file per environment:** shared defaults in `values.yaml`, kind overrides in
  `values-local.yaml`; another environment only needs its own values file.

## Networking

- **Gateway API instead of Ingress** (Ingress-NGINX is retired): the platform owns the
  Gateway, the app chart owns its HTTPRoute.
- **Envoy Gateway on kind:** proxy on NodePort 30080 mapped to host port 80;
  `externalTrafficPolicy: Cluster` because traffic enters via the control-plane node.
- **`/metrics` is private:** the gateway answers 404 itself; Prometheus scrapes in-cluster.

## Known limitations

- PostgreSQL uses node-local storage on kind: if its node fails, the database is down.
- Moving an existing Deployment to an HPA drops it to 1 replica once, until the HPA scales it
  back up.
- Locally the chart deploys `latest`; real deployments should pin `image.tag` to a SHA.
- Loki uses a local volume; production would use object storage.
- The `/metrics` block relies on an Envoy Gateway extension.
