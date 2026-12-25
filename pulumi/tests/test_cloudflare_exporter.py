import unittest

from stacks.cloudflare_exporter import (
    EXPORTER_ITEM_TITLE,
    ZONE_SCOPE,
    exporter_item_args,
    zone_resource,
)


class CloudflareExporterTests(unittest.TestCase):
    def test_zone_resource_is_restricted_to_the_zone(self):
        zone_id = "0123456789abcdef0123456789abcdef"

        self.assertEqual(
            zone_resource(zone_id),
            {f"{ZONE_SCOPE}.{zone_id}": "*"},
        )

    def test_item_fields_match_external_secret_lookups(self):
        item = exporter_item_args(
            zone_id="0123456789abcdef0123456789abcdef",
            token="secret-token",
            vault="vault-id",
        )

        self.assertEqual(EXPORTER_ITEM_TITLE, item["title"])
        self.assertEqual(item["category"], "secure_note")
        self.assertEqual(item["vault"], "vault-id")
        self.assertEqual(
            item["sections"][0]["fields"],
            [
                {
                    "label": "CF_API_TOKEN",
                    "type": "CONCEALED",
                    "value": "secret-token",
                },
                {
                    "label": "CF_ZONES",
                    "type": "STRING",
                    "value": "0123456789abcdef0123456789abcdef",
                },
            ],
        )


if __name__ == "__main__":
    unittest.main()
