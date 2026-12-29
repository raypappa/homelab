import unittest

from stacks.flux_mcp_auth import flux_mcp_auth_item_args


class FluxMcpAuthTests(unittest.TestCase):
    def test_login_item_uses_generated_password_and_no_literal_secret(self):
        args = flux_mcp_auth_item_args("vault-id")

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
