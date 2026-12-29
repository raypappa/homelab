import unittest
from types import SimpleNamespace
from unittest.mock import patch

import pulumi

from stacks.pagerduty import (
    EVENTS_API_V2_INTEGRATION_TYPE,
    GRAFANA_LOGIN_ITEM_TITLE,
    GRAFANA_INTEGRATION_NAME,
    GRAFANA_LOGIN_ITEM_URL,
    SERVER_OPS_ID,
    SERVER_OPS_NAME,
    ServerOps,
    _timeout_config,
)


class PagerDutyTests(unittest.TestCase):
    def test_server_ops_and_grafana_events_api_identity(self):
        self.assertEqual(SERVER_OPS_ID, "PE8OXUM")
        self.assertEqual(SERVER_OPS_NAME, "Server Ops")
        self.assertEqual(GRAFANA_INTEGRATION_NAME, "Grafana Events API")
        self.assertEqual(
            GRAFANA_LOGIN_ITEM_TITLE,
            "Pagerduty - Server Ops - Grafana Login",
        )
        self.assertEqual(
            GRAFANA_LOGIN_ITEM_URL,
            "https://events.pagerduty.com/v2/enqueue",
        )
        self.assertEqual(
            EVENTS_API_V2_INTEGRATION_TYPE,
            "events_api_v2_inbound_integration",
        )

    def test_timeout_config_preserves_enabled_and_disabled_values(self):
        self.assertEqual(_timeout_config(600), "600")
        self.assertEqual(_timeout_config(None), "null")

    def test_related_resources_are_component_children_with_root_aliases(self):
        existing_service = SimpleNamespace(
            id=SERVER_OPS_ID,
            name=SERVER_OPS_NAME,
            acknowledgement_timeout=600,
            auto_resolve_timeout=None,
            description="Server operations",
            escalation_policy="policy-id",
        )

        with (
            patch("pulumi.ComponentResource.__init__"),
            patch("pulumi.ComponentResource.register_outputs") as register_outputs,
            patch(
                "stacks.pagerduty.pagerduty.get_service",
                return_value=existing_service,
            ),
            patch("stacks.pagerduty.pagerduty.Service") as service_resource,
            patch(
                "stacks.pagerduty.pagerduty.ServiceIntegration"
            ) as integration_resource,
            patch("stacks.pagerduty.onepassword.Item") as item_resource,
            patch(
                "stacks.pagerduty.onepassword.get_vault_output",
                return_value=SimpleNamespace(uuid="vault-id"),
            ),
            patch(
                "stacks.pagerduty.pulumi.Output.secret",
                side_effect=lambda value: value,
            ),
        ):
            service_resource.return_value.id = "service-id"
            integration_resource.return_value.integration_key = "integration-key"
            component = ServerOps("server-ops")

        child_calls = (
            service_resource.call_args,
            integration_resource.call_args,
            item_resource.call_args,
        )
        for call in child_calls:
            options = call.kwargs["opts"]
            self.assertIs(options.parent, component)
            self.assertTrue(options.protect)
            self.assertEqual(len(options.aliases), 1)
            self.assertIs(
                options.aliases[0].parent,
                pulumi.ROOT_STACK_RESOURCE,
            )

        self.assertEqual(
            service_resource.call_args.kwargs["opts"].import_,
            SERVER_OPS_ID,
        )
        register_outputs.assert_called_once_with({})
        self.assertEqual(service_resource.call_args.args[0], "server-ops")
        self.assertEqual(
            integration_resource.call_args.args[0],
            "server-ops-grafana-events-api",
        )
        self.assertEqual(item_resource.call_args.args[0], "pagerduty-grafana-login")
        self.assertEqual(item_resource.call_args.kwargs["password"], "integration-key")


if __name__ == "__main__":
    unittest.main()
