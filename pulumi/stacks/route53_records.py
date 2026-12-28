"""Static Route 53 records for the public ``stoneydavis.com`` zone.

This inventory intentionally excludes Route 53's zone-generated apex NS/SOA,
transient ``_acme-challenge`` TXT records, and the dynamically managed puma
records.
"""

import pulumi
from pulumi_aws import route53


ZONE_ID = "Z07993151Z48PIABM0XKH"


class Route53ZoneRecords(pulumi.ComponentResource):
    """Import static records grouped under their hosted-zone domain."""

    def __init__(
        self,
        name: str,
        hosted_zone_id: pulumi.Input[str],
        opts: pulumi.ResourceOptions | None = None,
    ) -> None:
        super().__init__("faerun:route53:HostedZoneRecords", name, {}, opts)

        self.register_apex_address_records(hosted_zone_id)
        self.register_email_records(hosted_zone_id)
        self.register_host_address_records(hosted_zone_id)
        self.register_sloth_alias_records(hosted_zone_id)

        self.register_outputs({})

    def register_apex_address_records(self, hosted_zone_id: pulumi.Input[str]) -> None:
        route53.Record(
            "apex-a",
            zone_id=hosted_zone_id,
            name="stoneydavis.com.",
            type="A",
            ttl=86400,
            records=["69.163.157.141"],
            opts=pulumi.ResourceOptions(
                parent=self,
                import_=f"{ZONE_ID}_stoneydavis.com_A",
            ),
        )

    def register_email_records(self, hosted_zone_id: pulumi.Input[str]) -> None:
        route53.Record(
            "apex-mx",
            zone_id=hosted_zone_id,
            name="stoneydavis.com.",
            type="MX",
            ttl=86400,
            records=["1 mail.tutanota.de."],
            opts=pulumi.ResourceOptions(
                parent=self,
                import_=f"{ZONE_ID}_stoneydavis.com_MX",
            ),
        )
        # Route 53 treats all TXT values at this name as one record set. It
        # contains SPF plus Tuta verification values, so keep it intact.
        route53.Record(
            "apex-txt",
            zone_id=hosted_zone_id,
            name="stoneydavis.com.",
            type="TXT",
            ttl=86400,
            records=[
                "v=spf1 include:spf.tutanota.de -all",
                "t-verify=ecd227e94dc04acf19f5b5f626de7276",
                "CHJPBNQGIKHLBGXVLCB5B3UGAGF2ZSBMB3VUZCBTESBZZWNYZXQGYMFZZS4GYNDOYWHHAGEUIG5VCGUGEW91IHJLYWXSESBQDXN0IGZVDW5KIG1LIHRYB2XSAW5NLIBODHRWOI8VDGLUEXVYBC5JB20VNHBVEWM2ECIK",
            ],
            opts=pulumi.ResourceOptions(
                parent=self,
                import_=f"{ZONE_ID}_stoneydavis.com_TXT",
            ),
        )
        route53.Record(
            "dmarc-txt",
            zone_id=hosted_zone_id,
            name="_dmarc.stoneydavis.com.",
            type="TXT",
            ttl=86400,
            records=["v=DMARC1; p=quarantine; adkim=s"],
            opts=pulumi.ResourceOptions(
                parent=self,
                import_=f"{ZONE_ID}__dmarc.stoneydavis.com_TXT",
            ),
        )
        route53.Record(
            "dkim-s1-cname",
            zone_id=hosted_zone_id,
            name="s1._domainkey.stoneydavis.com.",
            type="CNAME",
            ttl=86400,
            records=["s1._domainkey.tutanota.de."],
            opts=pulumi.ResourceOptions(
                parent=self,
                import_=f"{ZONE_ID}_s1._domainkey.stoneydavis.com_CNAME",
            ),
        )
        route53.Record(
            "dkim-s2-cname",
            zone_id=hosted_zone_id,
            name="s2._domainkey.stoneydavis.com.",
            type="CNAME",
            ttl=86400,
            records=["s2._domainkey.tutanota.de."],
            opts=pulumi.ResourceOptions(
                parent=self,
                import_=f"{ZONE_ID}_s2._domainkey.stoneydavis.com_CNAME",
            ),
        )

    def register_host_address_records(self, hosted_zone_id: pulumi.Input[str]) -> None:
        route53.Record(
            "charon-a",
            zone_id=hosted_zone_id,
            name="charon.stoneydavis.com.",
            type="A",
            ttl=86400,
            records=["149.202.70.118"],
            opts=pulumi.ResourceOptions(
                parent=self,
                import_=f"{ZONE_ID}_charon.stoneydavis.com_A",
            ),
        )
        route53.Record(
            "kronus-a",
            zone_id=hosted_zone_id,
            name="kronus.stoneydavis.com.",
            type="A",
            ttl=86400,
            records=["217.182.30.193"],
            opts=pulumi.ResourceOptions(
                parent=self,
                import_=f"{ZONE_ID}_kronus.stoneydavis.com_A",
            ),
        )
        route53.Record(
            "mercury-a",
            zone_id=hosted_zone_id,
            name="mercury.stoneydavis.com.",
            type="A",
            ttl=86400,
            records=["217.182.30.192"],
            opts=pulumi.ResourceOptions(
                parent=self,
                import_=f"{ZONE_ID}_mercury.stoneydavis.com_A",
            ),
        )
        route53.Record(
            "ns1-a",
            zone_id=hosted_zone_id,
            name="ns1.stoneydavis.com.",
            type="A",
            ttl=86400,
            records=["37.187.100.97"],
            opts=pulumi.ResourceOptions(
                parent=self,
                import_=f"{ZONE_ID}_ns1.stoneydavis.com_A",
            ),
        )
        route53.Record(
            "orca-a",
            zone_id=hosted_zone_id,
            name="orca.stoneydavis.com.",
            type="A",
            ttl=86400,
            records=["192.99.90.80"],
            opts=pulumi.ResourceOptions(
                parent=self,
                import_=f"{ZONE_ID}_orca.stoneydavis.com_A",
            ),
        )
        route53.Record(
            "panda-a",
            zone_id=hosted_zone_id,
            name="panda.stoneydavis.com.",
            type="A",
            ttl=7200,
            records=["76.146.252.31"],
            opts=pulumi.ResourceOptions(
                parent=self,
                import_=f"{ZONE_ID}_panda.stoneydavis.com_A",
            ),
        )
        route53.Record(
            "sloth-a",
            zone_id=hosted_zone_id,
            name="sloth.stoneydavis.com.",
            type="A",
            ttl=86400,
            records=["37.187.100.97"],
            opts=pulumi.ResourceOptions(
                parent=self,
                import_=f"{ZONE_ID}_sloth.stoneydavis.com_A",
            ),
        )

    def register_sloth_alias_records(self, hosted_zone_id: pulumi.Input[str]) -> None:
        route53.Record(
            "gitpod-sloth-cname",
            zone_id=hosted_zone_id,
            name="gitpod.sloth.stoneydavis.com.",
            type="CNAME",
            ttl=86400,
            records=["sloth.stoneydavis.com"],
            opts=pulumi.ResourceOptions(
                parent=self,
                import_=f"{ZONE_ID}_gitpod.sloth.stoneydavis.com_CNAME",
            ),
        )
