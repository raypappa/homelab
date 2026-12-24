"""Manage the Cloudflare exporter token and its 1Password item."""

import json
import re
from datetime import datetime, timezone

import pulumi
import pulumi_cloudflare as cloudflare
import pulumi_onepassword as onepassword

ZONE_SCOPE = "com.cloudflare.api.account.zone"
EXPORTER_ITEM_TITLE = "cloudflare-exporter-credentials"
ANALYTICS_PERMISSION_CATEGORY = "analyticsandlogs"


def zone_resource(zone_id: str) -> dict[str, str]:
    """Return a Cloudflare API-token resource selector for one zone."""
    if not isinstance(zone_id, str) or not re.fullmatch(r"[0-9a-fA-F]{32}", zone_id):
        raise ValueError(
            "Cloudflare exporter zone ID must be 32 hexadecimal characters"
        )
    return {f"{ZONE_SCOPE}.{zone_id}": "*"}


def validate_exporter_config(exporter_config: dict) -> tuple[str, str]:
    """Validate the non-secret values required to create the exporter token."""
    zone_id = exporter_config.get("zone_id")
    expires_on = exporter_config.get("expires_on")
    zone_resource(zone_id)
    if not isinstance(expires_on, str):
        raise ValueError("Cloudflare exporter expires_on must be an RFC 3339 string")
    try:
        expiry = datetime.fromisoformat(expires_on.replace("Z", "+00:00"))
    except ValueError as exc:
        raise ValueError(
            "Cloudflare exporter expires_on must be an RFC 3339 timestamp"
        ) from exc
    if expiry.tzinfo is None:
        raise ValueError("Cloudflare exporter expires_on must include a timezone")
    if expiry <= datetime.now(timezone.utc):
        raise ValueError("Cloudflare exporter expires_on must be in the future")
    return zone_id, expires_on


def analytics_read_permission_group(groups) -> str:
    """Select the zone-scoped, selectable Analytics Read permission group."""
    matches = [
        group
        for group in groups
        if group.category == ANALYTICS_PERMISSION_CATEGORY
        and ZONE_SCOPE in group.scopes
        and "analytics" in group.name.lower()
        and group.name.lower().endswith("read")
        and group.is_selectable
    ]
    if len(matches) != 1:
        raise ValueError(
            "Expected exactly one selectable zone-scoped Analytics Read "
            f"permission group, found {len(matches)}"
        )
    return matches[0].id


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

    This is opt-in because it requires a separate Cloudflare token-management
    credential and a confirmed zone ID. The generated token value is passed
    directly to the 1Password item and is deliberately not exported.
    """
    config = pulumi.Config()
    if config.get_bool("manage_cloudflare_exporter_token") is not True:
        return

    zone_id, expires_on = validate_exporter_config(
        config.require_object("cloudflare_exporter")
    )
    token_manager_api_token = pulumi.Config("cloudflare").require_secret(
        "exporterTokenManagerApiToken"
    )

    token_manager = cloudflare.Provider(
        "cloudflare-exporter-token-manager",
        api_token=token_manager_api_token,
    )
    permission_groups = cloudflare.get_api_token_permission_groups_list(
        scope=ZONE_SCOPE,
        opts=pulumi.InvokeOptions(provider=token_manager),
    )
    analytics_group_id = analytics_read_permission_group(permission_groups.results)

    exporter_token = cloudflare.ApiToken(
        "cloudflare-exporter-api-token",
        name="homelab-cloudflare-exporter",
        policies=[
            {
                "effect": "allow",
                "permission_groups": [{"id": analytics_group_id}],
                "resources": json.dumps(zone_resource(zone_id)),
            }
        ],
        expires_on=expires_on,
        opts=pulumi.ResourceOptions(provider=token_manager, protect=True),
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
