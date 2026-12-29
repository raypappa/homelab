"""Manage the existing Server Ops PagerDuty service."""

import pulumi
import pulumi_pagerduty as pagerduty
import pulumi_onepassword as onepassword

from stacks.onepassword_vaults import vault_id


def _timeout_config(value: int | None) -> str:
    """Keep the imported PagerDuty timeout unchanged, including disabled values."""
    return "null" if value is None else str(value)


class ServerOps(pulumi.ComponentResource):
    """Group the PagerDuty service, Grafana integration, and its credential."""

    SERVER_OPS_ID = "PE8OXUM"
    SERVER_OPS_NAME = "Server Ops"
    GRAFANA_INTEGRATION_NAME = "Grafana Events API"
    EVENTS_API_V2_INTEGRATION_TYPE = "events_api_v2_inbound_integration"
    GRAFANA_LOGIN_ITEM_TITLE = "Pagerduty - Server Ops - Grafana Login"
    GRAFANA_LOGIN_ITEM_URL = "https://events.pagerduty.com/v2/enqueue"

    def __init__(
        self,
        name: str,
        opts: pulumi.ResourceOptions | None = None,
    ) -> None:
        super().__init__("faerun:pagerduty:ServerOps", name, {}, opts)

        service = self._register_server_ops_service()
        integration = self._register_grafana_events_api(service.id)
        self._create_grafana_login_item(integration.integration_key)

        self.register_outputs({})

    def _register_server_ops_service(self) -> pagerduty.Service:
        """Import Server Ops into Pulumi without allowing accidental deletion."""
        existing_service = pagerduty.get_service(name=self.SERVER_OPS_NAME)
        if existing_service.id != self.SERVER_OPS_ID:
            raise ValueError(
                f"Expected PagerDuty service {self.SERVER_OPS_ID} named "
                f"{self.SERVER_OPS_NAME!r}, found {existing_service.id}"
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
            opts=pulumi.ResourceOptions(
                parent=self,
                aliases=[pulumi.Alias(parent=pulumi.ROOT_STACK_RESOURCE)],
                import_=self.SERVER_OPS_ID,
                protect=True,
            ),
        )

    def _register_grafana_events_api(
        self,
        service_id: pulumi.Input[str],
    ) -> pagerduty.ServiceIntegration:
        """Create a new Events API integration for Grafana."""
        return pagerduty.ServiceIntegration(
            "server-ops-grafana-events-api",
            name=self.GRAFANA_INTEGRATION_NAME,
            service=service_id,
            type=self.EVENTS_API_V2_INTEGRATION_TYPE,
            opts=pulumi.ResourceOptions(
                parent=self,
                aliases=[pulumi.Alias(parent=pulumi.ROOT_STACK_RESOURCE)],
                protect=True,
            ),
        )

    def _create_grafana_login_item(
        self,
        integration_key: pulumi.Input[str],
    ) -> onepassword.Item:
        """Store the new integration key in a protected Login item as a secret."""
        return onepassword.Item(
            "pagerduty-grafana-login",
            category="login",
            title=self.GRAFANA_LOGIN_ITEM_TITLE,
            vault=vault_id("Homelab"),
            url=self.GRAFANA_LOGIN_ITEM_URL,
            password=pulumi.Output.secret(integration_key),
            opts=pulumi.ResourceOptions(
                parent=self,
                aliases=[pulumi.Alias(parent=pulumi.ROOT_STACK_RESOURCE)],
                protect=True,
            ),
        )
