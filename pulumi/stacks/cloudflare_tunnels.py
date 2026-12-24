"""Pulumi configuration for remotely managed Cloudflare Tunnels.

Only tunnels with ``config_src="cloudflare"`` belong here. Tunnels using
local ``cloudflared`` configuration remain managed by their Kubernetes app.
"""

import base64
import binascii
import json

import pulumi_cloudflare as cloudflare
import pulumi_onepassword as onepassword

import pulumi

FORGEJO_TUNNEL_CONFIG = {
    "ingresses": [
        {
            "hostname": "forgejo.fieldsofbears.com",
            "service": "https://forgejo-https.forgejo.svc.cluster.local:443",
            "origin_request": {
                "origin_server_name": "forgejo.internal.stoneydavis.com",
                "no_tls_verify": False,
            },
        },
        {"service": "http_status:404"},
    ],
}

# Add tunnels incrementally after reviewing their complete live API config.
# The provider config below can also include top-level ``origin_request``.
# Cloudflare v6.24.0 does not model the API's ``warp-routing`` field. The
# current Argo tunnel has it disabled; do not add tunnels that enable it until
# the provider can represent that setting.
REMOTE_TUNNELS = {
    "argocd": {
        "mode": "import",
        "tunnel_name": "faerun-argocd",
        "config_resource_name": "argocd-cloudflare-tunnel-config",
        "config_key": "argocd",
        "config": {
            "ingresses": [
                {
                    "hostname": "argocd.fieldsofbears.com",
                    "service": "https://argocd-server.argocd.svc.cluster.local:443",
                    "origin_request": {
                        "origin_server_name": "argocd.internal.stoneydavis.com",
                        "no_tls_verify": False,
                    },
                },
                {"service": "http_status:404"},
            ],
        },
        "observed_unsupported_config": {"warp-routing": {"enabled": False}},
        "export_credentials": False,
    },
    "forgejo": {
        "mode": "create",
        "tunnel_name": "faerun-forgejo",
        "config_resource_name": "faerun-forgejo-tunnel-config",
        "config": FORGEJO_TUNNEL_CONFIG,
        "export_credentials": True,
        "dns_record": {"name": "forgejo.fieldsofbears.com"},
    },
}

REMOTE_ACCESS_APPLICATIONS = {
    "argocd": {
        "name": "argocd",
        "domain": "argocd.fieldsofbears.com",
        "policy_name": "AWS",
        "mode": "import",
        "config_key": "argocd",
        "settings": {
            "app_launcher_visible": True,
            "auto_redirect_to_identity": False,
            "enable_binding_cookie": False,
            "http_only_cookie_attribute": False,
            "options_preflight_bypass": False,
            "session_duration": "24h",
        },
    },
    "forgejo": {
        "name": "Forgejo",
        "domain": "forgejo.fieldsofbears.com",
        "policy_name": "AWS",
    },
    "game": {
        "name": "game",
        "domain": "game.fieldsofbears.com",
        "policy_name": "AWS",
        "settings": {
            "app_launcher_visible": True,
            "auto_redirect_to_identity": False,
            "enable_binding_cookie": False,
            "http_only_cookie_attribute": False,
            "options_preflight_bypass": False,
            "session_duration": "24h",
        },
    },
}


def validate_tunnel_config(tunnel_name: str, config: dict) -> None:
    """Reject incomplete tunnel configs before registering them with Pulumi."""
    ingresses = config.get("ingresses")
    if not isinstance(ingresses, list) or not ingresses:
        raise ValueError(f"Tunnel {tunnel_name!r} must have ingress rules")

    for ingress in ingresses[:-1]:
        if (
            not isinstance(ingress, dict)
            or not ingress.get("service")
            or not (ingress.get("hostname") or ingress.get("path"))
        ):
            raise ValueError(
                f"Tunnel {tunnel_name!r} has a non-catch-all rule without "
                "a hostname or path and service"
            )

    if ingresses[-1] != {"service": "http_status:404"}:
        raise ValueError(
            f"Tunnel {tunnel_name!r} must end with an http_status:404 catch-all"
        )


def tunnel_identifiers(tunnel_name: str, config: dict) -> tuple[str, str | None]:
    """Read account and optional import tunnel IDs from stack config."""
    account_id = config["accountId"]
    tunnel_id = config.get(tunnel_name, {}).get("tunnelId")
    return account_id, tunnel_id


def tunnel_credentials_json_from_token(token: str) -> str:
    """Convert a Cloudflare tunnel token into cloudflared credentials JSON."""
    padded_token = token + "=" * (-len(token) % 4)
    try:
        token_data = json.loads(
            base64.b64decode(padded_token, altchars=b"-_", validate=True)
        )
    except (binascii.Error, json.JSONDecodeError, UnicodeDecodeError) as error:
        raise ValueError("Cloudflare returned an invalid tunnel token") from error

    if not isinstance(token_data, dict) or not all(
        isinstance(token_data.get(key), str) and token_data[key]
        for key in ("a", "t", "s")
    ):
        raise ValueError("Cloudflare tunnel token is missing credential fields")

    return json.dumps(
        {
            "AccountTag": token_data["a"],
            "TunnelID": token_data["t"],
            "TunnelSecret": token_data["s"],
        },
        separators=(",", ":"),
    )


def access_policy_id_by_name(policies: list, policy_name: str) -> str:
    """Resolve one existing reusable Access policy by its exact name."""
    matches = [policy for policy in policies if policy.name == policy_name]
    if len(matches) != 1:
        raise ValueError(
            f"Expected exactly one reusable Cloudflare Access policy "
            f"named {policy_name!r}; found {len(matches)}"
        )
    if not matches[0].reusable:
        raise ValueError(f"Cloudflare Access policy {policy_name!r} is not reusable")
    return matches[0].id


def access_application_import_id(
    account_id: str,
    application_name: str,
    application_spec: dict,
    stack_config: dict,
) -> str | None:
    """Return the provider import ID for an existing Access application."""
    if application_spec.get("mode") != "import":
        return None
    config_key = application_spec.get("config_key", application_name)
    app_id = stack_config.get(config_key, {}).get("accessApplicationId")
    if not app_id:
        raise ValueError(
            f"Access application {application_name!r} requires an ID in "
            f"cloudflare_tunnels.{config_key}.accessApplicationId"
        )
    return f"accounts/{account_id}/{app_id}"


def tunnel_dns_record_args(
    tunnel_name: str,
    zone_id: str,
    tunnel_target: pulumi.Input[str],
) -> dict:
    """Build a proxied CNAME record for a declared tunnel DNS route."""
    dns_record = REMOTE_TUNNELS[tunnel_name].get("dns_record")
    if not dns_record:
        raise ValueError(f"Tunnel {tunnel_name!r} has no managed DNS record")
    return {
        "zone_id": zone_id,
        "name": dns_record["name"],
        "type": "CNAME",
        "content": tunnel_target,
        "ttl": 1,
        "proxied": True,
    }


def tunnel_dns_target(tunnel_id: str) -> str:
    """Return the Cloudflare Tunnel hostname used as a proxied CNAME target."""
    return f"{tunnel_id}.cfargotunnel.com"


def tunnel_credentials_item_args(
    title: str,
    vault: pulumi.Input[str],
    credentials: pulumi.Input[str],
) -> dict:
    """Build Secure Note fields; callers must pass the credentials as a secret."""
    return {
        "category": "secure_note",
        "title": title,
        "vault": vault,
        "sections": [
            {
                "label": "credentials",
                "fields": [
                    {
                        "label": "json",
                        "type": "CONCEALED",
                        "value": credentials,
                    }
                ],
            }
        ],
    }


class CloudFlareTunnel(pulumi.ComponentResource):
    """Import or create a remote tunnel, its config, and optional credentials note."""

    tunnel_id: pulumi.Output
    credentials_item_uuid: pulumi.Output | None

    def __init__(
        self,
        name: str,
        account_id: pulumi.Input[str],
        tunnel_spec: dict,
        imported_tunnel_id: pulumi.Input[str] | None = None,
        credentials_vault: str = "Homelab",
        opts: pulumi.ResourceOptions = None,
    ) -> None:
        opts = pulumi.ResourceOptions.merge(
            opts,
            pulumi.ResourceOptions(
                aliases=[pulumi.Alias(parent=pulumi.ROOT_STACK_RESOURCE)]
            ),
        )
        super().__init__("faerun:cloudflare:CloudflareTunnel", name, {}, opts)
        tunnel_name = tunnel_spec["tunnel_name"]
        tunnel_config = tunnel_spec["config"]
        mode = tunnel_spec["mode"]
        if mode not in {"create", "import"}:
            raise ValueError(f"Tunnel {name!r} has unsupported mode {mode!r}")
        if mode == "import" and not imported_tunnel_id:
            raise ValueError(f"Tunnel {name!r} requires an imported tunnel ID")
        validate_tunnel_config(name, tunnel_config)

        # These resources were originally registered at the stack root. Keep
        # their old URNs so this component refactor adopts existing state.
        previous_component_urn = pulumi.create_urn(
            name,
            "faerun:cloudflare:CloudflareTunnel",
            parent=pulumi.ROOT_STACK_RESOURCE,
        )
        child_aliases = [
            pulumi.Alias(parent=previous_component_urn),
            pulumi.Alias(parent=pulumi.ROOT_STACK_RESOURCE),
        ]
        tunnel_opts = pulumi.ResourceOptions(parent=self, aliases=child_aliases)
        config_opts = pulumi.ResourceOptions(parent=self, aliases=child_aliases)
        if mode == "import":
            import_id = f"{account_id}/{imported_tunnel_id}"
            tunnel_opts = pulumi.ResourceOptions(
                parent=self,
                aliases=child_aliases,
                import_=import_id,
            )
            config_opts = pulumi.ResourceOptions(
                parent=self,
                aliases=child_aliases,
                import_=import_id,
            )

        tunnel_resource = cloudflare.ZeroTrustTunnelCloudflared(
            f"{tunnel_name}-tunnel",
            account_id=account_id,
            name=tunnel_name,
            config_src="cloudflare",
            opts=tunnel_opts,
        )
        cloudflare.ZeroTrustTunnelCloudflaredConfig(
            tunnel_spec["config_resource_name"],
            account_id=account_id,
            tunnel_id=tunnel_resource.id,
            source="cloudflare",
            config=tunnel_config,
            opts=config_opts,
        )

        self.tunnel_id = tunnel_resource.id
        self.credentials_item_uuid = None
        if tunnel_spec.get("export_credentials", False):
            tunnel_token = cloudflare.get_zero_trust_tunnel_cloudflared_token_output(
                account_id=account_id,
                tunnel_id=tunnel_resource.id,
            )
            credentials = tunnel_token.apply(
                lambda value: tunnel_credentials_json_from_token(value.token)
            )
            previous_component_urn = pulumi.create_urn(
                name,
                "faerun:cloudflare:CloudflareTunnel",
                parent=pulumi.ROOT_STACK_RESOURCE,
            )
            credentials_item = onepassword.Item(
                f"{name}-tunnel-credentials",
                **tunnel_credentials_item_args(
                    title=f"{name}-tunnel",
                    vault=onepassword.get_vault_output(name=credentials_vault).uuid,
                    credentials=pulumi.Output.secret(credentials),
                ),
                opts=pulumi.ResourceOptions(
                    parent=self,
                    aliases=[
                        pulumi.Alias(parent=previous_component_urn),
                        pulumi.Alias(parent=pulumi.ROOT_STACK_RESOURCE),
                    ],
                ),
            )
            self.credentials_item_uuid = credentials_item.uuid

        self.register_outputs(
            {
                "tunnel_id": self.tunnel_id,
                "credentials_item_uuid": self.credentials_item_uuid,
            }
        )


class CloudflareTunnels(pulumi.ComponentResource):
    """Create or import every declared remote tunnel and configure Access apps."""

    def __init__(
        self,
        name: str,
        credentials_vault: str = "Homelab",
        opts: pulumi.ResourceOptions = None,
    ) -> None:
        super().__init__("faerun:cloudflare:CloudflareTunnels", name, {}, opts)
        stack_config = pulumi.Config().require_object("cloudflare_tunnels")
        account_id = stack_config["accountId"]
        zone_id = stack_config.get("zoneId")
        self.tunnels: dict[str, CloudFlareTunnel] = {}
        self.access_applications: dict[str, cloudflare.ZeroTrustAccessApplication] = {}
        self.dns_records: dict[str, cloudflare.DnsRecord] = {}

        for tunnel_name, tunnel_config in REMOTE_TUNNELS.items():
            _, imported_tunnel_id = tunnel_identifiers(
                tunnel_config.get("config_key", tunnel_name),
                stack_config,
            )
            tunnel = CloudFlareTunnel(
                tunnel_name,
                account_id=account_id,
                tunnel_spec=tunnel_config,
                imported_tunnel_id=imported_tunnel_id,
                credentials_vault=credentials_vault,
                opts=pulumi.ResourceOptions(parent=self),
            )
            self.tunnels[tunnel_name] = tunnel

            if tunnel_config.get("dns_record"):
                if not zone_id:
                    raise ValueError(
                        "cloudflare_tunnels.zoneId is required for managed DNS records"
                    )
                self.dns_records[tunnel_name] = cloudflare.DnsRecord(
                    f"{tunnel_name}-tunnel-dns",
                    **tunnel_dns_record_args(
                        tunnel_name,
                        zone_id,
                        tunnel.tunnel_id.apply(tunnel_dns_target),
                    ),
                    opts=pulumi.ResourceOptions(parent=self),
                )

        for application_name, access_config in REMOTE_ACCESS_APPLICATIONS.items():
            policies = cloudflare.get_zero_trust_access_policies_output(
                account_id=account_id,
            )
            policy_name = access_config["policy_name"]
            policy_id = policies.apply(
                lambda result, policy_name=policy_name: access_policy_id_by_name(
                    result.results, policy_name
                )
            )
            access_opts = pulumi.ResourceOptions(
                parent=self,
                aliases=[
                    pulumi.Alias(parent=pulumi.ROOT_STACK_RESOURCE),
                ],
            )
            import_id = access_application_import_id(
                account_id,
                application_name,
                access_config,
                stack_config,
            )
            if import_id:
                access_opts = pulumi.ResourceOptions(
                    parent=self,
                    aliases=[
                        pulumi.Alias(parent=pulumi.ROOT_STACK_RESOURCE),
                    ],
                    import_=import_id,
                )
            application = cloudflare.ZeroTrustAccessApplication(
                f"{application_name}-access-application",
                account_id=account_id,
                name=access_config["name"],
                type="self_hosted",
                domain=access_config["domain"],
                destinations=[
                    {
                        "type": "public",
                        "uri": access_config["domain"],
                    }
                ],
                policies=[
                    {
                        "id": policy_id,
                        "precedence": 1,
                    }
                ],
                **access_config.get("settings", {}),
                opts=access_opts,
            )
            self.access_applications[application_name] = application

        self.register_outputs(
            {
                "tunnels": {
                    tunnel_name: {
                        "tunnel_id": tunnel.tunnel_id,
                        "credentials_item_uuid": tunnel.credentials_item_uuid,
                    }
                    for tunnel_name, tunnel in self.tunnels.items()
                },
                "access_applications": {
                    tunnel_name: application.id
                    for tunnel_name, application in self.access_applications.items()
                },
                "dns_records": {
                    tunnel_name: record.id
                    for tunnel_name, record in self.dns_records.items()
                },
            }
        )

        for tunnel_name, tunnel in self.tunnels.items():
            pulumi.export(f"{tunnel_name}_tunnel_id", tunnel.tunnel_id)
            if tunnel.credentials_item_uuid is not None:
                pulumi.export(
                    f"{tunnel_name}_tunnel_credentials_item_uuid",
                    tunnel.credentials_item_uuid,
                )
        for tunnel_name, application in self.access_applications.items():
            pulumi.export(f"{tunnel_name}_access_application_id", application.id)
        for tunnel_name, record in self.dns_records.items():
            pulumi.export(f"{tunnel_name}_dns_record_id", record.id)
