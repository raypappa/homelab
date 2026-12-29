"""Reference the Cloudflare API token used by Pulumi's provider."""

import pulumi
import pulumi_cloudflare as cloudflare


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
