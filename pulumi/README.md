# Pulumi

The Python Pulumi project manages the homelab's AWS resources, remotely managed Cloudflare Tunnel configurations, and PagerDuty services. The checked-in Cloudflare registry currently adopts the Argo CD tunnel; other Cloudflare UI-managed tunnels can be added incrementally.

## Preview and apply

```bash
task pulumi:preview
task pulumi:up
```

Always review the complete preview before applying it. The next approved Pulumi update imports the existing `stoneydavis.com` Route 53 hosted zone and Argo CD tunnel and configuration into Pulumi. The hosted zone import preserves its existing Terraform comment and tags, and does not change DNS records. This PR does not run `pulumi up` or change live AWS, Cloudflare, or cluster state.

## Cloudflare Tunnel configuration

`stacks/cloudflare_tunnels.py` manages only tunnels whose configuration source is Cloudflare (`config_src: cloudflare`). Local-config tunnels stay managed by their Kubernetes `cloudflared` deployment. Each registry entry carries the complete configuration object supported by the pinned Pulumi Cloudflare provider, including `ingresses` and any top-level `origin_request`. Cloudflare replaces the entire configuration when it updates a tunnel, so inspect and preserve route order, per-ingress origin settings, top-level origin settings, and the final catch-all before adding a tunnel.

Cloudflare provider v6.24.0 does not model the API's top-level `warp-routing` field. The live Argo CD tunnel has `warp-routing.enabled: false`; this observed but unmanaged value is recorded in the registry. Do not add a tunnel with WARP routing enabled until the provider supports it, and do not apply if preview shows an unexpected WARP-routing change.

The current Argo CD route preserves `argocd.fieldsofbears.com` and points to `https://argocd-server.argocd.svc.cluster.local:443`, with `argocd.internal.stoneydavis.com` as the expected origin certificate name and TLS verification enabled. The registry includes the required `http_status:404` catch-all. The obsolete `faerun-game-server` tunnel has been deleted; local-config tunnels remain managed by their Kubernetes workloads.

The existing `argocd.fieldsofbears.com` Zero Trust application uses the reusable `AWS` policy at precedence 1 and is imported into Pulumi by its existing Access application ID.

### Forgejo tunnel bootstrap

Pulumi creates the new `faerun-forgejo` Cloudflare-managed tunnel, its HTTPS ingress configuration, a `forgejo-tunnel` Secure Note in the `Homelab` 1Password vault, and a Cloudflare Access application for `forgejo.fieldsofbears.com`. The note stores the cloudflared `credentials.json` content in a concealed `json` field, marked secret in Pulumi state. The `pulumi_onepassword` provider uses the service account token from the existing `faerun/1password` ESC environment. The Access application attaches the existing reusable `AWS` policy by ID; Pulumi stops if there is not exactly one such policy. The provider does not support uploading a Document, so credentials remain in a Secure Note for now. Review `task pulumi:preview` before applying.

`CloudflareTunnels` iterates through `REMOTE_TUNNELS` and creates or imports each entry. Each `CloudFlareTunnel` component owns its tunnel, configuration, and optional credential Secure Note. Child resource aliases preserve the existing Cloudflare and 1Password resource URNs during this refactor.

The Forgejo Kubernetes `ExternalSecret` reads the concealed `json` field from the `forgejo-tunnel` Secure Note and publishes it as `credentials.json` for the cloudflared workload.

Pulumi creates a proxied CNAME for `forgejo.fieldsofbears.com` targeting the Forgejo tunnel. Its zone ID is non-secret stack config. The existing Cloudflare Access application for Forgejo is already Pulumi-managed. The Cloudflare API token must include DNS Write scoped to `fieldsofbears.com`, in addition to Tunnel and Access permissions. The provider also warns that the tunnel-config resource cannot be destroyed through its API; treat the configuration as persistent and review manual cleanup before retiring it.

The `faerun-game-server` tunnel and its `game` Access application have been removed. The `game.fieldsofbears.com` DNS record is unchanged and still points to the `faerun-home-assistant` local-config tunnel; the Access application will be restored and managed by Pulumi in a follow-up.

### Required stack configuration

`Pulumi.prod.yaml` contains the production configuration as an inline Pulumi ESC environment. It imports `faerun/1password`, which must expose `1passwordToken` as a secret; ESC uses that token to read the Cloudflare account ID and API token from the listed 1Password item and configure the `pulumi_onepassword` provider. The nonsecret Argo CD tunnel ID, AWS region, and existing `faerun:weasel` values are also declared in the file.

The values under `environment.values.pulumiConfig` become Pulumi stack configuration. The Cloudflare API token is passed as the provider's secret `cloudflare:apiToken`; it is resolved from 1Password at environment-open time and is not stored in the repository. The `onepassword:serviceAccountToken` secret configures the 1Password provider. The 1Password item paths are references, not secret values. The `1password-secrets` ESC provider is currently in preview.

ESC integration requires the Pulumi Cloud backend. From `pulumi/`, select the production stack and preview:

```bash
pulumi stack select <ORG>/faerun/prod
pulumi preview
```

The Cloudflare API token should be scoped to the account that owns the tunnels and have **Cloudflare Tunnel Read/Write**, **Access Apps and Policies Read/Write**, and **DNS Write** scoped to the `fieldsofbears.com` zone. The 1Password service account also needs permission to create and update items in the `Homelab` vault. Never paste a token into chat or commit its value to this repository.

The Cloudflare provider imports the existing tunnel config using `<account_id>/<tunnel_id>`. Review the preview's import and route diff before the first apply. To add another remotely managed tunnel, add it to `REMOTE_TUNNELS`, give it a stack-config key for its tunnel ID in `Pulumi.prod.yaml`, and add tests for its complete ingress configuration.

## Cloudflare exporter credentials

`stacks/cloudflare_exporter.py` can create the exporter API token and a
1Password Secure Note named `cloudflare-exporter-credentials`. It stores the
token in a concealed `CF_API_TOKEN` field and the zone ID in a `CF_ZONES` field.
The Kubernetes ExternalSecret reads both fields into a Secret of the same name
in the `monitoring` namespace. The token is passed to 1Password as a Pulumi
secret and is not exported as a stack output.

This feature is opt-in. `manage_cloudflare_exporter_token` is false in the
production stack until the prerequisites below are ready:

1. Create a separate bootstrap Cloudflare API token and expose it as the Pulumi
   secret config `cloudflare:exporterTokenManagerApiToken`. It needs **API
   Tokens Read** and **API Tokens Write** to discover permission-group IDs and
   manage the exporter token. Do not reuse the tunnel-only API token for token
   administration. The production ESC environment can read it from a 1Password
   item through a non-secret `op://<vault>/<item>/credential` reference.
1. Ensure the 1Password service account used by Pulumi has write access to the
   Homelab vault. `onepassword:serviceAccountToken` is already sourced from the
   existing `faerun/1password` ESC environment.
1. Configure `cloudflare_exporter.zone_id` with the confirmed 32-character zone
   ID and `cloudflare_exporter.expires_on` with a future RFC 3339 timestamp.
   The generated token gets only the selectable zone-scoped Analytics Read
   permission. The exporter may report authorization errors for account-level
   collectors; add scopes only after reviewing the metrics actually required.
1. Enable `manage_cloudflare_exporter_token` and review the Pulumi preview. Keep
   the exporter Argo app disabled until the 1Password item exists and the
   ExternalSecret is ready.

For example, after the bootstrap credential and zone ID are configured, the
production stack config has this shape:

```yaml
manage_cloudflare_exporter_token: true
cloudflare_exporter:
  zone_id: <confirmed 32-character zone ID>
  expires_on: '2027-12-14T00:00:00Z'
```

Pulumi encrypts the token output in stack state, but anyone with state access
should be treated as having credential access. Do not log, export, or copy the
token value elsewhere. Do not apply a preview that creates, rotates, or revokes
the token without explicit approval.

## Existing AWS resources

The Pulumi project also manages AWS resources for Home Assistant, Route 53, and cert-manager credentials. Cloudflare and AWS resources share the existing Pulumi project and stack; previews therefore require both providers' credentials.

## PagerDuty

`stacks/pagerduty.py` imports the existing `Server Ops` service (`PE8OXUM`) and protects it from accidental deletion. It creates a new `Grafana Events API` v2 integration and a protected 1Password Login item whose URL is `https://events.pagerduty.com/v2/enqueue` and whose concealed `password` field contains that integration's generated key. The key is passed as a Pulumi secret and is not exported. The prior API Credential item and integration are not changed or deleted.

The Grafana contact point is not updated automatically. After the new integration and Login item are applied, update the contact point to use the Login item's `password` field.

The PagerDuty provider uses the existing App OAuth client: `app_id` supplies the client ID, `credential` the client secret, and `domain` the account subdomain. These values are loaded from the `Homelab` 1Password vault through the production ESC environment under `pagerduty:useAppOauthScopedToken`; the client secret is passed as a Pulumi secret. The provider uses the default US API endpoint, not the account's UI URL as an API URL override.

Review the preview carefully: it should import the existing service and create only the new Events API integration and Login item. Do not apply until Grafana's contact point can be switched to the new Login item's `password` field.

## Tear down

```bash
task pulumi:destroy
```

Destroy removes every resource managed by the selected stack. Do not use it as a cleanup or troubleshooting command.
