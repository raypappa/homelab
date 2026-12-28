import unittest
from unittest.mock import patch

from stacks.route53_records import ZONE_ID, register_static_records


class Route53RecordsTests(unittest.TestCase):
    def setUp(self):
        with patch("stacks.route53_records.route53.Record") as record_resource:
            register_static_records("test-zone-id")

        self.records = {
            call.args[0]: call.kwargs for call in record_resource.call_args_list
        }

    def test_static_records_are_explicit_imports(self):
        self.assertEqual(len(self.records), 14)

        for record in self.records.values():
            record_name = record["name"].rstrip(".")
            record_type = record["type"]
            expected_import_id = f"{ZONE_ID}_{record_name}_{record_type}"

            self.assertEqual(record["zone_id"], "test-zone-id")
            self.assertEqual(record["opts"].import_, expected_import_id)

    def test_dynamic_and_zone_generated_records_are_not_adopted(self):
        records = {(record["name"], record["type"]) for record in self.records.values()}
        names = {name for name, _ in records}

        self.assertFalse(any("puma" in name for name in names))
        self.assertFalse(any("_acme-challenge" in name for name in names))
        self.assertNotIn(("stoneydavis.com.", "NS"), records)
        self.assertNotIn(("stoneydavis.com.", "SOA"), records)

    def test_txt_records_use_unquoted_provider_values(self):
        txt_records = [
            record for record in self.records.values() if record["type"] == "TXT"
        ]

        self.assertTrue(txt_records)
        for record in txt_records:
            for value in record["records"]:
                self.assertFalse(value.startswith('"'))
                self.assertFalse(value.endswith('"'))


if __name__ == "__main__":
    unittest.main()
