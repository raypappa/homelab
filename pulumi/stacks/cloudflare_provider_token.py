"""Reference the Cloudflare API token used by Pulumi's provider."""

import json

import pulumi
import pulumi_cloudflare as cloudflare
import pulumi_onepassword as onepassword

from stacks.cloudflare_exporter import zone_resource

PROVIDER_TOKEN_CANDIDATE_NAME = "Pulumi migration candidate"
PROVIDER_TOKEN_CANDIDATE_ITEM_TITLE = "pulumi-cloudflare-api-token-candidate"

# Permissions required by the Cloudflare resources declared in this Pulumi
# program. Keep account-level operations in the account policy and limit DNS
# operations to the configured fieldsofbears.com zone.
ACCOUNT_PERMISSION_GROUPS = [
    {"id": "5bc3f8b21c554832afc660159ab75fa4"},  # Account API Tokens Write
    {"id": "eb56a6953c034b9d97dd838155666f06"},  # Account API Tokens Read
    {"id": "1e13c5124ca64b72b1969a67e8829049"},  # Access: Apps and Policies Write
    {"id": "7ea222f6d5064cfa89ea366d7c1fee89"},  # Access: Apps and Policies Read
    {"id": "ad7a6f88896d498f98eb30592abfbbf4"},  # Access: Apps Write
    {"id": "2dd44e425a914fb98f8d1ddbbcd66915"},  # Access: Apps Read
    {"id": "84b9a6a947474555aeb43a82300ce145"},  # Access: Policies Read
    {"id": "a1c0fec57cf94af79479a6d827fa518c"},  # Access: Service Tokens Write
    {"id": "91f7ce32fa614d73b7e1fc8f0e78582b"},  # Access: Service Tokens Read
    {
        "id": "037b9e348b3b42d4b46ea2fcb1cfb3e7"
    },  # Cloudflare One Connector: cloudflared Write
    {
        "id": "c1968d31028d4239976ec3bc4750bbf6"
    },  # Cloudflare One Connector: cloudflared Read
    {"id": "c07321b023e944ff818fec44d8203567"},  # Cloudflare Tunnel Write
    {"id": "efea2ab8357b47888938f101ae5e053f"},  # Cloudflare Tunnel Read
]
ZONE_PERMISSION_GROUPS = [
    {"id": "82e64a83756745bbbb1c9c2701bf816b"},  # DNS Read
    {"id": "4755a26eedb94da69e1066d98aa820be"},  # DNS Write
]


def get_cloudflare_provider_token() -> cloudflare.AccountToken:
    """Keep the imported token protected without rewriting its permission set."""
    account_id = pulumi.Config("faerun").require_object("cloudflare_tunnels")[
        "accountId"
    ]
    return cloudflare.AccountToken(
        "pulumi-cloudflare-api-token",
        account_id=account_id,
        name="Pulumi",
        policies=[],
        status="active",
        opts=pulumi.ResourceOptions(
            protect=True,
            # Keep the existing provider credential's permissions unchanged.
            ignore_changes=["policies"],
        ),
    )


def provider_token_candidate_policies(account_id: str, zone_id: str) -> list[dict]:
    """Build scoped policies for the provider migration candidate."""
    return [
        {
            "effect": "allow",
            "permission_groups": ACCOUNT_PERMISSION_GROUPS,
            "resources": json.dumps({f"com.cloudflare.api.account.{account_id}": "*"}),
        },
        {
            "effect": "allow",
            "permission_groups": ZONE_PERMISSION_GROUPS,
            "resources": json.dumps(zone_resource(zone_id)),
        },
    ]


def provider_token_candidate_item_args(
    token: pulumi.Input[str], vault: pulumi.Input[str]
) -> dict:
    """Build the concealed 1Password item for the migration candidate token."""
    return {
        "category": "secure_note",
        "title": PROVIDER_TOKEN_CANDIDATE_ITEM_TITLE,
        "vault": vault,
        "sections": [
            {
                "label": "Cloudflare API Token",
                "fields": [
                    {
                        "label": "credential",
                        "type": "CONCEALED",
                        "value": token,
                    }
                ],
            }
        ],
    }


def register_cloudflare_provider_token_candidate() -> None:
    """Create a separate protected token; leave the active provider unchanged."""
    config = pulumi.Config("faerun")
    cloudflare_config = config.require_object("cloudflare_tunnels")
    account_id = cloudflare_config["accountId"]
    zone_id = cloudflare_config["zoneId"]
    expires_on = pulumi.Config().require(
        "cloudflare_provider_token_candidate_expires_on"
    )

    token = cloudflare.AccountToken(
        "pulumi-cloudflare-api-token-candidate",
        account_id=account_id,
        name=PROVIDER_TOKEN_CANDIDATE_NAME,
        policies=provider_token_candidate_policies(account_id, zone_id),
        expires_on=expires_on,
        opts=pulumi.ResourceOptions(protect=True),
    )
    credentials_item = onepassword.Item(
        "pulumi-cloudflare-api-token-candidate-credentials",
        **provider_token_candidate_item_args(
            token=pulumi.Output.secret(token.value),
            vault=onepassword.get_vault_output(name="Homelab").uuid,
        ),
        opts=pulumi.ResourceOptions(protect=True),
    )
    pulumi.export(
        "cloudflare_provider_token_candidate_item_uuid", credentials_item.uuid
    )
