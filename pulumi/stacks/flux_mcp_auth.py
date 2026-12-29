"""Pulumi-managed bearer token for the Flux MCP endpoint."""

import pulumi
import pulumi_onepassword as onepassword


FLUX_MCP_AUTH_ITEM_TITLE = "flux-mcp-auth"


def flux_mcp_auth_item_args(vault: pulumi.Input[str]) -> dict:
    """Build a 1Password Login item with a generated bearer token."""
    return {
        "category": "login",
        "title": FLUX_MCP_AUTH_ITEM_TITLE,
        "vault": vault,
        "username": "mcp",
        "password_recipe": {
            "length": 64,
            "letters": True,
            "digits": True,
            "symbols": False,
        },
    }


def register_flux_mcp_auth_token() -> onepassword.Item:
    """Create a protected 1Password item without exposing the token value."""
    return onepassword.Item(
        "flux-mcp-auth-token",
        **flux_mcp_auth_item_args(
            vault=onepassword.get_vault_output(name="Homelab").uuid,
        ),
        opts=pulumi.ResourceOptions(
            protect=True,
            additional_secret_outputs=["password"],
        ),
    )
