import unittest
from unittest.mock import patch

from stacks.route53_records import Route53ZoneRecords, ZONE_ID


class Route53RecordsTests(unittest.TestCase):
    def setUp(self):
        with (
            patch("pulumi.ComponentResource.__init__", autospec=True),
            patch("pulumi.ComponentResource.register_outputs", autospec=True),
            patch("stacks.route53_records.pulumi.ResourceOptions") as resource_options,
            patch("stacks.route53_records.route53.Record") as record_resource,
        ):
            self.component = Route53ZoneRecords("stoneydavis.com", "test-zone-id")

        self.records = {
            call.args[0]: call.kwargs for call in record_resource.call_args_list
        }
        self.resource_options = resource_options.call_args_list

    def test_static_records_are_explicitly_nested_imports(self):
        expected_names = {
            "apex-a",
            "apex-mx",
            "apex-txt",
            "dmarc-txt",
            "dkim-s1-cname",
            "dkim-s2-cname",
            "charon-a",
            "kronus-a",
            "mercury-a",
            "ns1-a",
            "orca-a",
            "panda-a",
            "sloth-a",
            "gitpod-sloth-cname",
        }

        self.assertEqual(set(self.records), expected_names)
        self.assertEqual(len(self.resource_options), len(expected_names))

        for record, opts_call in zip(self.records.values(), self.resource_options):
            record_name = record["name"].rstrip(".")
            record_type = record["type"]
            expected_import_id = f"{ZONE_ID}_{record_name}_{record_type}"

            self.assertEqual(record["zone_id"], "test-zone-id")
            self.assertEqual(
                opts_call.kwargs,
                {"parent": self.component, "import_": expected_import_id},
            )

    def test_records_are_grouped_by_purpose(self):
        expected_groups = {
            "register_apex_address_records": {"apex-a"},
            "register_email_records": {
                "apex-mx",
                "apex-txt",
                "dmarc-txt",
                "dkim-s1-cname",
                "dkim-s2-cname",
            },
            "register_host_address_records": {
                "charon-a",
                "kronus-a",
                "mercury-a",
                "ns1-a",
                "orca-a",
                "panda-a",
                "sloth-a",
            },
            "register_sloth_alias_records": {"gitpod-sloth-cname"},
        }

        for method_name, expected_names in expected_groups.items():
            with self.subTest(method=method_name):
                with patch("stacks.route53_records.route53.Record") as record_resource:
                    getattr(self.component, method_name)("test-zone-id")

                self.assertEqual(
                    {call.args[0] for call in record_resource.call_args_list},
                    expected_names,
                )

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
