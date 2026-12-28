#!/usr/bin/env python3
"""Check Radarr's public Access-protected and internal HTTPS endpoints."""

from __future__ import annotations

import os
import socket
import ssl
import sys
from urllib.error import HTTPError, URLError
from urllib.parse import urlparse
from urllib.request import Request, urlopen

PUBLIC_ENDPOINT = "https://radarr.fieldsofbears.com"
INTERNAL_ENDPOINT = "https://radarr.internal.stoneydavis.com"
CLIENT_ID_ENV = "CF_ACCESS_CLIENT_ID"
CLIENT_SECRET_ENV = "CF_ACCESS_CLIENT_SECRET"
ACCESS_LOGIN_PATH = "/cdn-cgi/access/login"
TIMEOUT_SECONDS = 10


def check_endpoint(
    url: str,
    headers: dict[str, str] | None = None,
) -> tuple[bool, str]:
    """Fetch one endpoint with standard certificate and hostname validation."""
    request = Request(url, headers=headers or {}, method="GET")
    try:
        with urlopen(
            request,
            timeout=TIMEOUT_SECONDS,
            context=ssl.create_default_context(),
        ) as response:
            status = response.status
            final_url = urlparse(response.geturl())
    except HTTPError as error:
        return False, f"HTTP {error.code}"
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

    expected_host = urlparse(url).hostname
    if final_url.hostname != expected_host:
        return (
            False,
            f"redirected to unexpected host ({final_url.hostname or 'unknown'})",
        )
    if ACCESS_LOGIN_PATH in final_url.path:
        return False, "redirected to the Cloudflare Access login page"
    if not 200 <= status < 400:
        return False, f"HTTP {status}"
    return True, f"HTTP {status}"


def check_radarr_endpoints(
    client_id: str | None,
    client_secret: str | None,
) -> list[tuple[str, bool, str]]:
    """Check public Radarr with Access headers and internal Radarr without them."""
    results: list[tuple[str, bool, str]] = []
    if client_id and client_secret:
        public_headers = {
            "CF-Access-Client-Id": client_id,
            "CF-Access-Client-Secret": client_secret,
        }
        ok, detail = check_endpoint(PUBLIC_ENDPOINT, public_headers)
    else:
        ok, detail = False, f"missing {CLIENT_ID_ENV} or {CLIENT_SECRET_ENV}"
    results.append((PUBLIC_ENDPOINT, ok, detail))

    ok, detail = check_endpoint(INTERNAL_ENDPOINT)
    results.append((INTERNAL_ENDPOINT, ok, detail))
    return results


def main() -> int:
    results = check_radarr_endpoints(
        os.environ.get(CLIENT_ID_ENV),
        os.environ.get(CLIENT_SECRET_ENV),
    )
    exit_code = 0
    for endpoint, ok, detail in results:
        label = urlparse(endpoint).hostname
        outcome = "OK" if ok else "FAIL"
        print(f"{label}: {outcome} ({detail})")
        if not ok:
            exit_code = 1
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
