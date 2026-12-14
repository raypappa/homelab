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

# Add tunnels incrementally after reviewing their complete live API config.
# The provider config below can also include top-level ``origin_request``.
# Cloudflare v6.24.0 does not model the API's ``warp-routing`` field. The
# current Argo tunnel has it disabled; do not add tunnels that enable it until
# the provider can represent that setting.
REMOTE_TUNNELS = {
    "argocd": {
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
    },
}

FORGEJO_TUNNEL_CONFIG = {
    "ingresses": [
        {
            "hostname": "forgejo.app.fieldsofbears.com",
            "service": "https://forgejo-https.forgejo.svc.cluster.local:443",
            "origin_request": {
                "origin_server_name": "forgejo.internal.stoneydavis.com",
                "no_tls_verify": False,
            },
        },
        {"service": "http_status:404"},
    ],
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


def tunnel_identifiers(tunnel_name: str, config: dict) -> tuple[str, str]:
    """Read the account and tunnel IDs from the tunnel-specific config object."""
    account_id = config["accountId"]
    tunnel_id = config[tunnel_name]["tunnelId"]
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


class CloudflareTunnel(pulumi.ComponentResource):
    """Create a remote Cloudflare tunnel, its config, and a 1Password credential item."""

    tunnel_id: pulumi.Output
    credentials_item_uuid: pulumi.Output

    def __init__(
        self,
        name: str,
        account_id: pulumi.Input[str],
        tunnel_name: str,
        config: dict,
        credentials_vault: str = "Homelab",
        opts: pulumi.ResourceOptions = None,
    ) -> None:
        super().__init__("faerun:cloudflare:CloudflareTunnel", name, None, opts)
        validate_tunnel_config(tunnel_name, config)

        # These resources were originally registered at the stack root. Keep
        # their old URNs so this component refactor adopts existing state.
        root_alias = [pulumi.Alias(parent=pulumi.ROOT_STACK_RESOURCE)]
        tunnel = cloudflare.ZeroTrustTunnelCloudflared(
            f"{tunnel_name}-tunnel",
            account_id=account_id,
            name=tunnel_name,
            config_src="cloudflare",
            opts=pulumi.ResourceOptions(parent=self, aliases=root_alias),
        )
        cloudflare.ZeroTrustTunnelCloudflaredConfig(
            f"{tunnel_name}-tunnel-config",
            account_id=account_id,
            tunnel_id=tunnel.id,
            source="cloudflare",
            config=config,
            opts=pulumi.ResourceOptions(parent=self, aliases=root_alias),
        )

        tunnel_token = cloudflare.get_zero_trust_tunnel_cloudflared_token_output(
            account_id=account_id,
            tunnel_id=tunnel.id,
        )
        credentials = tunnel_token.apply(
            lambda value: tunnel_credentials_json_from_token(value.token)
        )
        credentials_item = onepassword.Item(
            f"{name}-tunnel-credentials",
            category="secure_note",
            title=f"{name}-tunnel",
            vault=onepassword.get_vault_output(name=credentials_vault).uuid,
            sections=[
                {
                    "label": "credentials",
                    "fields": [
                        {
                            "label": "json",
                            "type": "CONCEALED",
                            "value": pulumi.Output.secret(credentials),
                        }
                    ],
                }
            ],
            opts=pulumi.ResourceOptions(parent=self, aliases=root_alias),
        )

        self.tunnel_id = tunnel.id
        self.credentials_item_uuid = credentials_item.uuid
        self.register_outputs(
            {
                "tunnel_id": self.tunnel_id,
                "credentials_item_uuid": self.credentials_item_uuid,
            }
        )


def register_cloudflare_tunnel_configs() -> None:
    """Adopt and manage the declared Cloudflare dashboard tunnel configs."""
    config = pulumi.Config()
    tunnel_configs = config.require_object("cloudflare_tunnels")

    for name, tunnel in REMOTE_TUNNELS.items():
        account_id, tunnel_id = tunnel_identifiers(name, tunnel_configs)
        tunnel_config = tunnel["config"]
        validate_tunnel_config(name, tunnel_config)

        cloudflare.ZeroTrustTunnelCloudflaredConfig(
            f"{name}-cloudflare-tunnel-config",
            account_id=account_id,
            tunnel_id=tunnel_id,
            source="cloudflare",
            config=tunnel_config,
            opts=pulumi.ResourceOptions(import_=f"{account_id}/{tunnel_id}"),
        )


def register_forgejo_tunnel() -> None:
    """Create the Forgejo tunnel and save its credentials in 1Password."""
    config = pulumi.Config()
    tunnel_config = config.require_object("cloudflare_tunnels")
    account_id = tunnel_config["accountId"]

    tunnel = CloudflareTunnel(
        "forgejo",
        account_id=account_id,
        tunnel_name="faerun-forgejo",
        config=FORGEJO_TUNNEL_CONFIG,
    )

    access_policies = cloudflare.get_zero_trust_access_policies_output(
        account_id=account_id,
    )
    aws_policy_id = access_policies.apply(
        lambda result: access_policy_id_by_name(result.results, "AWS")
    )
    access_application = cloudflare.ZeroTrustAccessApplication(
        "forgejo-access-application",
        account_id=account_id,
        name="Forgejo",
        type="self_hosted",
        domain="forgejo.app.fieldsofbears.com",
        destinations=[
            {
                "type": "public",
                "uri": "forgejo.app.fieldsofbears.com",
            }
        ],
        policies=[
            {
                "id": aws_policy_id,
                "precedence": 1,
            }
        ],
    )

    pulumi.export("forgejo_tunnel_id", tunnel.tunnel_id)
    pulumi.export(
        "forgejo_tunnel_credentials_item_uuid",
        tunnel.credentials_item_uuid,
    )
    pulumi.export("forgejo_access_application_id", access_application.id)
