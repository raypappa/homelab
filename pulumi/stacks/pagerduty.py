"""Manage the existing Server Ops PagerDuty service."""

import pulumi
import pulumi_pagerduty as pagerduty

SERVER_OPS_ID = "PE8OXUM"
SERVER_OPS_NAME = "Server Ops"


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
        escalation_policy=existing_service.escalation_policy,
        opts=pulumi.ResourceOptions(import_=SERVER_OPS_ID, protect=True),
    )
