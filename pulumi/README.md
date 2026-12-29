# Pulumi

The Python Pulumi project manages the homelab's AWS resources, Cloudflare tunnel bundles, and PagerDuty services. Tunnel bundles group tunnel metadata with associated DNS records and Access applications.

## Preview and apply

```bash
task pulumi:preview
task pulumi:up
```

Always review the complete preview before applying it. Tunnel and DNS records that already exist must be imported by their current IDs, not duplicated. This refactor preserves the existing Argo CD and Forgejo resource identities and does not run `pulumi up` or change live AWS, Cloudflare, or cluster state.

## ComponentResource conventions

Represent related resources with Python `pulumi.ComponentResource` classes in
`stacks/`. Parent each child with `pulumi.ResourceOptions(parent=self)`, call
`register_outputs()`, and expose only outputs consumers need. Keep generated
credential values secret and export non-secret identifiers instead. When moving
an existing stack-root resource into a component, preserve its logical name and
add an alias for `pulumi.ROOT_STACK_RESOURCE` so Pulumi adopts its existing URN;
review the preview to confirm the refactor does not replace the resource.

### Flux MCP auth token

`stacks/flux_mcp_auth.py` defines `FluxMcpAuth`, which owns the protected
`flux-mcp-auth` 1Password Login item. The generated password is marked secret in
Pulumi state; the component exports only the item's UUID. The item remains named
`flux-mcp-auth-token` and aliases its former stack-root parent to preserve its
identity. This component provisions the token source only; the external
`mcp.flux:3001` service still requires separate `FLUX_MCP_TOKEN` configuration
and end-to-end authentication verification. Flux MCP and Forgejo use the shared
`generated_login_item_args()` builder in `stacks/onepassword_items.py` for their
generated 1Password Login items.

## Cloudflare Tunnel configuration

`stacks/cloudflare_tunnels.py` declares bundles in `TUNNEL_BUNDLES`. Every tunnel records its exact `config_src`. For `local`, Pulumi imports only tunnel metadata and does not declare a `ZeroTrustTunnelCloudflaredConfig`; the local cloudflared workload remains the source of ingress configuration. For `cloudflare`, the bundle must carry the complete configuration supported by the pinned Pulumi provider, including ingress order, per-ingress and top-level origin settings, and the final catch-all. Cloudflare replaces the entire remote configuration on update, so review every route before changing it.

Cloudflare provider v6.24.0 does not model the API's top-level `warp-routing` field. The live Argo CD tunnel has `warp-routing.enabled: false`; this observed but unmanaged value is recorded in the registry. Do not add a tunnel with WARP routing enabled until the provider supports it, and do not apply if preview shows an unexpected WARP-routing change.

The current Argo CD route preserves `argocd.fieldsofbears.com` and points to `https://argocd-server.argocd.svc.cluster.local:443`, with `argocd.internal.stoneydavis.com` as the expected origin certificate name and TLS verification enabled. The registry includes the required `http_status:404` catch-all. The obsolete `faerun-game-server` tunnel has been deleted; local-config tunnels remain managed by their Kubernetes workloads.

The existing `argocd.fieldsofbears.com` Zero Trust application uses the reusable `AWS` policy at precedence 1 and is imported into Pulumi by its existing Access application ID.

### Forgejo tunnel bootstrap

Pulumi creates the new `faerun-forgejo` Cloudflare-managed tunnel, its HTTPS ingress configuration, a `forgejo-tunnel` Secure Note in the `Homelab` 1Password vault, and a Cloudflare Access application for `forgejo.fieldsofbears.com`. The note stores the cloudflared `credentials.json` content in a concealed `json` field, marked secret in Pulumi state. The `pulumi_onepassword` provider uses the service account token from the existing `faerun/1password` ESC environment. The Access application attaches the existing reusable `AWS` policy by ID; Pulumi stops if there is not exactly one such policy. The provider does not support uploading a Document, so credentials remain in a Secure Note for now. Review `task pulumi:preview` before applying.

`CloudflareTunnels` iterates through `TUNNEL_BUNDLES`. Each bundle owns one tunnel, zero or more DNS records, zero or more Access applications, and an optional credential Secure Note. Access-only resources that have not yet been grouped under a tunnel are listed separately in `ACCESS_ONLY_APPLICATIONS`. Existing child resource aliases preserve the Cloudflare and 1Password URNs during refactors. New tunnel credential notes export their item UUID; update the corresponding Kubernetes ExternalSecret in a separate PR after the note has been created and its UUID is available.

The Forgejo Kubernetes `ExternalSecret` reads the concealed `json` field from the `forgejo-tunnel` Secure Note and publishes it as `credentials.json` for the cloudflared workload.

Pulumi manages the `forgejo-admin` Login item in the `Homelab` 1Password vault. Its password is generated by the 1Password provider and marked secret in Pulumi state. Pulumi exports the non-secret item UUID as `forgejo_admin_item_uuid`; the Forgejo `ExternalSecret` references the item's `username` and `password` fields by UUID and syncs them into `forgejo-admin-credentials`. The Helm chart consumes that Secret with `gitea.admin.existingSecret` and `passwordMode: keepUpdated`. Never render or print the Secret value.

Pulumi creates a proxied CNAME for `forgejo.fieldsofbears.com` targeting the Forgejo tunnel. Its zone ID is non-secret stack config. The existing Cloudflare Access application for Forgejo is already Pulumi-managed. The Cloudflare API token must include DNS Write scoped to `fieldsofbears.com`, in addition to Tunnel and Access permissions. The provider also warns that the tunnel-config resource cannot be destroyed through its API; treat the configuration as persistent and review manual cleanup before retiring it.

The obsolete `faerun-game-server` tunnel was deleted. Its `game.fieldsofbears.com` Zero Trust application is restored and managed by Pulumi as an Access-only resource; the existing DNS record remains unchanged and still points to the `faerun-home-assistant` local-config tunnel.

### Required stack configuration

`Pulumi.prod.yaml` imports two Pulumi ESC environments: `faerun/1password`, which must expose `1passwordToken` as a secret for the `pulumi_onepassword` provider, and `faerun/prod`, which holds static secret copies used by the production stack. The nonsecret Argo CD tunnel ID, AWS region, and existing `faerun:weasel` values are also declared in the file.

The values under `environment.values.pulumiConfig` become Pulumi stack configuration. The `faerun/prod` environment contains encrypted values copied from the Cloudflare and PagerDuty items used by this stack. This avoids opening 1Password for every Pulumi environment resolution. The 1Password service-account token remains in `faerun/1password` and configures the `pulumi_onepassword` resource provider, which still calls 1Password when managing items.

The 1Password vault UUID is a nonsecret constant in `stacks/onepassword_vaults.py`. Pulumi uses it directly rather than making repeated `getVault` API lookups. Add any additional vaults to that map before using them in tunnel credentials.

#### Bootstrap or refresh the static ESC secrets

Create the named environment once, then run the synchronization script locally when bootstrapping it or after rotating a source item:

```shell
pulumi env init crdavis/faerun/prod
cd pulumi
uv run python scripts/cache_1password_secrets.py \
  --environment crdavis/faerun/prod --dry-run
uv run python scripts/cache_1password_secrets.py \
  --environment crdavis/faerun/prod
```

The script reads only the six fields referenced by the production stack. It passes each value from `op read --no-newline` to `pulumi env set --secret --string --file -` over stdin; values are not placed in command arguments, written to files, or printed. It requires an authenticated 1Password CLI and Pulumi CLI. Do not run it as part of CI or a Pulumi deployment: the static ESC copy is refreshed explicitly when the 1Password source changes.

If `op` is not on `PATH`, set `OP_CLI_PATH` or pass `--op-binary /path/to/op`. The command-line option takes precedence.

The legacy account-owned Cloudflare API token named `Pulumi` is intentionally
not managed by Pulumi. It remains active in Cloudflare and in its 1Password item;
the state-only removal does not call Cloudflare's delete API or change its
permissions. Retiring the legacy token is a separate, manually reviewed step.

The separate `Pulumi v2` token is created with an explicit
permission list for account-token read access, Access apps and policies, Access
service tokens, and Cloudflare tunnels. DNS Read/Write is limited to the
configured `fieldsofbears.com` zone. It excludes unrelated read permissions and
revoke permissions. It expires on `2027-12-29T23:59:59Z`; its credential is
stored only in the protected `Pulumi Cloudflare API token v2` 1Password Secure
Note. A `ProviderToken` component parents the token and item together and exposes
only the item's UUID, exported as `pulumi_v2_item_uuid`.

The `Pulumi v2` token is the default Cloudflare provider credential and does not
have Account API Tokens Write. A separate token-provisioner credential is used
only for the v2 and exporter AccountToken resources. Newly created account tokens
do not receive Account API Tokens Write.
The old `Pulumi` token remains active in Cloudflare and 1Password, but is no
longer tracked by Pulumi. This change does not revoke or modify the token.

ESC integration requires the Pulumi Cloud backend. From `pulumi/`, select the production stack and preview:

```bash
pulumi stack select <ORG>/faerun/prod
pulumi preview
```

The v2 account-level policy uses **Account API Tokens Read**, **Access Apps Read/Write**, **Access Apps and Policies Read/Write**, **Access Policies Read**, **Access: Service Tokens Read/Write**, **Cloudflare One Connector: cloudflared Read/Write**, and **Cloudflare Tunnel Read/Write**. The separate zone policy grants only **DNS Read/Write** on `fieldsofbears.com`. The provisioning credential is separate from this workload token and must only be used for AccountToken resources. The 1Password service account also needs permission to create and update items in the `Homelab` vault. Never paste a token into chat or commit its value to this repository.

Tunnel and remote configuration imports use `<account_id>/<tunnel_id>`. DNS record imports use `<zone_id>/<record_id>`; Access application imports use `accounts/<account_id>/<application_id>`. To add a tunnel, add one entry to `TUNNEL_BUNDLES` with its exact source, tunnel ID config key, associated DNS record IDs, and Access app IDs/policies. Only `config_src: cloudflare` entries carry a tunnel config. For local tunnels, leave route definitions in the existing cloudflared workload. Add tests for the bundle and review the complete preview before applying.

## Cloudflare exporter credentials

`stacks/cloudflare_exporter.py` can create the exporter API token and a
1Password Secure Note named `cloudflare-exporter-credentials`. It stores the
token in a concealed `CF_API_TOKEN` field and the zone ID in a `CF_ZONES` field.
The Kubernetes ExternalSecret reads both fields into a Secret of the same name
in the `monitoring` namespace. The token is passed to 1Password as a Pulumi
secret and is not exported as a stack output.

Production now opts in to managing this credential. Applying the production
stack creates the least-privilege exporter token and the Secure Note described
above; it also exports the non-secret item UUID as
`cloudflare_exporter_credentials_item_uuid` for the follow-up ExternalSecret
UUID update. The exporter Argo app remains disabled until that follow-up is
merged and the ExternalSecret is ready.

The production configuration uses the confirmed `fieldsofbears.com` zone ID
and expires the token on 2027-12-14. Pulumi requests the stable Cloudflare
permission group ID for zone-scoped Analytics Read; Cloudflare validates that
the caller is allowed to grant it during creation. The exporter may report
authorization errors for account-level collectors; add scopes only after
reviewing the metrics actually required.

```yaml
manage_cloudflare_exporter_token: true
cloudflare_exporter:
  zone_id: 9c2d58cf3133bf2ccf407649ddb68013
  expires_on: '2027-12-14T00:00:00Z'
```

The default `cloudflare:apiToken` (sourced from the production ESC environment)
configures Pulumi's primary Cloudflare provider for ordinary infrastructure
resources. The separate token-provisioner provider, sourced from 1Password, is
attached to the exporter `AccountToken` resource; it requires Account API Tokens
Write to create/manage account tokens. The generated exporter token does not
receive token-management permissions. The 1Password service account used by
Pulumi must have write access to the Homelab vault. Keep both API token values
secret and outside Git.

Pulumi encrypts the token output in stack state, but anyone with state access
should be treated as having credential access. Do not log, export, or copy the
token value elsewhere. Do not apply a preview that creates, rotates, or revokes
the token without explicit approval.

## Radarr endpoint-check credentials

Pulumi manages one account-level Cloudflare Access service token named
`homelab-endpoint-checker` for endpoint checks. It is set to expire after one
year and is protected from accidental deletion. Its client ID and secret are
stored once as concealed fields in the protected
`homelab-endpoint-checker` Secure Note in the `Homelab` vault. Only the
non-secret item UUID is exported as
`endpoint_checker_access_credentials_item_uuid`.

Cloudflare service tokens are account credentials; they are not independently
scoped to one Access application. App access is granted by each app's own
Service Auth policy. The Radarr Access app opts in with `endpoint_checker: true`
and retains its existing AWS identity policy. The Pulumi helper puts the shared
Service Auth policy first, then shifts the app's existing policy precedence while
preserving their order. To let the same checker token reach another Access app,
opt that app in with the same flag; this reuses the same token and Secure Note
while only authorizing it for explicitly opted-in apps. Do not create a token per
application or use an account API token for endpoint checks.

The Cloudflare API token used by Pulumi needs account-level **Access: Service
Tokens Write** (or **Zero Trust Write**) permission to create the shared token;
see Cloudflare's [Create a service token API](https://developers.cloudflare.com/api/zero-trust/access/service-tokens/methods/create/).

The generic checker in `scripts/check_endpoints.py` accepts named HTTPS endpoints
and a list of labels that require Cloudflare Access authentication. For Radarr,
the public endpoint is selected for Access headers while the internal endpoint is
checked without them. It verifies TLS, does not follow redirects (so credentials
cannot be forwarded to another origin), and prints no credential values. Example:

```sh
python scripts/check_endpoints.py \
  --endpoint public=https://radarr.fieldsofbears.com \
  --access-endpoint public \
  --endpoint internal=https://radarr.internal.stoneydavis.com
```

The script reads `CF_ACCESS_CLIENT_ID` and `CF_ACCESS_CLIENT_SECRET` from its
runtime environment by default. The live Hermes Manager configuration must
deliver those two values from 1Password to the Hermes container, for example:

```toml
[secret.radarr-access-client-id]
provider = "onepassword"
source = "op://Homelab/homelab-endpoint-checker/client_id"

[secret.radarr-access-client-secret]
provider = "onepassword"
source = "op://Homelab/homelab-endpoint-checker/client_secret"

[hermes]
secrets = ["radarr-access-client-id", "radarr-access-client-secret"]

[hermes.secret_delivery.radarr-access-client-id]
form = "environment-variable"
target = "CF_ACCESS_CLIENT_ID"

[hermes.secret_delivery.radarr-access-client-secret]
form = "environment-variable"
target = "CF_ACCESS_CLIENT_SECRET"
```

Keep the Hermes Manager configuration on its host; do not add resolved
credentials to this repository. After deployment and runtime injection, run the
checker from the Hermes environment and verify both endpoint results.

## Existing AWS resources

The Pulumi project also manages AWS resources for Home Assistant, Route 53, and cert-manager credentials. Cloudflare and AWS resources share the existing Pulumi project and stack; previews therefore require both providers' credentials.

### Route 53 record inventory

`stacks/route53_records.py` defines a `Route53ZoneRecords` component named
`stoneydavis.com`; its child resources are the static records observed in the
public hosted zone, grouped under that domain in Pulumi. Its methods group the
apex address, email, host address, and Sloth alias records by purpose. The
`weasel` A/AAAA records are declared in `stacks/weasel.py`; the A record was
already imported and the AAAA record now uses its existing Route 53 identity as
well. The puma A and wildcard CNAME are intentionally excluded because puma is
dynamically managed. Transient `_acme-challenge` TXT records are also excluded,
as are the apex NS/SOA records that Route 53 creates for the hosted zone. Review
a fresh inventory and the complete Pulumi preview before applying any future
DNS changes.

## PagerDuty

`stacks/pagerduty.py` groups the existing `Server Ops` service (`PE8OXUM`), its new `Grafana Events API` v2 integration, and the protected 1Password Login item containing that integration's generated key in a `ServerOps` component. The service remains protected against accidental deletion. The Login item's URL is `https://events.pagerduty.com/v2/enqueue`; its concealed `password` field receives the integration key as a Pulumi secret, which is not exported. These three resources share a lifecycle because the integration belongs to the service and the Login item stores that integration's key. The previous API Credential item and integration, and the separate PagerDuty provider OAuth credentials, remain outside this component and are not changed or deleted. Aliases retain the three existing stack-root resource identities when they move under the component.

The Grafana contact point is not updated automatically. After the new integration and Login item are applied, update the contact point to use the Login item's `password` field.

The PagerDuty provider uses the existing App OAuth client: `app_id` supplies the client ID, `credential` the client secret, and `domain` the account subdomain. These values are loaded from the `Homelab` 1Password vault through the production ESC environment under `pagerduty:useAppOauthScopedToken`; the client secret is passed as a Pulumi secret. The provider uses the default US API endpoint, not the account's UI URL as an API URL override.

Review the preview carefully: it should import the existing service and create only the new Events API integration and Login item. Do not apply until Grafana's contact point can be switched to the new Login item's `password` field.

## Tear down

```bash
task pulumi:destroy
```

Destroy removes every resource managed by the selected stack. Do not use it as a cleanup or troubleshooting command.
