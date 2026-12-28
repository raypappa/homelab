import io
import ssl
import unittest
from contextlib import redirect_stdout
from unittest.mock import patch

from scripts import check_radarr_endpoints


class Response:
    def __init__(self, url: str, status: int = 200):
        self.url = url
        self.status = status

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False

    def geturl(self):
        return self.url


class RadarrEndpointCheckTests(unittest.TestCase):
    def test_public_endpoint_uses_access_headers_but_internal_does_not(self):
        client_id = "test-client-id"
        client_secret = "test-client-secret"
        responses = [
            Response(check_radarr_endpoints.PUBLIC_ENDPOINT),
            Response(check_radarr_endpoints.INTERNAL_ENDPOINT),
        ]

        with patch(
            "scripts.check_radarr_endpoints.urlopen", side_effect=responses
        ) as mocked_urlopen:
            results = check_radarr_endpoints.check_radarr_endpoints(
                client_id, client_secret
            )

        public_request = mocked_urlopen.call_args_list[0].args[0]
        internal_request = mocked_urlopen.call_args_list[1].args[0]
        self.assertEqual(public_request.get_header("Cf-access-client-id"), client_id)
        self.assertEqual(
            public_request.get_header("Cf-access-client-secret"), client_secret
        )
        self.assertIsNone(internal_request.get_header("Cf-access-client-id"))
        self.assertIsNone(internal_request.get_header("Cf-access-client-secret"))
        self.assertTrue(all(ok for _endpoint, ok, _detail in results))

        for call in mocked_urlopen.call_args_list:
            context = call.kwargs["context"]
            self.assertEqual(context.verify_mode, ssl.CERT_REQUIRED)
            self.assertTrue(context.check_hostname)

    def test_access_login_redirect_is_reported_as_failure(self):
        response = Response("https://radarr.fieldsofbears.com/cdn-cgi/access/login/app")

        with patch("scripts.check_radarr_endpoints.urlopen", return_value=response):
            ok, detail = check_radarr_endpoints.check_endpoint(
                check_radarr_endpoints.PUBLIC_ENDPOINT,
                {"CF-Access-Client-Id": "test", "CF-Access-Client-Secret": "test"},
            )

        self.assertFalse(ok)
        self.assertIn("Cloudflare Access login", detail)

    def test_main_reports_both_endpoints_without_printing_credentials(self):
        client_id = "private-client-id"
        client_secret = "private-client-secret"
        responses = [
            Response(check_radarr_endpoints.PUBLIC_ENDPOINT),
            Response(check_radarr_endpoints.INTERNAL_ENDPOINT),
        ]
        output = io.StringIO()

        with (
            patch.dict(
                "os.environ",
                {
                    check_radarr_endpoints.CLIENT_ID_ENV: client_id,
                    check_radarr_endpoints.CLIENT_SECRET_ENV: client_secret,
                },
            ),
            patch("scripts.check_radarr_endpoints.urlopen", side_effect=responses),
            redirect_stdout(output),
        ):
            exit_code = check_radarr_endpoints.main()

        self.assertEqual(exit_code, 0)
        self.assertIn("radarr.fieldsofbears.com: OK (HTTP 200)", output.getvalue())
        self.assertIn(
            "radarr.internal.stoneydavis.com: OK (HTTP 200)", output.getvalue()
        )
        self.assertNotIn(client_id, output.getvalue())
        self.assertNotIn(client_secret, output.getvalue())


if __name__ == "__main__":
    unittest.main()
