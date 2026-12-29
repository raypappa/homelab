import json
import unittest

from stacks.cloudflare_provider_token import (
    PROVIDER_TOKEN_V2_ITEM_TITLE,
    provider_token_v2_item_args,
    provider_token_v2_policies,
)


class CloudflareProviderTokenTests(unittest.TestCase):
    def test_v2_policies_limit_dns_to_the_configured_zone(self):
        account_id = "account-id"
        zone_id = "zone-id"

        policies = provider_token_v2_policies(account_id, zone_id)

        self.assertEqual(len(policies), 2)
        self.assertEqual(
            json.loads(policies[0]["resources"]),
            {f"com.cloudflare.api.account.{account_id}": "*"},
        )
        self.assertEqual(
            json.loads(policies[1]["resources"]),
            {f"com.cloudflare.api.account.zone.{zone_id}": "*"},
        )
        self.assertEqual(
            {group["id"] for group in policies[1]["permission_groups"]},
            {
                "82e64a83756745bbbb1c9c2701bf816b",  # DNS Read
                "4755a26eedb94da69e1066d98aa820be",  # DNS Write
            },
        )

    def test_v2_omits_token_management_write_and_revoke_permissions(self):
        policies = provider_token_v2_policies("account-id", "zone-id")
        account_group_ids = {group["id"] for group in policies[0]["permission_groups"]}

        self.assertIn("eb56a6953c034b9d97dd838155666f06", account_group_ids)
        self.assertNotIn("5bc3f8b21c554832afc660159ab75fa4", account_group_ids)
        self.assertIn("a1c0fec57cf94af79479a6d827fa518c", account_group_ids)
        self.assertNotIn("f2f1e4d555854b8593912806eb459691", account_group_ids)
        self.assertNotIn("969eb865330a4d68b215b0cc8fba64ea", account_group_ids)

    def test_v2_secret_is_stored_in_a_concealed_field(self):
        item = provider_token_v2_item_args(
            token="test-token-value",
            vault="vault-id",
        )

        field = item["sections"][0]["fields"][0]
        self.assertEqual(item["title"], PROVIDER_TOKEN_V2_ITEM_TITLE)
        self.assertEqual(field["label"], "credential")
        self.assertEqual(field["type"], "CONCEALED")
        self.assertEqual(field["value"], "test-token-value")


if __name__ == "__main__":
    unittest.main()
