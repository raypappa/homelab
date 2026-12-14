# Infrastructure monitoring rollout

This directory contains the monitoring stack and opt-in exporters. Argo CD manages individual apps through Kustomize, with Helm charts for components that do not have a suitable operator and Kubernetes operators for Prometheus, Grafana, Loki, and Tempo.

## Core stack

- The `monitoring` namespace is labeled `pod-security.kubernetes.io/enforce: privileged` (plus matching `audit`/`warn`), like `rook-ceph`, so node-exporter can keep its `hostPID` and `hostPath` requirements. The namespace manifest ships with the `prometheus-operator` app, the first in the monitoring group.
- `prometheus-operator` installs the Prometheus Operator CRDs and controller in one Argo CD app. The controller is ordered after the CRDs; the separate `prometheus` app depends on it and defines the `Prometheus` custom resource.
- Prometheus is managed by Prometheus Operator. Grafana is managed by Grafana Operator, which reconciles the instance and its Prometheus, Loki, and Tempo data sources. Loki and Tempo are managed by the Grafana Community Loki Operator and Tempo Operator respectively. Both `LokiStack` and `TempoStack` require S3-compatible object storage. The previous filesystem-backed Loki and Tempo data are not migrated automatically.
- Separate private Backblaze B2 buckets exist: `faerun-loki` and `faerun-tempo` in region `us-west-002`, with SSE-B2/AES256 enabled and no lifecycle expiration. Their separate bucket-restricted application keys are stored in the Homelab 1Password vault as `B2 Loki Storage` and `B2 Tempo Storage`; ExternalSecrets create the `loki-storage` and `tempo-storage` Kubernetes Secrets. The S3 endpoint is `https://s3.us-west-002.backblazeb2.com`. Loki uses path-style requests; Tempo uses its documented S3 secret fields. Do not copy key values into Git.
- The Loki Operator repository currently has no tagged releases. Its installation is pinned to an immutable commit and should be upgraded only after reviewing upstream releases/versioning. Alloy runs as a DaemonSet and ships pod logs to the LokiStack gateway.
- During the operator migration, Argo CD may prune the previous Helm-owned Loki and Tempo resources because automatic pruning is disabled. Plan an explicit, reviewed cleanup after confirming the new stacks are healthy; do not assume removing the Helm render deletes the old workloads.
- Grafana's Gateway API route remains disabled until a hostname is confirmed. Its service is internal-only. Prometheus, Loki, and Tempo are also not exposed outside the cluster.
- Alertmanager is not enabled. Prometheus rules are restored, but alerts will not notify until an Alertmanager is deployed and configured.
- The Prometheus app currently excludes legacy static `ScrapeConfig` targets for `gladius.bjw-s.internal`; that hostname could not be resolved from this environment. Re-enable those only after the target is verified and Smartctl is deployed.

Exporters that need credentials or RouterOS preparation remain disabled until those prerequisites exist; no secret values or live changes belong in this repository.

## Exporters and target scope

- **MKTXP** (`akpw/mktxp`) covers the six MikroTik devices in `mikrotik/hosts.txt`. Its Argo app is disabled until API-SSL, a trusted RouterOS CA, and an out-of-band credential Secret are ready. The config disables user, DHCP-lease, connection, DNS, neighbor, public-IP, address-list, and update-check collectors to limit sensitive data and outbound calls.
- **Fishymetrics** (`Comcast/fishymetrics`) exposes its own `/metrics` endpoint now. The supplied iDRAC endpoint is `https://10.49.49.128`; the inactive `fishymetrics/service-monitor-idrac.disabled.yaml` stores the Redfish scrape definition but is deliberately not included by Kustomize. Enable it only after BMC credentials are supplied from a Secret and the target's TLS certificate behavior is validated; no skip-verify setting is configured. Fishymetrics accepts a bare IP in `target`; the deployment uses HTTPS. The supplied address is not yet confirmed as Puma's or storage-0001's iDRAC; the upstream documents `model` as optional, so it is omitted rather than guessed and the Prometheus instance label remains the IP. The target is in the existing `10.49.48.0/23` management subnet; no new router route is needed. Do not create a DHCP reservation unless the iDRAC MAC is known.
- **Cloudflare** uses `lablabs/cloudflare-exporter`: the user-provided `gitlab-org/cloudflare_exporter` repository is deprecated and explicitly directs users to this replacement. Pulumi can create the API token and store it with `CF_ZONES` in the 1Password item `cloudflare-exporter-credentials`; an ExternalSecret maps those fields to the Kubernetes Secret of the same name. The token is restricted to Zone Analytics Read for the confirmed `fieldsofbears.com` zone. Pinned exporter v0.2.3 also requests account-level Worker, Logpush, R2, load-balancer, and Zero Trust metrics; those are intentionally not authorized by the initial token and may report permission errors. Add account-level scopes only after reviewing which metrics are needed. Do not enable the Argo app until the token item exists, the zone ID is confirmed, and the ExternalSecret is ready; never use a global API key.

## Other supplied candidates

- **Ceph exporter:** deferred because the existing Rook/Ceph deployment already exposes Ceph metrics to Prometheus; another exporter would duplicate that path.
- **Disk-usage exporter:** deferred because node-exporter already supplies filesystem capacity/usage metrics. Revisit if directory-level accounting is specifically needed.
- **SNMP exporter:** deferred until there is an SNMP-only target. MKTXP is the direct RouterOS API exporter for the listed MikroTik devices.

## Sasha access

`monitoring-api-proxies` exposes only read/query endpoints for Prometheus and Grafana. `sasha-rbac` grants the `sasha` ServiceAccount read/list access to monitoring CRs and access to those two named Service proxy subresources; a namespaced Role permits reading only the `grafana-viewer-token` Secret in namespace `sasha`. The Grafana token itself is external to Git. Do not claim Grafana API access is ready until that Secret exists and contains a Viewer-scoped token.

The proxy paths are constrained in Nginx: Prometheus accepts read-only query/metadata/target endpoints; Grafana accepts read-only API endpoints plus `POST /api/ds/query` (a query operation under Viewer scope). All other paths/methods return 404/deny.

Call these through the Kubernetes API service-proxy path using the **bare Service name** (no `http:`/port suffix). Each Service has one port, and the bare name is what the namespaced RBAC rules authorize. For example, Prometheus uses `/api/v1/namespaces/monitoring/services/prometheus-query-proxy/proxy/api/v1/query`; Grafana uses `/api/v1/namespaces/monitoring/services/grafana-query-proxy/proxy/api/ds/query`. Grafana callers send `X-Grafana-Authorization: Bearer` with the token value read from the `grafana-viewer-token` Secret; never put the token in a URL. The Kubernetes ServiceAccount's API token authenticates the service-proxy request separately.

## Activation checklist

1. Provision each required credential via the existing external secret manager; never place values in Git or chat.
1. For MKTXP, apply the guarded RouterOS API-SSL template only after confirming the pod's actual source IP and installing a trusted certificate.
1. For Fishymetrics, add `BMC_USERNAME`/`BMC_PASSWORD` as Secret references to the Deployment, then include `service-monitor-idrac.disabled.yaml` in the app Kustomization.
1. For Cloudflare, create the scoped token Secret before enabling its Argo app.
1. Create the Grafana Viewer token Secret before using the Grafana API proxy.
1. Verify Argo reconciliation and Prometheus target health after deployment; rendered YAML alone does not prove live scrape success.
