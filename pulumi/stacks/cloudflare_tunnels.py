"""Pulumi configuration for Cloudflare tunnel bundles.

Each bundle groups a tunnel with its DNS records and Access applications.
Cloudflare-managed ingress is declared only for ``config_src="cloudflare"``;
local-config ingress remains owned by the local cloudflared workload.
"""

import base64
import binascii
import json

import pulumi_cloudflare as cloudflare
import pulumi_onepassword as onepassword

import pulumi

FORGEJO_TUNNEL_CONFIG = {
    "ingresses": [
        {
            "hostname": "forgejo.fieldsofbears.com",
            "service": "https://forgejo-https.forgejo.svc.cluster.local:443",
            "origin_request": {
                "origin_server_name": "forgejo.internal.stoneydavis.com",
                "no_tls_verify": False,
            },
        },
        {"service": "http_status:404"},
    ],
}

# Add tunnels incrementally after reviewing their live source and associated
# DNS/Access objects. For source="cloudflare", preserve the complete live
# configuration, including top-level ``origin_request``. For source="local",
# omit config/config_resource_name so Pulumi never takes ownership of the
# local cloudflared ingress file. Cloudflare v6.24.0 does not model the API's
# top-level ``warp-routing`` field; Argo's observed value is disabled.
TUNNEL_BUNDLES = {
    "argocd": {
        "mode": "import",
        "tunnel_name": "faerun-argocd",
        "config_src": "cloudflare",
        "config_resource_name": "argocd-cloudflare-tunnel-config",
        "config_key": "argocd",
        "config": {
            "ingresses": [
                {
                    "hostname": "argocd.fieldsofbears.com",
                    "service": "https://argocd-server.argocd.svc.cluster.local:443",
                    "origin_request": {
                        "origin_server_name": "argocd.internal.stoneydavis.com",
                        "no_tls_verify": False,
                    },
                },
                {"service": "http_status:404"},
            ],
        },
        "observed_unsupported_config": {"warp-routing": {"enabled": False}},
        "export_credentials": True,
        "dns_records": [
            {
                "key": "argocd",
                "record_id": "3325b926b119e5ef2c01d02e88beeef9",
                "resource_name": "argocd-tunnel-dns",
                "name": "argocd.fieldsofbears.com",
            },
        ],
        "access_applications": {
            "argocd": {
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
        },
    },
    "flux": {
        "mode": "import",
        "tunnel_name": "faerun-flux",
        "config_src": "local",
        "config_key": "flux",
        "export_credentials": True,
        "dns_records": [
            {
                "key": "flux",
                "record_id": "58e81a3643b1349b07b5d96022dbac5f",
                "resource_name": "flux-tunnel-dns",
                "name": "flux.fieldsofbears.com",
            },
        ],
        "access_applications": {
            "flux": {
                "name": "flux",
                "domain": "flux.fieldsofbears.com",
                "application_id": "b802cba8-8921-4999-b2a7-3ee567d57697",
                "mode": "import",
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
        },
    },
    "home-assistant": {
        "mode": "import",
        "tunnel_name": "faerun-home-assistant",
        "config_src": "local",
        "config_key": "home-assistant",
        "export_credentials": True,
        "dns_records": [
            {
                "key": "game",
                "record_id": "1829f32e62c70dce3b6f9b37d15cc84f",
                "resource_name": "home-assistant-game-dns",
                "name": "game.fieldsofbears.com",
            },
            {
                "key": "ha-app",
                "record_id": "0439ddbea0e31e5a36cfc2a156ae6357",
                "resource_name": "home-assistant-ha-app-dns",
                "name": "ha-app.fieldsofbears.com",
            },
            {
                "key": "ha",
                "record_id": "4482d7ca2ff355d56da04f5b0c456900",
                "resource_name": "home-assistant-ha-dns",
                "name": "ha.fieldsofbears.com",
            },
            {
                "key": "ipmi-puma",
                "record_id": "64168f8885629dbd0392b2043e464181",
                "resource_name": "home-assistant-ipmi-puma-dns",
                "name": "ipmi-puma.fieldsofbears.com",
            },
            {
                "key": "neohaiven",
                "record_id": "3092d7c39c68fdcc34ac936271091d56",
                "resource_name": "home-assistant-neohaiven-dns",
                "name": "neohaiven.fieldsofbears.com",
            },
        ],
        "access_applications": {
            "game": {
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
            "ha-app": {
                "name": "ha-app",
                "domain": "ha-app.fieldsofbears.com",
                "application_id": "51409636-349e-41d0-8eef-25cfce891f17",
                "mode": "import",
                "policies": [
                    {
                        "id": "ccea0b13-8460-4f79-a2ff-925d5d8605e1",
                        "precedence": 1,
                    },
                ],
                "settings": {
                    "app_launcher_visible": True,
                    "auto_redirect_to_identity": False,
                    "enable_binding_cookie": False,
                    "http_only_cookie_attribute": True,
                    "options_preflight_bypass": False,
                    "session_duration": "24h",
                },
            },
            "ha": {
                "name": "ha",
                "domain": "ha.fieldsofbears.com",
                "application_id": "e0fa98a3-d738-4977-9e73-8b011cf3701e",
                "mode": "import",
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
            "ipmi-puma": {
                "name": "ipmi-puma",
                "domain": "ipmi-puma.fieldsofbears.com",
                "application_id": "f7701790-cb96-48cc-b851-e593044f851f",
                "mode": "import",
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
            "neohaiven": {
                "name": "neohaiven",
                "domain": "neohaiven.fieldsofbears.com",
                "application_id": "9be44f8c-a855-47dc-a594-f804de53c7a4",
                "mode": "import",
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
        },
    },
    "homepage": {
        "mode": "import",
        "tunnel_name": "faerun-homepage",
        "config_src": "local",
        "config_key": "homepage",
        "export_credentials": True,
        "dns_records": [
            {
                "key": "apex",
                "record_id": "8f74778c9d11341f9efc1fbd484b09d7",
                "resource_name": "homepage-tunnel-dns",
                "name": "fieldsofbears.com",
            },
        ],
        "access_applications": {
            "homepage": {
                "name": "homepage",
                "domain": "fieldsofbears.com",
                "application_id": "124784e5-d1b7-4607-89d0-a4b951067431",
                "mode": "import",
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
                    "custom_deny_message": "Please contact the administrator for access",
                    "http_only_cookie_attribute": False,
                    "options_preflight_bypass": False,
                    "session_duration": "730h",
                },
            },
        },
    },
    "immich": {
        "mode": "import",
        "tunnel_name": "faerun-immich",
        "config_src": "local",
        "config_key": "immich",
        "export_credentials": True,
        "dns_records": [
            {
                "key": "immich-app",
                "record_id": "cfec42f86dc9959a8ed7f5cf2f94669c",
                "resource_name": "immich-app-tunnel-dns",
                "name": "immich-app.fieldsofbears.com",
            },
            {
                "key": "immich",
                "record_id": "e057f9d47f179eb3f2022a1b35532904",
                "resource_name": "immich-tunnel-dns",
                "name": "immich.fieldsofbears.com",
            },
        ],
        "access_applications": {
            "immich-app": {
                "name": "immich-app",
                "domain": "immich-app.fieldsofbears.com",
                "application_id": "885c054d-c0c4-427a-9943-733379787a66",
                "mode": "import",
                "policies": [
                    {
                        "id": "ccea0b13-8460-4f79-a2ff-925d5d8605e1",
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
            "immich": {
                "name": "immich",
                "domain": "immich.fieldsofbears.com",
                "application_id": "a52660bc-7781-46a8-ad2b-f35bb475a5dc",
                "mode": "import",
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
        },
    },
    "it-tools": {
        "mode": "import",
        "tunnel_name": "faerun-it-tools",
        "config_src": "local",
        "config_key": "it-tools",
        "export_credentials": True,
        "dns_records": [
            {
                "key": "it-tools",
                "record_id": "5f0f768adf3cccb56ac853e958f4c11c",
                "resource_name": "it-tools-tunnel-dns",
                "name": "it-tools.fieldsofbears.com",
            },
        ],
        "access_applications": {
            "it-tools": {
                "name": "it-tools",
                "domain": "it-tools.fieldsofbears.com",
                "application_id": "a5c5a2ce-ed36-4e18-a23a-dd8abf43208c",
                "mode": "import",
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
        },
    },
    "jellyfin": {
        "mode": "import",
        "tunnel_name": "faerun-jellyfin",
        "config_src": "local",
        "config_key": "jellyfin",
        "export_credentials": True,
        "dns_records": [
            {
                "key": "jellyfin",
                "record_id": "3c21a09e86dcb011922a778f69a292c3",
                "resource_name": "jellyfin-tunnel-dns",
                "name": "jellyfin.fieldsofbears.com",
            },
        ],
        "access_applications": {
            "jellyfin": {
                "name": "jellyfin",
                "domain": "jellyfin.fieldsofbears.com",
                "application_id": "26ef5433-b90b-4b75-a1a8-aa920ce823db",
                "mode": "import",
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
        },
    },
    "joplin": {
        "mode": "import",
        "tunnel_name": "faerun-joplin",
        "config_src": "local",
        "config_key": "joplin",
        "export_credentials": True,
        "dns_records": [
            {
                "key": "joplin",
                "record_id": "396585b68b279a681fe499454a65af62",
                "resource_name": "joplin-tunnel-dns",
                "name": "joplin.fieldsofbears.com",
            },
        ],
        "access_applications": {
            "joplin": {
                "name": "joplin",
                "domain": "joplin.fieldsofbears.com",
                "application_id": "f0f9f6d9-fe6c-4845-a896-47a44a072146",
                "mode": "import",
                "policies": [
                    {
                        "id": "ccea0b13-8460-4f79-a2ff-925d5d8605e1",
                        "precedence": 1,
                    },
                    {
                        "id": "dc6c17eb-c1a4-4315-be0d-7ae83c720bf5",
                        "precedence": 2,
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
        },
    },
    "leantime": {
        "mode": "import",
        "tunnel_name": "faerun-leantime",
        "config_src": "local",
        "config_key": "leantime",
        "export_credentials": True,
        "dns_records": [
            {
                "key": "lt",
                "record_id": "c1890a37d7125d5285d1234406f34f04",
                "resource_name": "leantime-tunnel-dns",
                "name": "lt.fieldsofbears.com",
            },
        ],
        "access_applications": {
            "leantime": {
                "name": "leantime",
                "domain": "lt.fieldsofbears.com",
                "application_id": "f1de9f73-0470-431b-a88b-7e78ceb77981",
                "mode": "import",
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
                    "http_only_cookie_attribute": True,
                    "options_preflight_bypass": False,
                    "session_duration": "24h",
                },
            },
        },
    },
    "monitoring": {
        "mode": "import",
        "tunnel_name": "faerun-monitoring",
        "config_src": "local",
        "config_key": "monitoring",
        "export_credentials": True,
        "dns_records": [
            {
                "key": "grafana",
                "record_id": "944eb71768fb5c086380ca0467025c88",
                "resource_name": "monitoring-grafana-dns",
                "name": "grafana.fieldsofbears.com",
            },
            {
                "key": "prometheus",
                "record_id": "3ad1e0a77794d0792ca155601a2f4a62",
                "resource_name": "monitoring-prometheus-dns",
                "name": "prometheus.fieldsofbears.com",
            },
        ],
        "access_applications": {
            "grafana": {
                "name": "grafana",
                "domain": "grafana.fieldsofbears.com",
                "application_id": "669cb3c9-b186-4930-a414-7aa4b065a652",
                "mode": "import",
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
            "prometheus": {
                "name": "prometheus",
                "domain": "prometheus.fieldsofbears.com",
                "application_id": "0be566e7-64c9-4a3c-bf8f-37c0668bca7f",
                "mode": "import",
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
        },
    },
    "ollama": {
        "mode": "import",
        "tunnel_name": "faerun-ollama",
        "config_src": "local",
        "config_key": "ollama",
        "export_credentials": True,
        "dns_records": [
            {
                "key": "ai",
                "record_id": "fe20f5bfef0a01a986b9bc5ef9b00f03",
                "resource_name": "ollama-tunnel-dns",
                "name": "ai.fieldsofbears.com",
            },
        ],
        "access_applications": {
            "ai": {
                "name": "ai",
                "domain": "ai.fieldsofbears.com",
                "application_id": "d1fb44ae-6cae-47de-b5f2-48e01531cd35",
                "mode": "import",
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
        },
    },
    "plex": {
        "mode": "import",
        "tunnel_name": "faerun-plex",
        "config_src": "local",
        "config_key": "plex",
        "export_credentials": True,
        "dns_records": [
            {
                "key": "potato",
                "record_id": "e67a42217527bc4a0a631be87626669f",
                "resource_name": "plex-tunnel-dns",
                "name": "potato.fieldsofbears.com",
            },
        ],
        "access_applications": {
            "potato": {
                "name": "potato",
                "domain": "potato.fieldsofbears.com",
                "application_id": "4130656b-ce54-49a9-a27e-8616ebf5114d",
                "mode": "import",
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
                    "http_only_cookie_attribute": True,
                    "options_preflight_bypass": False,
                    "session_duration": "24h",
                },
            },
        },
    },
    "prowlarr": {
        "mode": "import",
        "tunnel_name": "faerun-prowlarr",
        "config_src": "local",
        "config_key": "prowlarr",
        "export_credentials": True,
        "dns_records": [
            {
                "key": "prowlarr",
                "record_id": "78cf4383d3377a0ac330074e92c0a7dd",
                "resource_name": "prowlarr-tunnel-dns",
                "name": "prowlarr.fieldsofbears.com",
            },
        ],
        "access_applications": {
            "prowlarr": {
                "name": "prowlarr",
                "domain": "prowlarr.fieldsofbears.com",
                "application_id": "4436c64d-9ca3-4ef2-9de9-0cbabc7be336",
                "mode": "import",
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
        },
    },
    "radarr": {
        "mode": "import",
        "tunnel_name": "faerun-radarr",
        "config_src": "local",
        "config_key": "radarr",
        "export_credentials": True,
        "dns_records": [
            {
                "key": "radarr",
                "record_id": "dd4ecfa2760d42775607c261f379a8b8",
                "resource_name": "radarr-tunnel-dns",
                "name": "radarr.fieldsofbears.com",
            },
        ],
        "access_applications": {
            "radarr": {
                "name": "radarr",
                "domain": "radarr.fieldsofbears.com",
                "application_id": "61ee5359-6525-4ebd-9f5c-6fc25884ebd7",
                "mode": "import",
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
        },
    },
    "readarr": {
        "mode": "import",
        "tunnel_name": "faerun-readarr",
        "config_src": "local",
        "config_key": "readarr",
        "export_credentials": True,
        "dns_records": [
            {
                "key": "readarr",
                "record_id": "08abe9c274ca5a751cc06704ceefac6d",
                "resource_name": "readarr-tunnel-dns",
                "name": "readarr.fieldsofbears.com",
            },
        ],
        "access_applications": {
            "readarr": {
                "name": "readarr",
                "domain": "readarr.fieldsofbears.com",
                "application_id": "4e7c3be2-8317-436f-9824-d1a92d7d0374",
                "mode": "import",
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
        },
    },
    "rook-ceph": {
        "mode": "import",
        "tunnel_name": "faerun-rook-ceph",
        "config_src": "local",
        "config_key": "rook-ceph",
        "export_credentials": True,
        "dns_records": [
            {
                "key": "rook",
                "record_id": "5706c8a24628bfa2838812874afabcd4",
                "resource_name": "rook-ceph-tunnel-dns",
                "name": "rook.fieldsofbears.com",
            },
        ],
        "access_applications": {
            "rook": {
                "name": "rook",
                "domain": "rook.fieldsofbears.com",
                "application_id": "b8fa2a21-ea1d-4b41-b063-d8117abebbba",
                "mode": "import",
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
        },
    },
    "rtorrent": {
        "mode": "import",
        "tunnel_name": "faerun-rtorrent",
        "config_src": "local",
        "config_key": "rtorrent",
        "export_credentials": True,
        "dns_records": [
            {
                "key": "flood",
                "record_id": "05c22baa94973c961da4ebf7f06f997d",
                "resource_name": "rtorrent-tunnel-dns",
                "name": "flood.fieldsofbears.com",
            },
        ],
        "access_applications": {
            "flood": {
                "name": "flood",
                "domain": "flood.fieldsofbears.com",
                "application_id": "319dbb7b-b3c8-4ed4-9eb0-1ff0feed37b4",
                "mode": "import",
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
        },
    },
    "sonarr": {
        "mode": "import",
        "tunnel_name": "faerun-sonarr",
        "config_src": "local",
        "config_key": "sonarr",
        "export_credentials": True,
        "dns_records": [
            {
                "key": "sonarr",
                "record_id": "da0f9482f360dc11a557e13dd3e83da2",
                "resource_name": "sonarr-tunnel-dns",
                "name": "sonarr.fieldsofbears.com",
            },
        ],
        "access_applications": {
            "sonarr": {
                "name": "sonarr",
                "domain": "sonarr.fieldsofbears.com",
                "application_id": "3aaa3a83-2c12-419f-8591-147511c546b7",
                "mode": "import",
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
        },
    },
    "spotizerr": {
        "mode": "import",
        "tunnel_name": "faerun-spotizerr",
        "config_src": "local",
        "config_key": "spotizerr",
        "export_credentials": True,
        "dns_records": [
            {
                "key": "spotizerr",
                "record_id": "ac05255fdd21f71b7ade573a0361da1e",
                "resource_name": "spotizerr-tunnel-dns",
                "name": "spotizerr.fieldsofbears.com",
            },
        ],
        "access_applications": {
            "spotizerr": {
                "name": "spotizerr",
                "domain": "spotizerr.fieldsofbears.com",
                "application_id": "8ba67ef8-a4f3-480b-b53a-f1cb960ab1a5",
                "mode": "import",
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
        },
    },
    "stirling-pdf": {
        "mode": "import",
        "tunnel_name": "faerun-stirling-pdf",
        "config_src": "local",
        "config_key": "stirling-pdf",
        "export_credentials": True,
        "dns_records": [
            {
                "key": "stirling",
                "record_id": "454f1f1917526bc98481789e5063520c",
                "resource_name": "stirling-pdf-tunnel-dns",
                "name": "stirling.fieldsofbears.com",
            },
        ],
        "access_applications": {
            "stirling": {
                "name": "stirling",
                "domain": "stirling.fieldsofbears.com",
                "application_id": "46d96ffb-419a-49fa-b50c-c3d18208285c",
                "mode": "import",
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
        },
    },
    "timetagger": {
        "mode": "import",
        "tunnel_name": "faerun-timetagger",
        "config_src": "local",
        "config_key": "timetagger",
        "export_credentials": True,
        "dns_records": [
            {
                "key": "timetagger",
                "record_id": "79f536c268d73b2b827403fb051945b2",
                "resource_name": "timetagger-tunnel-dns",
                "name": "timetagger.fieldsofbears.com",
            },
        ],
        "access_applications": {
            "timetagger": {
                "name": "timetagger",
                "domain": "timetagger.fieldsofbears.com",
                "application_id": "ec399384-5a30-435e-b180-5fb06f013f6d",
                "mode": "import",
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
                    "http_only_cookie_attribute": True,
                    "options_preflight_bypass": False,
                    "session_duration": "168h",
                },
            },
        },
    },
    "whisparr": {
        "mode": "import",
        "tunnel_name": "faerun-whisparr",
        "config_src": "local",
        "config_key": "whisparr",
        "export_credentials": True,
        "dns_records": [
            {
                "key": "whisparr",
                "record_id": "6cc2bfa152f3fbeb96fee1459e9b8cec",
                "resource_name": "whisparr-tunnel-dns",
                "name": "whisparr.fieldsofbears.com",
            },
        ],
        "access_applications": {
            "whisparr": {
                "name": "whisparr",
                "domain": "whisparr.fieldsofbears.com",
                "application_id": "446eb73f-2888-490d-81f4-5872db94d0e7",
                "mode": "import",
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
        },
    },
    "forgejo": {
        "mode": "create",
        "tunnel_name": "faerun-forgejo",
        "config_src": "cloudflare",
        "config_resource_name": "faerun-forgejo-tunnel-config",
        "config": FORGEJO_TUNNEL_CONFIG,
        "export_credentials": True,
        "dns_records": [
            {
                "key": "tunnel",
                "resource_name": "forgejo-tunnel-dns",
                "name": "forgejo.fieldsofbears.com",
            },
        ],
        "access_applications": {
            "forgejo": {
                "name": "Forgejo",
                "domain": "forgejo.fieldsofbears.com",
                "policy_name": "AWS",
            },
        },
    },
}

# Access applications that are not currently attached to an imported tunnel
# bundle remain explicit here. Cleanup PRs temporarily import them here before
# removing their entries so Pulumi can safely delete the live apps.
ACCESS_ONLY_APPLICATIONS = {
    "jetkvm-60242af755b85fa0": {
        "name": "jetkvm-60242af755b85fa0",
        "domain": "jetkvm-60242af755b85fa0.fieldsofbears.com",
        "application_id": "8116504b-aa8a-438e-ba4a-d696a52e282e",
        "mode": "import",
        "policies": [
            {"id": "dc6c17eb-c1a4-4315-be0d-7ae83c720bf5", "precedence": 1},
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
    "jetkvm-771b826edb960f44": {
        "name": "jetkvm-771b826edb960f44",
        "domain": "jetkvm-771b826edb960f44.fieldsofbears.com",
        "application_id": "dc6e2f14-318e-427a-9e23-29176da3ee53",
        "mode": "import",
        "policies": [
            {"id": "dc6c17eb-c1a4-4315-be0d-7ae83c720bf5", "precedence": 1},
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
    "jetkvm-b0906a8dbdf332e2": {
        "name": "jetkvm-b0906a8dbdf332e2",
        "domain": "jetkvm-b0906a8dbdf332e2.fieldsofbears.com",
        "application_id": "9700f92f-da65-4a2f-b199-2065cc549c82",
        "mode": "import",
        "policies": [
            {"id": "dc6c17eb-c1a4-4315-be0d-7ae83c720bf5", "precedence": 1},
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
    "mimir": {
        "name": "mimir",
        "domain": "mimir.fieldsofbears.com",
        "application_id": "67f48312-462f-4fca-b376-5faff7b3bb60",
        "mode": "import",
        "policies": [
            {"id": "dc6c17eb-c1a4-4315-be0d-7ae83c720bf5", "precedence": 1},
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
    "wings": {
        "name": "wings",
        "domain": "wings.game.fieldsofbears.com",
        "application_id": "3f5926be-c4b1-483d-9720-d41dbd922ba0",
        "mode": "import",
        "policies": [
            {"id": "dc6c17eb-c1a4-4315-be0d-7ae83c720bf5", "precedence": 1},
        ],
        "settings": {
            "app_launcher_visible": True,
            "auto_redirect_to_identity": False,
            "enable_binding_cookie": False,
            "http_only_cookie_attribute": True,
            "options_preflight_bypass": False,
            "session_duration": "24h",
        },
    },
}

# Temporary import-only DNS resources for records that are being retired and
# do not belong to an active tunnel bundle. They are removed in a later PR.
DNS_ONLY_RECORDS = [
    {
        "key": "jetkvm-60242af755b85fa0",
        "record_id": "4eb8fe99af04214b8d6b65cd67f25c77",
        "resource_name": "jetkvm-60242af755b85fa0-dns",
        "name": "jetkvm-60242af755b85fa0.fieldsofbears.com",
        "type": "CNAME",
        "content": "28dcbc89-4e40-45ef-9f63-bcee620d1fa7.cfargotunnel.com",
        "ttl": 1,
        "proxied": True,
    },
    {
        "key": "jetkvm-771b826edb960f44",
        "record_id": "c663ecf9076d039c15f9eeacc041404f",
        "resource_name": "jetkvm-771b826edb960f44-dns",
        "name": "jetkvm-771b826edb960f44.fieldsofbears.com",
        "type": "CNAME",
        "content": "28dcbc89-4e40-45ef-9f63-bcee620d1fa7.cfargotunnel.com",
        "ttl": 1,
        "proxied": True,
    },
    {
        "key": "jetkvm-b0906a8dbdf332e2",
        "record_id": "ab06a6094c5d899bdff940351f3e795a",
        "resource_name": "jetkvm-b0906a8dbdf332e2-dns",
        "name": "jetkvm-b0906a8dbdf332e2.fieldsofbears.com",
        "type": "CNAME",
        "content": "28dcbc89-4e40-45ef-9f63-bcee620d1fa7.cfargotunnel.com",
        "ttl": 1,
        "proxied": True,
    },
    {
        "key": "jkvm-60242af755b85fa0",
        "record_id": "3b61e952e856800c8c68d5947566cd3e",
        "resource_name": "jkvm-60242af755b85fa0-dns",
        "name": "jkvm-60242af755b85fa0.fieldsofbears.com",
        "type": "CNAME",
        "content": "4e24bd21-5c13-4397-9362-9c42e445fe64.cfargotunnel.com",
        "ttl": 1,
        "proxied": True,
    },
]


def validate_tunnel_config(tunnel_name: str, config: dict) -> None:
    """Reject incomplete tunnel configs before registering them with Pulumi."""
    ingresses = config.get("ingresses")
    if not isinstance(ingresses, list) or not ingresses:
        raise ValueError(f"Tunnel {tunnel_name!r} must have ingress rules")

    for ingress in ingresses[:-1]:
        if (
            not isinstance(ingress, dict)
            or not ingress.get("service")
            or not (ingress.get("hostname") or ingress.get("path"))
        ):
            raise ValueError(
                f"Tunnel {tunnel_name!r} has a non-catch-all rule without "
                "a hostname or path and service"
            )

    if ingresses[-1] != {"service": "http_status:404"}:
        raise ValueError(
            f"Tunnel {tunnel_name!r} must end with an http_status:404 catch-all"
        )


def validate_tunnel_spec(tunnel_name: str, tunnel_spec: dict) -> None:
    """Validate source-specific ownership before registering Pulumi resources."""
    config_src = tunnel_spec.get("config_src")
    if config_src not in ("local", "cloudflare"):
        raise ValueError(
            f"Tunnel {tunnel_name!r} must declare config_src as 'local' or 'cloudflare'"
        )

    if config_src == "cloudflare":
        if not tunnel_spec.get("config_resource_name"):
            raise ValueError(
                f"Cloudflare-managed tunnel {tunnel_name!r} requires a config resource name"
            )
        validate_tunnel_config(tunnel_name, tunnel_spec.get("config", {}))
    elif tunnel_spec.get("config") or tunnel_spec.get("config_resource_name"):
        raise ValueError(
            f"Local-config tunnel {tunnel_name!r} must not declare a Cloudflare tunnel config"
        )


def tunnel_identifiers(tunnel_name: str, config: dict) -> tuple[str, str | None]:
    """Read account and optional import tunnel IDs from stack config."""
    account_id = config["accountId"]
    tunnel_id = config.get(tunnel_name, {}).get("tunnelId")
    return account_id, tunnel_id


def tunnel_credentials_json_from_token(token: str) -> str:
    """Convert a Cloudflare tunnel token into cloudflared credentials JSON."""
    padded_token = token + "=" * (-len(token) % 4)
    try:
        token_data = json.loads(
            base64.b64decode(padded_token, altchars=b"-_", validate=True)
        )
    except (binascii.Error, json.JSONDecodeError, UnicodeDecodeError) as error:
        raise ValueError("Cloudflare returned an invalid tunnel token") from error

    if not isinstance(token_data, dict) or not all(
        isinstance(token_data.get(key), str) and token_data[key]
        for key in ("a", "t", "s")
    ):
        raise ValueError("Cloudflare tunnel token is missing credential fields")

    return json.dumps(
        {
            "AccountTag": token_data["a"],
            "TunnelID": token_data["t"],
            "TunnelSecret": token_data["s"],
        },
        separators=(",", ":"),
    )


def access_policy_id_by_name(policies: list, policy_name: str) -> str:
    """Resolve one existing reusable Access policy by its exact name."""
    matches = [policy for policy in policies if policy.name == policy_name]
    if len(matches) != 1:
        raise ValueError(
            f"Expected exactly one reusable Cloudflare Access policy "
            f"named {policy_name!r}; found {len(matches)}"
        )
    if not matches[0].reusable:
        raise ValueError(f"Cloudflare Access policy {policy_name!r} is not reusable")
    return matches[0].id


def access_application_import_id(
    account_id: str,
    application_name: str,
    application_spec: dict,
    stack_config: dict,
) -> str | None:
    """Return the provider import ID for an existing Access application."""
    if application_spec.get("mode") != "import":
        return None
    config_key = application_spec.get("config_key", application_name)
    app_id = application_spec.get("application_id") or stack_config.get(
        config_key, {}
    ).get("accessApplicationId")
    if not app_id:
        raise ValueError(
            f"Access application {application_name!r} requires an ID in "
            f"cloudflare_tunnels.{config_key}.accessApplicationId"
        )
    return f"accounts/{account_id}/{app_id}"


def access_application_policies(
    access_config: dict, policies: pulumi.Output
) -> list | pulumi.Output:
    """Use exact live policy IDs when supplied, otherwise resolve a named reusable policy."""
    if "policies" in access_config:
        return access_config["policies"]

    policy_name = access_config["policy_name"]
    policy_id = policies.apply(
        lambda result: access_policy_id_by_name(result.results, policy_name)
    )
    return [{"id": policy_id, "precedence": access_config.get("policy_precedence", 1)}]


def dns_record_import_id(zone_id: str, dns_record: dict) -> str | None:
    """Return the Cloudflare import ID when a DNS record already exists."""
    record_id = dns_record.get("record_id")
    return f"{zone_id}/{record_id}" if record_id else None


def standalone_dns_record_args(zone_id: str, dns_record: dict) -> dict:
    """Return preserved inputs for a DNS record not attached to a tunnel bundle."""
    return {
        "zone_id": zone_id,
        "name": dns_record["name"],
        "type": dns_record["type"],
        "content": dns_record["content"],
        "ttl": dns_record["ttl"],
        "proxied": dns_record["proxied"],
    }


def tunnel_dns_record_args(
    tunnel_name: str,
    zone_id: str,
    tunnel_target: pulumi.Input[str],
    dns_record: dict | None = None,
) -> dict:
    """Build a proxied CNAME record for one route in a tunnel bundle."""
    if dns_record is None:
        records = TUNNEL_BUNDLES[tunnel_name].get("dns_records", [])
        if len(records) != 1:
            raise ValueError(
                f"Tunnel {tunnel_name!r} requires an explicit DNS record when it has "
                "zero or multiple DNS records"
            )
        dns_record = records[0]
    if not dns_record:
        raise ValueError(f"Tunnel {tunnel_name!r} has no managed DNS record")
    return {
        "zone_id": zone_id,
        "name": dns_record["name"],
        "type": "CNAME",
        "content": tunnel_target,
        "ttl": 1,
        "proxied": True,
    }


def tunnel_dns_target(tunnel_id: str) -> str:
    """Return the Cloudflare Tunnel hostname used as a proxied CNAME target."""
    return f"{tunnel_id}.cfargotunnel.com"


def tunnel_credentials_item_args(
    title: str,
    vault: pulumi.Input[str],
    credentials: pulumi.Input[str],
) -> dict:
    """Build Secure Note fields; callers must pass the credentials as a secret."""
    return {
        "category": "secure_note",
        "title": title,
        "vault": vault,
        "sections": [
            {
                "label": "credentials",
                "fields": [
                    {
                        "label": "json",
                        "type": "CONCEALED",
                        "value": credentials,
                    }
                ],
            }
        ],
    }


class CloudFlareTunnel(pulumi.ComponentResource):
    """Import or create a tunnel, optional remote config, and credentials note."""

    tunnel_id: pulumi.Output
    credentials_item_uuid: pulumi.Output | None

    def __init__(
        self,
        name: str,
        account_id: pulumi.Input[str],
        tunnel_spec: dict,
        imported_tunnel_id: pulumi.Input[str] | None = None,
        credentials_vault: str = "Homelab",
        opts: pulumi.ResourceOptions = None,
    ) -> None:
        opts = pulumi.ResourceOptions.merge(
            opts,
            pulumi.ResourceOptions(
                aliases=[pulumi.Alias(parent=pulumi.ROOT_STACK_RESOURCE)]
            ),
        )
        super().__init__("faerun:cloudflare:CloudflareTunnel", name, {}, opts)
        tunnel_name = tunnel_spec["tunnel_name"]
        config_src = tunnel_spec["config_src"]
        mode = tunnel_spec["mode"]
        if mode not in {"create", "import"}:
            raise ValueError(f"Tunnel {name!r} has unsupported mode {mode!r}")
        if mode == "import" and not imported_tunnel_id:
            raise ValueError(f"Tunnel {name!r} requires an imported tunnel ID")
        validate_tunnel_spec(name, tunnel_spec)

        # These resources were originally registered at the stack root. Keep
        # their old URNs so this component refactor adopts existing state.
        previous_component_urn = pulumi.create_urn(
            name,
            "faerun:cloudflare:CloudflareTunnel",
            parent=pulumi.ROOT_STACK_RESOURCE,
        )
        child_aliases = [
            pulumi.Alias(parent=previous_component_urn),
            pulumi.Alias(parent=pulumi.ROOT_STACK_RESOURCE),
        ]
        tunnel_opts = pulumi.ResourceOptions(parent=self, aliases=child_aliases)
        if mode == "import":
            import_id = f"{account_id}/{imported_tunnel_id}"
            tunnel_opts = pulumi.ResourceOptions(
                parent=self,
                aliases=child_aliases,
                import_=import_id,
            )

        tunnel_resource = cloudflare.ZeroTrustTunnelCloudflared(
            f"{tunnel_name}-tunnel",
            account_id=account_id,
            name=tunnel_name,
            config_src=config_src,
            opts=tunnel_opts,
        )
        if config_src == "cloudflare":
            config_opts = pulumi.ResourceOptions(parent=self, aliases=child_aliases)
            if mode == "import":
                config_opts = pulumi.ResourceOptions(
                    parent=self,
                    aliases=child_aliases,
                    import_=import_id,
                )
            cloudflare.ZeroTrustTunnelCloudflaredConfig(
                tunnel_spec["config_resource_name"],
                account_id=account_id,
                tunnel_id=tunnel_resource.id,
                source="cloudflare",
                config=tunnel_spec["config"],
                opts=config_opts,
            )

        self.tunnel_id = tunnel_resource.id
        self.credentials_item_uuid = None
        if tunnel_spec.get("export_credentials", False):
            tunnel_token = cloudflare.get_zero_trust_tunnel_cloudflared_token_output(
                account_id=account_id,
                tunnel_id=tunnel_resource.id,
            )
            credentials = tunnel_token.apply(
                lambda value: tunnel_credentials_json_from_token(value.token)
            )
            previous_component_urn = pulumi.create_urn(
                name,
                "faerun:cloudflare:CloudflareTunnel",
                parent=pulumi.ROOT_STACK_RESOURCE,
            )
            credentials_item = onepassword.Item(
                f"{name}-tunnel-credentials",
                **tunnel_credentials_item_args(
                    title=f"{name}-tunnel",
                    vault=onepassword.get_vault_output(name=credentials_vault).uuid,
                    credentials=pulumi.Output.secret(credentials),
                ),
                opts=pulumi.ResourceOptions(
                    parent=self,
                    aliases=[
                        pulumi.Alias(parent=previous_component_urn),
                        pulumi.Alias(parent=pulumi.ROOT_STACK_RESOURCE),
                    ],
                ),
            )
            self.credentials_item_uuid = credentials_item.uuid

        self.register_outputs(
            {
                "tunnel_id": self.tunnel_id,
                "credentials_item_uuid": self.credentials_item_uuid,
            }
        )


class CloudflareTunnels(pulumi.ComponentResource):
    """Import tunnel bundles and register their DNS and Access resources."""

    def __init__(
        self,
        name: str,
        credentials_vault: str = "Homelab",
        opts: pulumi.ResourceOptions = None,
    ) -> None:
        super().__init__("faerun:cloudflare:CloudflareTunnels", name, {}, opts)
        stack_config = pulumi.Config().require_object("cloudflare_tunnels")
        account_id = stack_config["accountId"]
        zone_id = stack_config.get("zoneId")
        self.tunnels: dict[str, CloudFlareTunnel] = {}
        self.access_applications: dict[str, cloudflare.ZeroTrustAccessApplication] = {}
        self.dns_records: dict[str, cloudflare.DnsRecord] = {}

        for tunnel_name, tunnel_config in TUNNEL_BUNDLES.items():
            _, imported_tunnel_id = tunnel_identifiers(
                tunnel_config.get("config_key", tunnel_name),
                stack_config,
            )
            tunnel = CloudFlareTunnel(
                tunnel_name,
                account_id=account_id,
                tunnel_spec=tunnel_config,
                imported_tunnel_id=imported_tunnel_id,
                credentials_vault=credentials_vault,
                opts=pulumi.ResourceOptions(parent=self),
            )
            self.tunnels[tunnel_name] = tunnel

            dns_records = tunnel_config.get("dns_records", [])
            if dns_records:
                if not zone_id:
                    raise ValueError(
                        "cloudflare_tunnels.zoneId is required for managed DNS records"
                    )
                for index, dns_record in enumerate(dns_records):
                    resource_name = dns_record.get("resource_name") or (
                        f"{tunnel_name}-{dns_record.get('key', index + 1)}-dns"
                    )
                    record_key = (
                        tunnel_name
                        if len(dns_records) == 1
                        else f"{tunnel_name}:{dns_record.get('key', index)}"
                    )
                    record_opts = pulumi.ResourceOptions(parent=self)
                    import_id = dns_record_import_id(zone_id, dns_record)
                    if import_id:
                        record_opts = pulumi.ResourceOptions(
                            parent=self,
                            import_=import_id,
                        )
                    self.dns_records[record_key] = cloudflare.DnsRecord(
                        resource_name,
                        **tunnel_dns_record_args(
                            tunnel_name,
                            zone_id,
                            tunnel.tunnel_id.apply(tunnel_dns_target),
                            dns_record,
                        ),
                        opts=record_opts,
                    )

        if DNS_ONLY_RECORDS and not zone_id:
            raise ValueError("cloudflare_tunnels.zoneId is required for DNS records")
        for dns_record in DNS_ONLY_RECORDS:
            import_id = dns_record_import_id(zone_id, dns_record)
            if not import_id:
                raise ValueError(
                    f"DNS-only record {dns_record['name']!r} requires an import ID"
                )
            self.dns_records[f"dns-only:{dns_record['key']}"] = cloudflare.DnsRecord(
                dns_record["resource_name"],
                **standalone_dns_record_args(zone_id, dns_record),
                opts=pulumi.ResourceOptions(parent=self, import_=import_id),
            )

        policies = cloudflare.get_zero_trust_access_policies_output(
            account_id=account_id,
        )

        def register_access_application(
            application_name: str, access_config: dict
        ) -> None:
            access_opts = pulumi.ResourceOptions(
                parent=self,
                aliases=[
                    pulumi.Alias(parent=pulumi.ROOT_STACK_RESOURCE),
                ],
            )
            import_id = access_application_import_id(
                account_id,
                application_name,
                access_config,
                stack_config,
            )
            if import_id:
                access_opts = pulumi.ResourceOptions(
                    parent=self,
                    aliases=[
                        pulumi.Alias(parent=pulumi.ROOT_STACK_RESOURCE),
                    ],
                    import_=import_id,
                )
            application = cloudflare.ZeroTrustAccessApplication(
                f"{application_name}-access-application",
                account_id=account_id,
                name=access_config["name"],
                type="self_hosted",
                domain=access_config["domain"],
                destinations=[
                    {
                        "type": "public",
                        "uri": access_config["domain"],
                    }
                ],
                policies=access_application_policies(access_config, policies),
                **access_config.get("settings", {}),
                opts=access_opts,
            )
            self.access_applications[application_name] = application

        for tunnel_config in TUNNEL_BUNDLES.values():
            for application_name, access_config in tunnel_config.get(
                "access_applications", {}
            ).items():
                register_access_application(application_name, access_config)

        for application_name, access_config in ACCESS_ONLY_APPLICATIONS.items():
            register_access_application(application_name, access_config)

        self.register_outputs(
            {
                "tunnels": {
                    tunnel_name: {
                        "tunnel_id": tunnel.tunnel_id,
                        "credentials_item_uuid": tunnel.credentials_item_uuid,
                    }
                    for tunnel_name, tunnel in self.tunnels.items()
                },
                "access_applications": {
                    tunnel_name: application.id
                    for tunnel_name, application in self.access_applications.items()
                },
                "dns_records": {
                    record_name: record.id
                    for record_name, record in self.dns_records.items()
                },
            }
        )

        for tunnel_name, tunnel in self.tunnels.items():
            pulumi.export(f"{tunnel_name}_tunnel_id", tunnel.tunnel_id)
            if tunnel.credentials_item_uuid is not None:
                pulumi.export(
                    f"{tunnel_name}_tunnel_credentials_item_uuid",
                    tunnel.credentials_item_uuid,
                )
        for tunnel_name, application in self.access_applications.items():
            pulumi.export(f"{tunnel_name}_access_application_id", application.id)
        for record_name, record in self.dns_records.items():
            tunnel_name, separator, dns_key = record_name.partition(":")
            export_name = f"{tunnel_name}_{dns_key}" if separator else tunnel_name
            pulumi.export(f"{export_name}_dns_record_id", record.id)
