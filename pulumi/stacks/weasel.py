import pulumi
from pulumi_aws import route53


class Weasel(pulumi.ComponentResource):
    def __init__(
        self,
        name,
        primary_hosted_zone_name: str,
        hosted_zone_id: pulumi.Input[str],
        opts=None,
    ):
        super().__init__("pkg:index:Weasel", name, None, opts)
        route53.Record(
            "weasel_A_record",
            zone_id=hosted_zone_id,
            name=f"weasel.{primary_hosted_zone_name}",
            type=route53.RecordType.A,
            ttl=86400,
            records=[pulumi.Config().require_object("weasel")["primary_ipv4"]],
            opts=pulumi.ResourceOptions(
                import_="Z07993151Z48PIABM0XKH_weasel.stoneydavis.com_A"
            ),
        )
        route53.Record(
            "weasel_AAAA_record",
            zone_id=hosted_zone_id,
            name=f"weasel.{primary_hosted_zone_name}",
            type=route53.RecordType.AAAA,
            ttl=86400,
            records=[pulumi.Config().require_object("weasel")["primary_ipv6"]],
            opts=pulumi.ResourceOptions(
                import_="Z07993151Z48PIABM0XKH_weasel.stoneydavis.com_AAAA"
            ),
        )
