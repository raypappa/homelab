"""Pulumi-managed bearer token for the Flux MCP endpoint."""

import pulumi
import pulumi_onepassword as onepassword

from stacks.onepassword_items import generated_login_item_args
from stacks.onepassword_vaults import vault_id


FLUX_MCP_AUTH_ITEM_TITLE = "flux-mcp-auth"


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
            **generated_login_item_args(
                title=FLUX_MCP_AUTH_ITEM_TITLE,
                username="mcp",
                vault=vault_id("Homelab"),
                password_length=64,
                symbols=False,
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
