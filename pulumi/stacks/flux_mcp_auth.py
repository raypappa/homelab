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


class FluxMcpAuth(pulumi.ComponentResource):
    """Own the Flux MCP bearer-token item and expose only its UUID."""

    item_uuid: pulumi.Output[str]

    def __init__(
        self,
        name: str,
        opts: pulumi.ResourceOptions = None,
    ) -> None:
        super().__init__("faerun:credentials:FluxMcpAuth", name, {}, opts)

        credentials_item = onepassword.Item(
            f"{name}-token",
            **flux_mcp_auth_item_args(
                vault=onepassword.get_vault_output(name="Homelab").uuid,
            ),
            opts=pulumi.ResourceOptions(
                parent=self,
                aliases=[pulumi.Alias(parent=pulumi.ROOT_STACK_RESOURCE)],
                protect=True,
                additional_secret_outputs=["password"],
            ),
        )

        self.item_uuid = credentials_item.uuid
        self.register_outputs({"item_uuid": self.item_uuid})
