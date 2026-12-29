import unittest

from stacks.flux_mcp_auth import FLUX_MCP_AUTH_ITEM_TITLE
from stacks.onepassword_items import generated_login_item_args


class FluxMcpAuthTests(unittest.TestCase):
    def test_login_item_uses_generated_password_and_no_literal_secret(self):
        args = generated_login_item_args(
            title=FLUX_MCP_AUTH_ITEM_TITLE,
            username="mcp",
            vault="vault-id",
            password_length=64,
            symbols=False,
        )

        self.assertEqual(args["category"], "login")
        self.assertEqual(args["title"], "flux-mcp-auth")
        self.assertEqual(args["vault"], "vault-id")
        self.assertEqual(args["username"], "mcp")
        self.assertEqual(
            args["password_recipe"],
            {
                "length": 64,
                "letters": True,
                "digits": True,
                "symbols": False,
            },
        )
        self.assertNotIn("password", args)
