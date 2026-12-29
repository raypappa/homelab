import unittest

from stacks.onepassword_items import generated_login_item_args


class ForgejoAdminCredentialTests(unittest.TestCase):
    def test_login_item_uses_generated_password_and_no_literal_secret(self):
        args = generated_login_item_args(
            title="forgejo-admin",
            username="cdavis",
            vault="vault-id",
            password_length=40,
            symbols=True,
        )

        self.assertEqual(args["category"], "login")
        self.assertEqual(args["title"], "forgejo-admin")
        self.assertEqual(args["vault"], "vault-id")
        self.assertEqual(args["username"], "cdavis")
        self.assertEqual(
            args["password_recipe"],
            {
                "length": 40,
                "letters": True,
                "digits": True,
                "symbols": True,
            },
        )
        self.assertNotIn("password", args)
