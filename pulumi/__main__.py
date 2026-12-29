"""A homelab AWS and Cloudflare Pulumi program."""

from stacks.cert_aws_creds import CertManagerAwsCreds
from stacks.cloudflare_exporter import register_cloudflare_exporter_token
from stacks.cloudflare_provider_token import (
    PulumiProviderTokenV2,
    get_cloudflare_provider_token,
)
from stacks.cloudflare_tunnels import CloudflareTunnels
from stacks.github_actions_oidc import register_github_actions_oidc
from stacks.forgejo_admin import register_forgejo_admin_credentials
from stacks.flux_mcp_auth import register_flux_mcp_auth_token
from stacks.home_assistant import HomeAssistant
from stacks.pagerduty import (
    create_grafana_login_item,
    register_grafana_events_api,
    register_server_ops_service,
)
from stacks.route53_records import Route53ZoneRecords
from stacks.weasel import Weasel

import pulumi
import pulumi_cloudflare as cloudflare
from pulumi_aws import route53

primary_hosted_zone_name = "stoneydavis.com."
primary_hosted_zone = route53.Zone(
    "primary-hosted-zone",
    name=primary_hosted_zone_name,
    comment="Managed by Terraform",
    force_destroy=False,
    tags={
        "Created-By": "Terraform",
        "env": "common",
        "ManagedBy": "Terraform",
    },
    opts=pulumi.ResourceOptions(
        import_="Z07993151Z48PIABM0XKH",
        protect=True,
    ),
)
Weasel("weasel", primary_hosted_zone_name, primary_hosted_zone.zone_id)
Route53ZoneRecords(
    primary_hosted_zone_name.removesuffix("."),
    primary_hosted_zone.zone_id,
)
ha = HomeAssistant("home_assistant", primary_hosted_zone_name)
cert_creds = CertManagerAwsCreds(
    "cert-manager-aws-creds",
    hosted_zone_name=primary_hosted_zone_name,
)
CloudflareTunnels("cloudflare-tunnels")
get_cloudflare_provider_token()
cloudflare_config = pulumi.Config("faerun").require_object("cloudflare_tunnels")
cloudflare_token_provisioner = cloudflare.Provider(
    "cloudflare-token-provisioner",
    api_token=pulumi.Config("faerun").require_secret(
        "cloudflare_token_provisioner_api_token"
    ),
)
pulumi_v2 = PulumiProviderTokenV2(
    "pulumi-v2",
    account_id=cloudflare_config["accountId"],
    zone_id=cloudflare_config["zoneId"],
    expires_on=pulumi.Config().require("pulumi_v2_expires_on"),
    provider=cloudflare_token_provisioner,
)
pulumi.export("pulumi_v2_item_uuid", pulumi_v2.item_uuid)
forgejo_admin_credentials = register_forgejo_admin_credentials()
pulumi.export("forgejo_admin_item_uuid", forgejo_admin_credentials.uuid)
flux_mcp_auth_token = register_flux_mcp_auth_token()
pulumi.export("flux_mcp_auth_item_uuid", flux_mcp_auth_token.uuid)
register_cloudflare_exporter_token(cloudflare_token_provisioner)
register_github_actions_oidc()
server_ops = register_server_ops_service()
grafana_events_api = register_grafana_events_api(server_ops.id)
create_grafana_login_item(grafana_events_api.integration_key)
pulumi.export("home_assistant_access_key_id", ha.access_key_id)
pulumi.export("home_assistant_secret_access_key", ha.secret_access_key)
pulumi.export("cert_manager_aws_creds_access_key_id", cert_creds.access_key_id)
pulumi.export("cert_manager_aws_creds_secret_access_key", cert_creds.secret_access_key)
