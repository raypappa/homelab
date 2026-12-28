import unittest

from stacks.route53_records import STATIC_RECORDS, record_import_id


class Route53RecordsTests(unittest.TestCase):
    def test_static_record_inventory_has_unique_import_identities(self):
        identities = [(record["name"], record["type"]) for record in STATIC_RECORDS]

        self.assertEqual(len(identities), 14)
        self.assertEqual(len(set(identities)), len(identities))

        for record in STATIC_RECORDS:
            self.assertTrue(record["key"])
            self.assertTrue(record["records"])
            self.assertIsInstance(record["ttl"], int)
            self.assertEqual(
                record_import_id(record),
                f"Z07993151Z48PIABM0XKH_{record['name'].rstrip('.')}_{record['type']}",
            )

    def test_dynamic_and_zone_generated_records_are_not_adopted(self):
        records = {(record["name"], record["type"]) for record in STATIC_RECORDS}
        names = {name for name, _ in records}

        self.assertFalse(any("puma" in name for name in names))
        self.assertFalse(any("_acme-challenge" in name for name in names))
        self.assertNotIn(("stoneydavis.com.", "NS"), records)
        self.assertNotIn(("stoneydavis.com.", "SOA"), records)

    def test_txt_records_use_unquoted_provider_values(self):
        txt_records = [record for record in STATIC_RECORDS if record["type"] == "TXT"]

        self.assertTrue(txt_records)
        for record in txt_records:
            for value in record["records"]:
                self.assertFalse(value.startswith('"'))
                self.assertFalse(value.endswith('"'))


if __name__ == "__main__":
    unittest.main()
