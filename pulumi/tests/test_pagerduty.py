import unittest

from stacks.pagerduty import (
    EVENTS_API_V2_INTEGRATION_TYPE,
    GRAFANA_LOGIN_ITEM_TITLE,
    GRAFANA_INTEGRATION_NAME,
    GRAFANA_LOGIN_ITEM_URL,
    SERVER_OPS_ID,
    SERVER_OPS_NAME,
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
            "https://stoneydavis.pagerduty.com/service-directory",
        )
        self.assertEqual(
            EVENTS_API_V2_INTEGRATION_TYPE,
            "events_api_v2_inbound_integration",
        )

    def test_timeout_config_preserves_enabled_and_disabled_values(self):
        self.assertEqual(_timeout_config(600), "600")
        self.assertEqual(_timeout_config(None), "null")


if __name__ == "__main__":
    unittest.main()
