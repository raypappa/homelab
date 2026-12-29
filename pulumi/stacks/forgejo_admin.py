"""Pulumi-managed Forgejo administrator credentials."""

import pulumi
import pulumi_onepassword as onepassword

from stacks.onepassword_vaults import vault_id
from stacks.onepassword_items import generated_login_item_args


def register_forgejo_admin_credentials() -> onepassword.Item:
    """Create the Forgejo admin Login item without exposing its password."""
    return onepassword.Item(
        "forgejo-admin-credentials",
        **generated_login_item_args(
            title="forgejo-admin",
            username="cdavis",
            vault=vault_id("Homelab"),
            password_length=40,
            symbols=True,
        ),
        opts=pulumi.ResourceOptions(additional_secret_outputs=["password"]),
    )
