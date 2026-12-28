"""Static Route 53 records for the public ``stoneydavis.com`` zone.

This inventory intentionally excludes Route 53's zone-generated apex NS/SOA,
transient ``_acme-challenge`` TXT records, and the dynamically managed puma
records.
"""

import pulumi
from pulumi_aws import route53


ZONE_ID = "Z07993151Z48PIABM0XKH"

# Read-only inventory taken 2026-12-28. Every record here is imported by its
# existing Route 53 identity rather than created as a duplicate.
STATIC_RECORDS = (
    {
        "key": "apex-a",
        "name": "stoneydavis.com.",
        "type": "A",
        "ttl": 86400,
        "records": ("69.163.157.141",),
    },
    {
        "key": "apex-mx",
        "name": "stoneydavis.com.",
        "type": "MX",
        "ttl": 86400,
        "records": ("1 mail.tutanota.de.",),
    },
    {
        "key": "apex-txt",
        "name": "stoneydavis.com.",
        "type": "TXT",
        "ttl": 86400,
        "records": (
            "v=spf1 include:spf.tutanota.de -all",
            "t-verify=ecd227e94dc04acf19f5b5f626de7276",
            "CHJPBNQGIKHLBGXVLCB5B3UGAGF2ZSBMB3VUZCBTESBZZWNYZXQGYMFZZS4GYNDOYWHHAGEUIG5VCGUGEW91IHJLYWXSESBQDXN0IGZVDW5KIG1LIHRYB2XSAW5NLIBODHRWOI8VDGLUEXVYBC5JB20VNHBVEWM2ECIK",
        ),
    },
    {
        "key": "dmarc-txt",
        "name": "_dmarc.stoneydavis.com.",
        "type": "TXT",
        "ttl": 86400,
        "records": ("v=DMARC1; p=quarantine; adkim=s",),
    },
    {
        "key": "dkim-s1-cname",
        "name": "s1._domainkey.stoneydavis.com.",
        "type": "CNAME",
        "ttl": 86400,
        "records": ("s1._domainkey.tutanota.de.",),
    },
    {
        "key": "dkim-s2-cname",
        "name": "s2._domainkey.stoneydavis.com.",
        "type": "CNAME",
        "ttl": 86400,
        "records": ("s2._domainkey.tutanota.de.",),
    },
    {
        "key": "charon-a",
        "name": "charon.stoneydavis.com.",
        "type": "A",
        "ttl": 86400,
        "records": ("149.202.70.118",),
    },
    {
        "key": "kronus-a",
        "name": "kronus.stoneydavis.com.",
        "type": "A",
        "ttl": 86400,
        "records": ("217.182.30.193",),
    },
    {
        "key": "mercury-a",
        "name": "mercury.stoneydavis.com.",
        "type": "A",
        "ttl": 86400,
        "records": ("217.182.30.192",),
    },
    {
        "key": "ns1-a",
        "name": "ns1.stoneydavis.com.",
        "type": "A",
        "ttl": 86400,
        "records": ("37.187.100.97",),
    },
    {
        "key": "orca-a",
        "name": "orca.stoneydavis.com.",
        "type": "A",
        "ttl": 86400,
        "records": ("192.99.90.80",),
    },
    {
        "key": "panda-a",
        "name": "panda.stoneydavis.com.",
        "type": "A",
        "ttl": 7200,
        "records": ("76.146.252.31",),
    },
    {
        "key": "sloth-a",
        "name": "sloth.stoneydavis.com.",
        "type": "A",
        "ttl": 86400,
        "records": ("37.187.100.97",),
    },
    {
        "key": "gitpod-sloth-cname",
        "name": "gitpod.sloth.stoneydavis.com.",
        "type": "CNAME",
        "ttl": 86400,
        "records": ("sloth.stoneydavis.com",),
    },
)


def record_import_id(record: dict[str, object]) -> str:
    """Return the Pulumi AWS provider identity for a simple Route 53 record."""
    return f"{ZONE_ID}_{record['name'].rstrip('.')}_{record['type']}"


def register_static_records(hosted_zone_id: pulumi.Input[str]) -> None:
    """Register/import each static record from the live hosted-zone inventory."""
    for record in STATIC_RECORDS:
        route53.Record(
            f"route53-{record['key']}",
            zone_id=hosted_zone_id,
            name=record["name"],
            type=record["type"],
            ttl=record["ttl"],
            records=list(record["records"]),
            opts=pulumi.ResourceOptions(import_=record_import_id(record)),
        )
