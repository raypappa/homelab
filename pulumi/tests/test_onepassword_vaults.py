import unittest

from stacks.onepassword_vaults import HOMELAB_VAULT_ID, vault_id


class OnePasswordVaultTests(unittest.TestCase):
    def test_homelab_vault_id_is_static(self):
        self.assertEqual(vault_id(), HOMELAB_VAULT_ID)
        self.assertEqual(vault_id("Homelab"), HOMELAB_VAULT_ID)

    def test_unknown_vault_fails_without_api_lookup(self):
        with self.assertRaisesRegex(ValueError, "No static 1Password vault ID"):
            vault_id("Unconfigured")


if __name__ == "__main__":
    unittest.main()
