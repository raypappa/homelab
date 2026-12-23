"""Manage the existing Server Ops PagerDuty service."""

import pulumi
import pulumi_pagerduty as pagerduty
import pulumi_onepassword as onepassword

SERVER_OPS_ID = "PE8OXUM"
SERVER_OPS_NAME = "Server Ops"
GRAFANA_INTEGRATION_SUMMARY = "Grafana"
EVENTS_API_V2_INTEGRATION_TYPE = "events_api_v2_inbound_integration"
GRAFANA_SOURCE_ITEM_UUID = "6e4f6tspwea2pzqonfit3wrcsa"
GRAFANA_LOGIN_ITEM_TITLE = "Pagerduty - Server Ops - Grafana Login"


def _timeout_config(value: int | None) -> str:
    """Keep the imported PagerDuty timeout unchanged, including disabled values."""
    return "null" if value is None else str(value)


def register_server_ops_service() -> pagerduty.Service:
    """Import Server Ops into Pulumi without allowing accidental deletion."""
    existing_service = pagerduty.get_service(name=SERVER_OPS_NAME)
    if existing_service.id != SERVER_OPS_ID:
        raise ValueError(
            f"Expected PagerDuty service {SERVER_OPS_ID} named {SERVER_OPS_NAME!r}, "
            f"found {existing_service.id}"
        )

    return pagerduty.Service(
        "server-ops",
        name=existing_service.name,
        acknowledgement_timeout=_timeout_config(
            existing_service.acknowledgement_timeout
        ),
        auto_resolve_timeout=_timeout_config(existing_service.auto_resolve_timeout),
        description=existing_service.description or "",
        escalation_policy=existing_service.escalation_policy,
        opts=pulumi.ResourceOptions(import_=SERVER_OPS_ID, protect=True),
    )


def register_grafana_events_api(service_id: pulumi.Input[str]):
    """Import Grafana's existing Events API integration without rotating its key."""
    existing_integration = pagerduty.get_service_integration(
        service_name=SERVER_OPS_NAME,
        integration_summary=GRAFANA_INTEGRATION_SUMMARY,
    )

    return pagerduty.ServiceIntegration(
        "server-ops-grafana-events-api",
        name=existing_integration.integration_summary,
        service=service_id,
        type=EVENTS_API_V2_INTEGRATION_TYPE,
        opts=pulumi.ResourceOptions(
            import_=f"{SERVER_OPS_ID}.{existing_integration.id}",
            protect=True,
        ),
    )


def create_grafana_login_item() -> onepassword.Item:
    """Copy the existing Events API credential into a managed Login item."""
    source_item = onepassword.get_item_output(
        uuid=GRAFANA_SOURCE_ITEM_UUID,
        vault=onepassword.get_vault_output(name="Homelab").uuid,
    )

    return onepassword.Item(
        "pagerduty-grafana-login",
        category="login",
        title=GRAFANA_LOGIN_ITEM_TITLE,
        vault=source_item.vault,
        url=source_item.url,
        password=pulumi.Output.secret(source_item.credential),
        opts=pulumi.ResourceOptions(protect=True),
    )
