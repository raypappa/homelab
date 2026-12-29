import base64
import json
import unittest

from stacks.cloudflare_tunnels import (
    ACCESS_ONLY_APPLICATIONS,
    FORGEJO_TUNNEL_CONFIG,
    TUNNEL_BUNDLES,
    access_service_token_credentials_item_args,
    access_application_policies,
    endpoint_checker_access_policies,
    access_application_import_id,
    access_policy_id_by_name,
    dns_record_import_id,
    tunnel_dns_record_args,
    tunnel_dns_target,
    tunnel_credentials_item_args,
    tunnel_identifiers,
    tunnel_credentials_json_from_token,
    validate_tunnel_config,
    validate_tunnel_spec,
)


class CloudflareTunnelConfigTests(unittest.TestCase):
    def test_radarr_access_app_opts_into_shared_endpoint_checker_policy(self):
        radarr = TUNNEL_BUNDLES["radarr"]["access_applications"]["radarr"]

        self.assertTrue(radarr["endpoint_checker"])
        self.assertEqual(
            radarr["policies"],
            [{"id": "dc6c17eb-c1a4-4315-be0d-7ae83c720bf5", "precedence": 1}],
        )
        self.assertTrue(radarr["settings"]["service_auth401_redirect"])

    def test_shared_endpoint_checker_policy_precedes_and_preserves_app_policies(self):
        existing = [
            {"id": "identity-policy", "precedence": 1},
            {"id": "fallback-policy", "precedence": 4},
        ]

        policies = endpoint_checker_access_policies(existing, "shared-token-id")

        self.assertEqual(
            policies,
            [
                {
                    "name": "Homelab endpoint checker service auth",
                    "decision": "non_identity",
                    "includes": [{"service_token": {"token_id": "shared-token-id"}}],
                    "precedence": 1,
                },
                {"id": "identity-policy", "precedence": 2},
                {"id": "fallback-policy", "precedence": 5},
            ],
        )
        self.assertEqual(existing[0]["precedence"], 1)

    def test_access_service_token_credentials_are_concealed_in_secure_note(self):
        item_args = access_service_token_credentials_item_args(
            title="homelab-endpoint-checker",
            vault="vault-uuid",
            client_id="client-id",
            client_secret="client-secret",
        )

        self.assertEqual(item_args["category"], "secure_note")
        self.assertEqual(item_args["vault"], "vault-uuid")
        fields = item_args["sections"][0]["fields"]
        self.assertEqual(
            fields,
            [
                {
                    "label": "client_id",
                    "type": "CONCEALED",
                    "value": "client-id",
                },
                {
                    "label": "client_secret",
                    "type": "CONCEALED",
                    "value": "client-secret",
                },
            ],
        )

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
        self.assertEqual(TUNNEL_BUNDLES["argocd"]["mode"], "import")
        self.assertEqual(TUNNEL_BUNDLES["forgejo"]["mode"], "create")
        self.assertEqual(TUNNEL_BUNDLES["argocd"]["config_src"], "cloudflare")
        self.assertTrue(TUNNEL_BUNDLES["argocd"]["export_credentials"])
        self.assertTrue(TUNNEL_BUNDLES["forgejo"]["export_credentials"])

    def test_argocd_bundle_imports_its_dns_record(self):
        argocd = TUNNEL_BUNDLES["argocd"]

        self.assertEqual(
            dns_record_import_id(
                "9c2d58cf3133bf2ccf407649ddb68013", argocd["dns_records"][0]
            ),
            "9c2d58cf3133bf2ccf407649ddb68013/3325b926b119e5ef2c01d02e88beeef9",
        )

    def test_all_declared_tunnel_bundles_have_valid_sources_and_import_ids(self):
        for tunnel_name, tunnel_spec in TUNNEL_BUNDLES.items():
            with self.subTest(tunnel=tunnel_name):
                validate_tunnel_spec(tunnel_name, tunnel_spec)
                for dns_record in tunnel_spec.get("dns_records", []):
                    if dns_record.get("record_id"):
                        self.assertTrue(dns_record_import_id("zone-id", dns_record))
                for app_name, app_spec in tunnel_spec.get(
                    "access_applications", {}
                ).items():
                    if app_spec.get("mode") == "import":
                        self.assertIsNotNone(
                            access_application_import_id(
                                "account-id",
                                app_name,
                                app_spec,
                                {
                                    app_spec.get("config_key", app_name): {
                                        "accessApplicationId": "test-app-id"
                                    }
                                },
                            )
                        )

    def test_rtorrent_cloudflare_bundle_is_retired(self):
        self.assertNotIn("rtorrent", TUNNEL_BUNDLES)
        self.assertFalse(
            any(
                record["name"] == "flood.fieldsofbears.com"
                for tunnel in TUNNEL_BUNDLES.values()
                for record in tunnel.get("dns_records", [])
            )
        )
        self.assertFalse(
            any(
                application["domain"] == "flood.fieldsofbears.com"
                for tunnel in TUNNEL_BUNDLES.values()
                for application in tunnel.get("access_applications", {}).values()
            )
        )

    def test_local_tunnel_spec_does_not_declare_cloudflare_configuration(self):
        local_tunnel = {
            "mode": "import",
            "tunnel_name": "faerun-test",
            "config_src": "local",
        }

        validate_tunnel_spec("test", local_tunnel)
        with self.assertRaisesRegex(ValueError, "must not declare a Cloudflare"):
            validate_tunnel_spec("test", {**local_tunnel, "config": {"ingresses": []}})

    def test_flux_bundle_imports_local_tunnel_dns_and_access_without_remote_config(
        self,
    ):
        flux = TUNNEL_BUNDLES["flux"]

        self.assertEqual(flux["config_src"], "local")
        self.assertNotIn("config", flux)
        self.assertNotIn("config_resource_name", flux)
        self.assertEqual(flux["mode"], "import")
        self.assertTrue(flux["export_credentials"])
        self.assertEqual(
            dns_record_import_id(
                "9c2d58cf3133bf2ccf407649ddb68013", flux["dns_records"][0]
            ),
            "9c2d58cf3133bf2ccf407649ddb68013/58e81a3643b1349b07b5d96022dbac5f",
        )
        self.assertEqual(
            access_application_import_id(
                "account-id",
                "flux",
                flux["access_applications"]["flux"],
                {},
            ),
            "accounts/account-id/b802cba8-8921-4999-b2a7-3ee567d57697",
        )
        validate_tunnel_spec("flux", flux)

    def test_home_assistant_bundle_excludes_jetkvm_and_preserves_app_policies(self):
        home_assistant = TUNNEL_BUNDLES["home-assistant"]

        self.assertEqual(home_assistant["config_src"], "local")
        self.assertNotIn("config", home_assistant)
        self.assertEqual(
            {record["name"] for record in home_assistant["dns_records"]},
            {
                "game.fieldsofbears.com",
                "ha-app.fieldsofbears.com",
                "ha.fieldsofbears.com",
                "ipmi-puma.fieldsofbears.com",
                "neohaiven.fieldsofbears.com",
            },
        )
        self.assertEqual(
            set(home_assistant["access_applications"]),
            {"game", "ha-app", "ha", "ipmi-puma", "neohaiven"},
        )
        self.assertEqual(
            home_assistant["access_applications"]["ha-app"]["policies"],
            [{"id": "ccea0b13-8460-4f79-a2ff-925d5d8605e1", "precedence": 1}],
        )
        self.assertNotIn(
            "jetkvm-771b826edb960f44", home_assistant["access_applications"]
        )
        validate_tunnel_spec("home-assistant", home_assistant)

    def test_jetkvm_resources_are_removed_after_import(self):
        jetkvm_apps = {
            "jetkvm-60242af755b85fa0",
            "jetkvm-771b826edb960f44",
            "jetkvm-b0906a8dbdf332e2",
        }

        self.assertTrue(jetkvm_apps.isdisjoint(ACCESS_ONLY_APPLICATIONS))
        self.assertFalse(
            any("jetkvm" in spec["tunnel_name"] for spec in TUNNEL_BUNDLES.values())
        )
        self.assertFalse(
            any(
                "jetkvm" in record["name"]
                for spec in TUNNEL_BUNDLES.values()
                for record in spec["dns_records"]
            )
        )

    def test_mimir_and_wings_access_applications_are_removed(self):
        self.assertNotIn("mimir", ACCESS_ONLY_APPLICATIONS)
        self.assertNotIn("wings", ACCESS_ONLY_APPLICATIONS)
        self.assertNotIn("mimir", TUNNEL_BUNDLES)
        self.assertNotIn("wings", TUNNEL_BUNDLES)
        self.assertFalse(
            any(
                "mimir" in record["name"] or "wings" in record["name"]
                for spec in TUNNEL_BUNDLES.values()
                for record in spec.get("dns_records", [])
            )
        )

    def test_homepage_bundle_preserves_long_access_session_and_import_ids(self):
        homepage = TUNNEL_BUNDLES["homepage"]

        self.assertEqual(homepage["config_src"], "local")
        self.assertEqual(
            homepage["access_applications"]["homepage"]["settings"]["session_duration"],
            "730h",
        )
        self.assertEqual(
            homepage["access_applications"]["homepage"]["settings"][
                "custom_deny_message"
            ],
            "Please contact the administrator for access",
        )
        self.assertEqual(
            dns_record_import_id(
                "9c2d58cf3133bf2ccf407649ddb68013", homepage["dns_records"][0]
            ),
            "9c2d58cf3133bf2ccf407649ddb68013/8f74778c9d11341f9efc1fbd484b09d7",
        )
        validate_tunnel_spec("homepage", homepage)

    def test_immich_bundle_preserves_both_access_policies(self):
        immich = TUNNEL_BUNDLES["immich"]

        self.assertEqual(immich["config_src"], "local")
        self.assertEqual(len(immich["dns_records"]), 2)
        self.assertEqual(
            immich["access_applications"]["immich-app"]["policies"],
            [{"id": "ccea0b13-8460-4f79-a2ff-925d5d8605e1", "precedence": 1}],
        )
        self.assertEqual(
            immich["access_applications"]["immich"]["policies"],
            [{"id": "dc6c17eb-c1a4-4315-be0d-7ae83c720bf5", "precedence": 1}],
        )
        validate_tunnel_spec("immich", immich)

    def test_joplin_bundle_preserves_client_cert_and_aws_precedence(self):
        joplin = TUNNEL_BUNDLES["joplin"]

        self.assertEqual(
            joplin["access_applications"]["joplin"]["policies"],
            [
                {"id": "ccea0b13-8460-4f79-a2ff-925d5d8605e1", "precedence": 1},
                {"id": "dc6c17eb-c1a4-4315-be0d-7ae83c720bf5", "precedence": 2},
            ],
        )
        validate_tunnel_spec("joplin", joplin)

    def test_monitoring_bundle_excludes_mimir_and_imports_two_apps(self):
        monitoring = TUNNEL_BUNDLES["monitoring"]

        self.assertEqual(monitoring["config_src"], "local")
        self.assertEqual(
            {record["name"] for record in monitoring["dns_records"]},
            {"grafana.fieldsofbears.com", "prometheus.fieldsofbears.com"},
        )
        self.assertEqual(
            set(monitoring["access_applications"]), {"grafana", "prometheus"}
        )
        self.assertNotIn("mimir", monitoring["access_applications"])
        validate_tunnel_spec("monitoring", monitoring)

    def test_timetagger_bundle_preserves_long_session_and_cookie_setting(self):
        timetagger = TUNNEL_BUNDLES["timetagger"]
        settings = timetagger["access_applications"]["timetagger"]["settings"]

        self.assertEqual(settings["session_duration"], "168h")
        self.assertTrue(settings["http_only_cookie_attribute"])
        validate_tunnel_spec("timetagger", timetagger)

    def test_cloudflare_tunnel_spec_requires_complete_remote_configuration(self):
        with self.assertRaisesRegex(ValueError, "must have ingress rules"):
            validate_tunnel_spec(
                "test",
                {
                    "mode": "import",
                    "tunnel_name": "faerun-test",
                    "config_src": "cloudflare",
                    "config_resource_name": "test-config",
                },
            )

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
        argocd = TUNNEL_BUNDLES["argocd"]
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
        forgejo = TUNNEL_BUNDLES["forgejo"]
        self.assertEqual(
            forgejo["access_applications"]["forgejo"],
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
        self.assertIsNone(dns_record_import_id("zone-id", forgejo["dns_records"][0]))
        self.assertEqual(
            dns_record_import_id(
                "zone-id", {"record_id": "record-id", "name": "example.com"}
            ),
            "zone-id/record-id",
        )
        self.assertEqual(tunnel_dns_target("tunnel-id"), "tunnel-id.cfargotunnel.com")

    def test_argocd_access_application_import_uses_account_qualified_id(self):
        self.assertEqual(
            TUNNEL_BUNDLES["argocd"]["access_applications"]["argocd"],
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
                TUNNEL_BUNDLES["argocd"]["access_applications"]["argocd"],
                {"argocd": {"accessApplicationId": "app-id"}},
            ),
            "accounts/account-id/app-id",
        )
        self.assertEqual(
            access_application_import_id(
                "account-id",
                "direct-import",
                {"mode": "import", "application_id": "direct-app-id"},
                {},
            ),
            "accounts/account-id/direct-app-id",
        )
        self.assertIsNone(
            access_application_import_id(
                "account-id",
                "forgejo",
                TUNNEL_BUNDLES["forgejo"]["access_applications"]["forgejo"],
                {},
            )
        )

    def test_game_access_application_is_grouped_with_home_assistant_tunnel(self):
        self.assertEqual(
            TUNNEL_BUNDLES["home-assistant"]["access_applications"]["game"],
            {
                "name": "game",
                "domain": "game.fieldsofbears.com",
                "policies": [
                    {
                        "id": "dc6c17eb-c1a4-4315-be0d-7ae83c720bf5",
                        "precedence": 1,
                    },
                ],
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

    def test_access_application_can_preserve_multiple_live_policy_ids(self):
        live_policies = [
            {"id": "client-cert-id", "precedence": 1},
            {"id": "aws-id", "precedence": 2},
        ]

        self.assertEqual(
            access_application_policies({"policies": live_policies}, policies=None),
            live_policies,
        )

    def test_access_application_policy_name_resolves_to_its_precedence(self):
        policy = type(
            "Policy",
            (),
            {"name": "AWS", "id": "policy-id", "reusable": True},
        )()

        class ImmediateOutput:
            def apply(self, callback):
                result = type("Result", (), {"results": [policy]})()
                return callback(result)

        self.assertEqual(
            access_application_policies(
                {"policy_name": "AWS", "policy_precedence": 2},
                ImmediateOutput(),
            ),
            [{"id": "policy-id", "precedence": 2}],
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
