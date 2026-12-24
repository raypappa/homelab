import base64
import json
import unittest

from stacks.cloudflare_tunnels import (
    FORGEJO_TUNNEL_CONFIG,
    REMOTE_ACCESS_APPLICATIONS,
    REMOTE_TUNNELS,
    access_application_import_id,
    access_policy_id_by_name,
    tunnel_dns_record_args,
    tunnel_dns_target,
    tunnel_credentials_item_args,
    tunnel_identifiers,
    tunnel_credentials_json_from_token,
    validate_tunnel_config,
)


class CloudflareTunnelConfigTests(unittest.TestCase):
    def test_tunnel_identifiers_use_tunnel_specific_config(self):
        config = {
            "accountId": "account-id",
            "argocd": {"tunnelId": "tunnel-id"},
        }

        self.assertEqual(
            tunnel_identifiers("argocd", config),
            ("account-id", "tunnel-id"),
        )

    def test_create_tunnel_has_no_required_import_id(self):
        config = {"accountId": "account-id"}

        self.assertEqual(tunnel_identifiers("forgejo", config), ("account-id", None))

    def test_remote_tunnels_declare_import_and_create_modes(self):
        self.assertEqual(REMOTE_TUNNELS["argocd"]["mode"], "import")
        self.assertEqual(REMOTE_TUNNELS["forgejo"]["mode"], "create")
        self.assertFalse(REMOTE_TUNNELS["argocd"]["export_credentials"])
        self.assertTrue(REMOTE_TUNNELS["forgejo"]["export_credentials"])

    def test_credentials_use_concealed_field_in_secure_note(self):
        args = tunnel_credentials_item_args(
            title="forgejo-tunnel",
            vault="Homelab",
            credentials="credentials-json",
        )
        field = args["sections"][0]["fields"][0]

        self.assertEqual(args["category"], "secure_note")
        self.assertEqual(args["title"], "forgejo-tunnel")
        self.assertEqual(args["vault"], "Homelab")
        self.assertEqual(field["label"], "json")
        self.assertEqual(field["type"], "CONCEALED")
        self.assertEqual(field["value"], "credentials-json")

    def test_argocd_ingress_uses_verified_https_origin(self):
        argocd = REMOTE_TUNNELS["argocd"]
        config = argocd["config"]
        route, catch_all = config["ingresses"]

        self.assertEqual(route["hostname"], "argocd.fieldsofbears.com")
        self.assertEqual(
            route["service"],
            "https://argocd-server.argocd.svc.cluster.local:443",
        )
        self.assertEqual(
            route["origin_request"]["origin_server_name"],
            "argocd.internal.stoneydavis.com",
        )
        self.assertFalse(route["origin_request"]["no_tls_verify"])
        self.assertEqual(catch_all, {"service": "http_status:404"})
        self.assertEqual(
            argocd["observed_unsupported_config"],
            {"warp-routing": {"enabled": False}},
        )
        validate_tunnel_config("argocd", config)

    def test_forgejo_ingress_routes_to_cluster_service(self):
        route, catch_all = FORGEJO_TUNNEL_CONFIG["ingresses"]

        self.assertEqual(route["hostname"], "forgejo.fieldsofbears.com")
        self.assertEqual(
            route["service"],
            "https://forgejo-https.forgejo.svc.cluster.local:443",
        )
        self.assertEqual(
            route["origin_request"]["origin_server_name"],
            "forgejo.internal.stoneydavis.com",
        )
        self.assertFalse(route["origin_request"]["no_tls_verify"])
        self.assertEqual(catch_all, {"service": "http_status:404"})
        validate_tunnel_config("forgejo", FORGEJO_TUNNEL_CONFIG)

    def test_forgejo_access_application_and_dns_are_declared(self):
        self.assertEqual(
            REMOTE_ACCESS_APPLICATIONS["forgejo"],
            {
                "name": "Forgejo",
                "domain": "forgejo.fieldsofbears.com",
                "policy_name": "AWS",
            },
        )
        self.assertEqual(
            tunnel_dns_record_args("forgejo", "zone-id", "tunnel-id.cfargotunnel.com"),
            {
                "zone_id": "zone-id",
                "name": "forgejo.fieldsofbears.com",
                "type": "CNAME",
                "content": "tunnel-id.cfargotunnel.com",
                "ttl": 1,
                "proxied": True,
            },
        )
        self.assertEqual(tunnel_dns_target("tunnel-id"), "tunnel-id.cfargotunnel.com")

    def test_argocd_access_application_import_uses_account_qualified_id(self):
        self.assertEqual(
            REMOTE_ACCESS_APPLICATIONS["argocd"],
            {
                "name": "argocd",
                "domain": "argocd.fieldsofbears.com",
                "policy_name": "AWS",
                "mode": "import",
                "config_key": "argocd",
                "settings": {
                    "app_launcher_visible": True,
                    "auto_redirect_to_identity": False,
                    "enable_binding_cookie": False,
                    "http_only_cookie_attribute": False,
                    "options_preflight_bypass": False,
                    "session_duration": "24h",
                },
            },
        )
        self.assertEqual(
            access_application_import_id(
                "account-id",
                "argocd",
                REMOTE_ACCESS_APPLICATIONS["argocd"],
                {"argocd": {"accessApplicationId": "app-id"}},
            ),
            "accounts/account-id/app-id",
        )
        self.assertIsNone(
            access_application_import_id(
                "account-id",
                "forgejo",
                REMOTE_ACCESS_APPLICATIONS["forgejo"],
                {},
            )
        )

    def test_game_access_application_is_managed_without_a_game_tunnel(self):
        self.assertNotIn("game", REMOTE_TUNNELS)
        self.assertEqual(
            REMOTE_ACCESS_APPLICATIONS["game"],
            {
                "name": "game",
                "domain": "game.fieldsofbears.com",
                "policy_name": "AWS",
                "settings": {
                    "app_launcher_visible": True,
                    "auto_redirect_to_identity": False,
                    "enable_binding_cookie": False,
                    "http_only_cookie_attribute": False,
                    "options_preflight_bypass": False,
                    "session_duration": "24h",
                },
            },
        )

    def test_tunnel_token_converts_to_credentials_json(self):
        token_data = {"a": "account-id", "t": "tunnel-id", "s": "secret-value"}
        token = base64.b64encode(json.dumps(token_data).encode()).decode()

        self.assertEqual(
            json.loads(tunnel_credentials_json_from_token(token)),
            {
                "AccountTag": "account-id",
                "TunnelID": "tunnel-id",
                "TunnelSecret": "secret-value",
            },
        )

    def test_tunnel_token_rejects_missing_credential_fields(self):
        token = base64.b64encode(b'{"a":"account-id"}').decode()

        with self.assertRaisesRegex(ValueError, "missing credential fields"):
            tunnel_credentials_json_from_token(token)

    def test_access_policy_lookup_returns_the_named_reusable_policy(self):
        policy = type(
            "Policy",
            (),
            {"name": "AWS", "id": "policy-id", "reusable": True},
        )()

        self.assertEqual(access_policy_id_by_name([policy], "AWS"), "policy-id")

    def test_access_policy_lookup_rejects_missing_or_ambiguous_names(self):
        policy = type(
            "Policy",
            (),
            {"name": "AWS", "id": "policy-id", "reusable": True},
        )()

        with self.assertRaisesRegex(ValueError, "found 0"):
            access_policy_id_by_name([], "AWS")
        with self.assertRaisesRegex(ValueError, "found 2"):
            access_policy_id_by_name([policy, policy], "AWS")

    def test_access_policy_lookup_rejects_non_reusable_policy(self):
        policy = type(
            "Policy",
            (),
            {"name": "AWS", "id": "policy-id", "reusable": False},
        )()

        with self.assertRaisesRegex(ValueError, "not reusable"):
            access_policy_id_by_name([policy], "AWS")

    def test_tunnel_config_allows_top_level_origin_request_and_path_route(self):
        config = {
            "origin_request": {"origin_server_name": "origin.example.com"},
            "ingresses": [
                {"path": "/api/*", "service": "http://origin:80"},
                {"service": "http_status:404"},
            ],
        }

        validate_tunnel_config("example", config)
        self.assertEqual(
            config["origin_request"]["origin_server_name"],
            "origin.example.com",
        )

    def test_tunnel_config_requires_http_404_catch_all(self):
        with self.assertRaisesRegex(ValueError, "http_status:404"):
            validate_tunnel_config(
                "example",
                {
                    "ingresses": [
                        {"hostname": "example.com", "service": "http://origin:80"},
                        {"service": "http_status:403"},
                    ]
                },
            )

    def test_tunnel_config_requires_final_catch_all(self):
        with self.assertRaisesRegex(ValueError, "catch-all"):
            validate_tunnel_config(
                "example",
                {
                    "ingresses": [
                        {"hostname": "example.com", "service": "http://origin:80"}
                    ]
                },
            )


if __name__ == "__main__":
    unittest.main()
