import io
import ssl
import unittest
from contextlib import redirect_stdout
from urllib.error import HTTPError
from unittest.mock import patch

from scripts import check_endpoints


class Response:
    def __init__(self, status: int = 200):
        self.status = status

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False


class FakeOpener:
    def __init__(self, responses):
        self.responses = iter(responses)
        self.requests = []

    def open(self, request, timeout):
        self.requests.append((request, timeout))
        response = next(self.responses)
        if isinstance(response, Exception):
            raise response
        return response


class EndpointCheckTests(unittest.TestCase):
    def test_endpoint_specs_are_generic_and_require_https_without_userinfo(self):
        endpoint = check_endpoints.parse_endpoint_spec(
            "metrics=https://monitoring.example.test/health"
        )

        self.assertEqual(endpoint.label, "metrics")
        self.assertEqual(endpoint.url, "https://monitoring.example.test/health")
        for invalid in (
            "metrics=http://monitoring.example.test/health",
            "metrics=https://user:password@monitoring.example.test/health",
            "metrics=not-a-url",
            "bad label=https://monitoring.example.test/health",
        ):
            with self.subTest(invalid=invalid):
                with self.assertRaises(check_endpoints.argparse.ArgumentTypeError):
                    check_endpoints.parse_endpoint_spec(invalid)

    def test_access_headers_are_only_used_for_selected_endpoint(self):
        client_id = "test-client-id"
        client_secret = "test-client-secret"
        opener = FakeOpener([Response(), Response()])
        endpoints = [
            check_endpoints.Endpoint("public", "https://public.example.test"),
            check_endpoints.Endpoint("internal", "https://internal.example.test"),
        ]

        with patch("scripts.check_endpoints.create_opener", return_value=opener):
            results = check_endpoints.check_endpoints(
                endpoints, {"public"}, client_id, client_secret
            )

        public_request, public_timeout = opener.requests[0]
        internal_request, internal_timeout = opener.requests[1]
        self.assertEqual(public_request.get_header("Cf-access-client-id"), client_id)
        self.assertEqual(
            public_request.get_header("Cf-access-client-secret"), client_secret
        )
        self.assertIsNone(internal_request.get_header("Cf-access-client-id"))
        self.assertIsNone(internal_request.get_header("Cf-access-client-secret"))
        self.assertEqual(public_timeout, check_endpoints.TIMEOUT_SECONDS)
        self.assertEqual(internal_timeout, check_endpoints.TIMEOUT_SECONDS)
        self.assertTrue(all(ok for _label, ok, _detail in results))

    def test_missing_credentials_fail_only_access_endpoint(self):
        opener = FakeOpener([Response()])
        endpoints = [
            check_endpoints.Endpoint("public", "https://public.example.test"),
            check_endpoints.Endpoint("internal", "https://internal.example.test"),
        ]

        with patch("scripts.check_endpoints.create_opener", return_value=opener):
            results = check_endpoints.check_endpoints(endpoints, {"public"}, None, None)

        self.assertFalse(results[0][1])
        self.assertIn("Access client ID", results[0][2])
        self.assertTrue(results[1][1])
        self.assertEqual(len(opener.requests), 1)

    def test_opener_verifies_tls_and_disables_automatic_redirects(self):
        with patch("scripts.check_endpoints.build_opener") as mocked_build_opener:
            check_endpoints.create_opener()

        handlers = mocked_build_opener.call_args.args
        redirect_handler = next(
            handler
            for handler in handlers
            if isinstance(handler, check_endpoints.NoRedirectHandler)
        )
        https_handler = next(
            handler
            for handler in handlers
            if isinstance(handler, check_endpoints.HTTPSHandler)
        )
        self.assertIsNone(
            redirect_handler.redirect_request(
                None, None, 302, "Found", {}, "https://elsewhere.test"
            )
        )
        self.assertEqual(https_handler._context.verify_mode, ssl.CERT_REQUIRED)
        self.assertTrue(https_handler._context.check_hostname)

    def test_access_login_redirect_is_reported_without_following_it(self):
        error = HTTPError(
            "https://public.example.test",
            302,
            "Found",
            {
                "Location": "https://team.cloudflareaccess.com/cdn-cgi/access/login/app?secret=value"
            },
            None,
        )
        opener = FakeOpener([error])

        with patch("scripts.check_endpoints.create_opener", return_value=opener):
            ok, detail = check_endpoints.check_endpoint(
                "https://public.example.test",
                {
                    "CF-Access-Client-Id": "private-id",
                    "CF-Access-Client-Secret": "private-secret",
                },
            )

        self.assertFalse(ok)
        self.assertIn("Cloudflare Access login", detail)
        self.assertEqual(len(opener.requests), 1)
        self.assertNotIn("secret=value", detail)
        self.assertNotIn("private-secret", detail)

    def test_cli_reports_generic_labels_without_printing_credentials(self):
        client_id = "private-client-id"
        client_secret = "private-client-secret"
        opener = FakeOpener([Response(), Response()])
        output = io.StringIO()

        with (
            patch.dict(
                "os.environ",
                {
                    check_endpoints.DEFAULT_CLIENT_ID_ENV: client_id,
                    check_endpoints.DEFAULT_CLIENT_SECRET_ENV: client_secret,
                },
            ),
            patch("scripts.check_endpoints.create_opener", return_value=opener),
            redirect_stdout(output),
        ):
            exit_code = check_endpoints.main(
                [
                    "--endpoint",
                    "external=https://radarr.example.test",
                    "--access-endpoint",
                    "external",
                    "--endpoint",
                    "internal=https://radarr.internal.test",
                ]
            )

        self.assertEqual(exit_code, 0)
        self.assertIn("external: OK (HTTP 200)", output.getvalue())
        self.assertIn("internal: OK (HTTP 200)", output.getvalue())
        self.assertNotIn(client_id, output.getvalue())
        self.assertNotIn(client_secret, output.getvalue())


if __name__ == "__main__":
    unittest.main()
