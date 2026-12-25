"""Manage the Cloudflare exporter token and its 1Password item."""

import json

import pulumi
import pulumi_cloudflare as cloudflare
import pulumi_onepassword as onepassword

ZONE_SCOPE = "com.cloudflare.api.account.zone"
EXPORTER_ITEM_TITLE = "cloudflare-exporter-credentials"
# Stable Cloudflare permission group ID for zone-scoped Analytics Read.
ZONE_ANALYTICS_READ_PERMISSION_GROUP_ID = "9c88f9c5bce24ce7af9a958ba9c504db"


def zone_resource(zone_id: str) -> dict[str, str]:
    """Return a Cloudflare API-token resource selector for one zone."""
    return {f"{ZONE_SCOPE}.{zone_id}": "*"}


def exporter_item_args(
    zone_id: str,
    token: pulumi.Input[str],
    vault: str,
) -> dict:
    """Build the 1Password item fields consumed by the Kubernetes ExternalSecret."""
    return {
        "category": "secure_note",
        "title": EXPORTER_ITEM_TITLE,
        "vault": vault,
        "sections": [
            {
                "label": "Exporter Configuration",
                "fields": [
                    {
                        "label": "CF_API_TOKEN",
                        "type": "CONCEALED",
                        "value": token,
                    },
                    {
                        "label": "CF_ZONES",
                        "type": "STRING",
                        "value": zone_id,
                    },
                ],
            }
        ],
    }


def register_cloudflare_exporter_token() -> None:
    """Create the least-privilege exporter token and store it in 1Password.

    This is opt-in because the configured Cloudflare account API token must be
    allowed to manage account API tokens, and the zone ID must be confirmed.
    The generated token value is passed directly to the 1Password item and is
    deliberately not exported.
    """
    config = pulumi.Config()
    if config.get_bool("manage_cloudflare_exporter_token") is not True:
        return

    exporter_config = config.require_object("cloudflare_exporter")
    zone_id = exporter_config["zone_id"]
    expires_on = exporter_config["expires_on"]
    cloudflare_config = config.require_object("cloudflare_tunnels")
    account_id = cloudflare_config["accountId"]

    exporter_token = cloudflare.AccountToken(
        "cloudflare-exporter-api-token",
        account_id=account_id,
        name="homelab-cloudflare-exporter",
        policies=[
            {
                "effect": "allow",
                "permission_groups": [{"id": ZONE_ANALYTICS_READ_PERMISSION_GROUP_ID}],
                "resources": json.dumps(zone_resource(zone_id)),
            }
        ],
        expires_on=expires_on,
        opts=pulumi.ResourceOptions(protect=True),
    )

    credentials = pulumi.Output.secret(exporter_token.value)
    credentials_item = onepassword.Item(
        "cloudflare-exporter-credentials",
        **exporter_item_args(
            zone_id=zone_id,
            token=credentials,
            vault=onepassword.get_vault_output(name="Homelab").uuid,
        ),
        opts=pulumi.ResourceOptions(protect=True),
    )
    pulumi.export(
        "cloudflare_exporter_credentials_item_uuid",
        credentials_item.uuid,
    )
