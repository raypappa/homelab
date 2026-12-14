import unittest
from types import SimpleNamespace

from stacks.cloudflare_exporter import (
    ANALYTICS_PERMISSION_CATEGORY,
    EXPORTER_ITEM_TITLE,
    ZONE_SCOPE,
    analytics_read_permission_group,
    exporter_item_args,
    validate_exporter_config,
    zone_resource,
)


class CloudflareExporterTests(unittest.TestCase):
    def test_zone_resource_is_restricted_to_the_zone(self):
        zone_id = "0123456789abcdef0123456789abcdef"

        self.assertEqual(
            zone_resource(zone_id),
            {f"{ZONE_SCOPE}.{zone_id}": "*"},
        )

    def test_zone_resource_rejects_malformed_ids(self):
        with self.assertRaisesRegex(ValueError, "32 hexadecimal"):
            zone_resource("not-a-zone-id")
        with self.assertRaisesRegex(ValueError, "32 hexadecimal"):
            zone_resource(None)

    def test_exporter_config_requires_timezone_and_expiry(self):
        zone_id = "0123456789abcdef0123456789abcdef"
        self.assertEqual(
            validate_exporter_config(
                {"zone_id": zone_id, "expires_on": "2027-12-14T00:00:00Z"}
            ),
            (zone_id, "2027-12-14T00:00:00Z"),
        )
        with self.assertRaisesRegex(ValueError, "include a timezone"):
            validate_exporter_config(
                {"zone_id": zone_id, "expires_on": "2027-12-14T00:00:00"}
            )
        with self.assertRaisesRegex(ValueError, "expires_on"):
            validate_exporter_config({"zone_id": zone_id})
        with self.assertRaisesRegex(ValueError, "in the future"):
            validate_exporter_config(
                {"zone_id": zone_id, "expires_on": "2000-01-01T00:00:00Z"}
            )

    def test_selects_only_zone_analytics_read_permission(self):
        expected = SimpleNamespace(
            id="analytics-read-id",
            name="Analytics Read",
            category=ANALYTICS_PERMISSION_CATEGORY,
            scopes=[ZONE_SCOPE],
            is_selectable=True,
        )
        groups = [
            SimpleNamespace(
                id="account-analytics-read-id",
                name="Account Analytics Read",
                category=ANALYTICS_PERMISSION_CATEGORY,
                scopes=["com.cloudflare.api.account"],
                is_selectable=True,
            ),
            expected,
            SimpleNamespace(
                id="analytics-write-id",
                name="Analytics Write",
                category=ANALYTICS_PERMISSION_CATEGORY,
                scopes=[ZONE_SCOPE],
                is_selectable=True,
            ),
            SimpleNamespace(
                id="unavailable-id",
                name="Other Analytics Read",
                category=ANALYTICS_PERMISSION_CATEGORY,
                scopes=[ZONE_SCOPE],
                is_selectable=False,
            ),
        ]

        self.assertEqual(analytics_read_permission_group(groups), "analytics-read-id")

    def test_rejects_ambiguous_or_missing_permission_group(self):
        group = SimpleNamespace(
            id="analytics-read-id",
            name="Zone Analytics Read",
            category=ANALYTICS_PERMISSION_CATEGORY,
            scopes=[ZONE_SCOPE],
            is_selectable=True,
        )
        with self.assertRaisesRegex(ValueError, "found 0"):
            analytics_read_permission_group([])
        with self.assertRaisesRegex(ValueError, "found 2"):
            analytics_read_permission_group([group, group])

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
