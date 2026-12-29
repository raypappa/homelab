"""Pulumi-managed Forgejo administrator credentials."""

import pulumi
import pulumi_onepassword as onepassword

from stacks.onepassword_vaults import vault_id


def forgejo_admin_item_args(vault: pulumi.Input[str]) -> dict:
    """Build a Login item using 1Password's password generator."""
    return {
        "category": "login",
        "title": "forgejo-admin",
        "vault": vault,
        "username": "cdavis",
        "password_recipe": {
            "length": 40,
            "letters": True,
            "digits": True,
            "symbols": True,
        },
    }


def register_forgejo_admin_credentials() -> onepassword.Item:
    """Create the Forgejo admin Login item without exposing its password."""
    return onepassword.Item(
        "forgejo-admin-credentials",
        **forgejo_admin_item_args(
            vault=vault_id("Homelab"),
        ),
        opts=pulumi.ResourceOptions(additional_secret_outputs=["password"]),
    )
