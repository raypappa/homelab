"""Static Route 53 records for the public ``stoneydavis.com`` zone.

This inventory intentionally excludes Route 53's zone-generated apex NS/SOA,
transient ``_acme-challenge`` TXT records, and the dynamically managed puma
records.
"""

import pulumi
from pulumi_aws import route53


ZONE_ID = "Z07993151Z48PIABM0XKH"


def register_static_records(hosted_zone_id: pulumi.Input[str]) -> None:
    """Declare/import each static record from the live hosted-zone inventory."""
    route53.Record(
        "route53-apex-a",
        zone_id=hosted_zone_id,
        name="stoneydavis.com.",
        type="A",
        ttl=86400,
        records=["69.163.157.141"],
        opts=pulumi.ResourceOptions(import_=f"{ZONE_ID}_stoneydavis.com_A"),
    )
    route53.Record(
        "route53-apex-mx",
        zone_id=hosted_zone_id,
        name="stoneydavis.com.",
        type="MX",
        ttl=86400,
        records=["1 mail.tutanota.de."],
        opts=pulumi.ResourceOptions(import_=f"{ZONE_ID}_stoneydavis.com_MX"),
    )
    route53.Record(
        "route53-apex-txt",
        zone_id=hosted_zone_id,
        name="stoneydavis.com.",
        type="TXT",
        ttl=86400,
        records=[
            "v=spf1 include:spf.tutanota.de -all",
            "t-verify=ecd227e94dc04acf19f5b5f626de7276",
            "CHJPBNQGIKHLBGXVLCB5B3UGAGF2ZSBMB3VUZCBTESBZZWNYZXQGYMFZZS4GYNDOYWHHAGEUIG5VCGUGEW91IHJLYWXSESBQDXN0IGZVDW5KIG1LIHRYB2XSAW5NLIBODHRWOI8VDGLUEXVYBC5JB20VNHBVEWM2ECIK",
        ],
        opts=pulumi.ResourceOptions(import_=f"{ZONE_ID}_stoneydavis.com_TXT"),
    )
    route53.Record(
        "route53-dmarc-txt",
        zone_id=hosted_zone_id,
        name="_dmarc.stoneydavis.com.",
        type="TXT",
        ttl=86400,
        records=["v=DMARC1; p=quarantine; adkim=s"],
        opts=pulumi.ResourceOptions(import_=f"{ZONE_ID}__dmarc.stoneydavis.com_TXT"),
    )
    route53.Record(
        "route53-dkim-s1-cname",
        zone_id=hosted_zone_id,
        name="s1._domainkey.stoneydavis.com.",
        type="CNAME",
        ttl=86400,
        records=["s1._domainkey.tutanota.de."],
        opts=pulumi.ResourceOptions(
            import_=f"{ZONE_ID}_s1._domainkey.stoneydavis.com_CNAME"
        ),
    )
    route53.Record(
        "route53-dkim-s2-cname",
        zone_id=hosted_zone_id,
        name="s2._domainkey.stoneydavis.com.",
        type="CNAME",
        ttl=86400,
        records=["s2._domainkey.tutanota.de."],
        opts=pulumi.ResourceOptions(
            import_=f"{ZONE_ID}_s2._domainkey.stoneydavis.com_CNAME"
        ),
    )
    route53.Record(
        "route53-charon-a",
        zone_id=hosted_zone_id,
        name="charon.stoneydavis.com.",
        type="A",
        ttl=86400,
        records=["149.202.70.118"],
        opts=pulumi.ResourceOptions(import_=f"{ZONE_ID}_charon.stoneydavis.com_A"),
    )
    route53.Record(
        "route53-kronus-a",
        zone_id=hosted_zone_id,
        name="kronus.stoneydavis.com.",
        type="A",
        ttl=86400,
        records=["217.182.30.193"],
        opts=pulumi.ResourceOptions(import_=f"{ZONE_ID}_kronus.stoneydavis.com_A"),
    )
    route53.Record(
        "route53-mercury-a",
        zone_id=hosted_zone_id,
        name="mercury.stoneydavis.com.",
        type="A",
        ttl=86400,
        records=["217.182.30.192"],
        opts=pulumi.ResourceOptions(import_=f"{ZONE_ID}_mercury.stoneydavis.com_A"),
    )
    route53.Record(
        "route53-ns1-a",
        zone_id=hosted_zone_id,
        name="ns1.stoneydavis.com.",
        type="A",
        ttl=86400,
        records=["37.187.100.97"],
        opts=pulumi.ResourceOptions(import_=f"{ZONE_ID}_ns1.stoneydavis.com_A"),
    )
    route53.Record(
        "route53-orca-a",
        zone_id=hosted_zone_id,
        name="orca.stoneydavis.com.",
        type="A",
        ttl=86400,
        records=["192.99.90.80"],
        opts=pulumi.ResourceOptions(import_=f"{ZONE_ID}_orca.stoneydavis.com_A"),
    )
    route53.Record(
        "route53-panda-a",
        zone_id=hosted_zone_id,
        name="panda.stoneydavis.com.",
        type="A",
        ttl=7200,
        records=["76.146.252.31"],
        opts=pulumi.ResourceOptions(import_=f"{ZONE_ID}_panda.stoneydavis.com_A"),
    )
    route53.Record(
        "route53-sloth-a",
        zone_id=hosted_zone_id,
        name="sloth.stoneydavis.com.",
        type="A",
        ttl=86400,
        records=["37.187.100.97"],
        opts=pulumi.ResourceOptions(import_=f"{ZONE_ID}_sloth.stoneydavis.com_A"),
    )
    route53.Record(
        "route53-gitpod-sloth-cname",
        zone_id=hosted_zone_id,
        name="gitpod.sloth.stoneydavis.com.",
        type="CNAME",
        ttl=86400,
        records=["sloth.stoneydavis.com"],
        opts=pulumi.ResourceOptions(
            import_=f"{ZONE_ID}_gitpod.sloth.stoneydavis.com_CNAME"
        ),
    )
