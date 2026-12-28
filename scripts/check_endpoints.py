#!/usr/bin/env python3
"""Check named HTTPS endpoints, optionally authenticating through Cloudflare Access."""

from __future__ import annotations

import argparse
import os
import re
import socket
import ssl
import sys
from dataclasses import dataclass
from urllib.error import HTTPError, URLError
from urllib.parse import urljoin, urlsplit
from urllib.request import HTTPSHandler, HTTPRedirectHandler, Request, build_opener

DEFAULT_CLIENT_ID_ENV = "CF_ACCESS_CLIENT_ID"
DEFAULT_CLIENT_SECRET_ENV = "CF_ACCESS_CLIENT_SECRET"
ACCESS_LOGIN_PATH = "/cdn-cgi/access/login"
TIMEOUT_SECONDS = 10


@dataclass(frozen=True)
class Endpoint:
    label: str
    url: str


class NoRedirectHandler(HTTPRedirectHandler):
    """Prevent urllib from forwarding authentication headers to redirect targets."""

    def redirect_request(self, _request, _file, _code, _message, _headers, _url):
        return None


def parse_endpoint_spec(spec: str) -> Endpoint:
    """Parse LABEL=HTTPS_URL, rejecting ambiguous or credential-bearing URLs."""
    label, separator, url = spec.partition("=")
    if not separator or not label.strip() or not url.strip():
        raise argparse.ArgumentTypeError("endpoint must have the form LABEL=HTTPS_URL")
    label = label.strip()
    if re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*", label) is None:
        raise argparse.ArgumentTypeError(
            "endpoint label may contain only letters, digits, '_', '.', and '-'"
        )

    try:
        parsed = urlsplit(url)
    except ValueError as error:
        raise argparse.ArgumentTypeError("endpoint URL is invalid") from error
    if parsed.scheme != "https" or not parsed.hostname:
        raise argparse.ArgumentTypeError(
            "endpoint URL must use HTTPS and include a host"
        )
    if parsed.username is not None or parsed.password is not None:
        raise argparse.ArgumentTypeError("endpoint URL must not contain credentials")
    return Endpoint(label, url.strip())


def create_opener():
    """Create an HTTPS opener with normal certificate checks and no redirects."""
    return build_opener(
        NoRedirectHandler(),
        HTTPSHandler(context=ssl.create_default_context()),
    )


def redirect_detail(url: str, location: str | None, status: int) -> str:
    """Describe a redirect without printing its path, query, or credentials."""
    current = urlsplit(url)
    target = urlsplit(urljoin(url, location or ""))
    if target.hostname and target.hostname.endswith(".cloudflareaccess.com"):
        return f"Cloudflare Access login redirect (HTTP {status})"
    if ACCESS_LOGIN_PATH in target.path:
        return f"Cloudflare Access login redirect (HTTP {status})"

    current_origin = (current.scheme, current.hostname, current.port or 443)
    target_origin = (target.scheme, target.hostname, target.port or 443)
    if current_origin != target_origin:
        return f"redirected to a different origin (HTTP {status})"
    return f"redirected on the same origin (HTTP {status})"


def check_endpoint(
    url: str,
    headers: dict[str, str] | None = None,
) -> tuple[bool, str]:
    """Fetch one HTTPS endpoint with certificate validation and no redirects."""
    request = Request(url, headers=headers or {}, method="GET")
    try:
        with create_opener().open(request, timeout=TIMEOUT_SECONDS) as response:
            status = response.status
    except HTTPError as error:
        if 300 <= error.code < 400:
            detail = redirect_detail(url, error.headers.get("Location"), error.code)
        else:
            detail = f"HTTP {error.code}"
        error.close()
        return False, detail
    except URLError as error:
        reason = error.reason
        if isinstance(reason, ssl.SSLCertVerificationError):
            return False, "TLS certificate verification failed"
        if isinstance(reason, socket.gaierror):
            return False, "DNS resolution failed"
        if isinstance(reason, TimeoutError):
            return False, "request timed out"
        return False, f"connection failed ({type(reason).__name__})"
    except TimeoutError:
        return False, "request timed out"
    except ValueError:
        # Request construction can reject malformed header values. Do not include
        # the rejected value in the diagnostic because it may contain a secret.
        return False, "invalid request configuration"

    if not 200 <= status < 300:
        return False, f"HTTP {status}"
    return True, f"HTTP {status}"


def check_endpoints(
    endpoints: list[Endpoint],
    access_endpoint_labels: set[str],
    client_id: str | None,
    client_secret: str | None,
) -> list[tuple[str, bool, str]]:
    """Check endpoints, adding service-token headers only to selected labels."""
    results = []
    for endpoint in endpoints:
        headers = None
        if endpoint.label in access_endpoint_labels:
            if not client_id or not client_secret:
                results.append(
                    (
                        endpoint.label,
                        False,
                        "missing Access client ID or client secret",
                    )
                )
                continue
            headers = {
                "CF-Access-Client-Id": client_id,
                "CF-Access-Client-Secret": client_secret,
            }

        ok, detail = check_endpoint(endpoint.url, headers)
        results.append((endpoint.label, ok, detail))
    return results


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--endpoint",
        action="append",
        type=parse_endpoint_spec,
        required=True,
        metavar="LABEL=HTTPS_URL",
        help="HTTPS endpoint to check; repeat for each endpoint",
    )
    parser.add_argument(
        "--access-endpoint",
        action="append",
        default=[],
        metavar="LABEL",
        help="endpoint label that requires Cloudflare Access service-token headers",
    )
    parser.add_argument(
        "--client-id-env",
        default=DEFAULT_CLIENT_ID_ENV,
        metavar="ENV_NAME",
        help=f"environment variable holding the Access client ID (default: {DEFAULT_CLIENT_ID_ENV})",
    )
    parser.add_argument(
        "--client-secret-env",
        default=DEFAULT_CLIENT_SECRET_ENV,
        metavar="ENV_NAME",
        help=f"environment variable holding the Access client secret (default: {DEFAULT_CLIENT_SECRET_ENV})",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    labels = [endpoint.label for endpoint in args.endpoint]
    if len(set(labels)) != len(labels):
        parser.error("endpoint labels must be unique")

    unknown_access_labels = set(args.access_endpoint) - set(labels)
    if unknown_access_labels:
        parser.error(
            "--access-endpoint label(s) not declared with --endpoint: "
            + ", ".join(sorted(unknown_access_labels))
        )

    results = check_endpoints(
        endpoints=args.endpoint,
        access_endpoint_labels=set(args.access_endpoint),
        client_id=os.environ.get(args.client_id_env),
        client_secret=os.environ.get(args.client_secret_env),
    )
    exit_code = 0
    for label, ok, detail in results:
        outcome = "OK" if ok else "FAIL"
        print(f"{label}: {outcome} ({detail})")
        if not ok:
            exit_code = 1
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
