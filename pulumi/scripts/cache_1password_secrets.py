#!/usr/bin/env python3
"""Copy selected 1Password fields into Pulumi ESC as encrypted static secrets.

Run this explicitly when bootstrapping the ESC environment and after rotating
one of the source values. Secret bytes are passed from ``op read`` to
``pulumi env set --secret`` over stdin; they are never placed in argv or files.
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
from collections.abc import Callable, Sequence

SECRET_REFERENCES = {
    "cloudflare_account_id": "op://ncwe4f2fq55zulbsdlldlc7kmi/p5papuvd6ltmzohh6dvsuasxce/account-id",
    "cloudflare_api_token": "op://ncwe4f2fq55zulbsdlldlc7kmi/jss4betvfoh2l2fyhatplenau4/credential",
    "cloudflare_token_provisioner_api_token": "op://ncwe4f2fq55zulbsdlldlc7kmi/p5papuvd6ltmzohh6dvsuasxce/credential",
    "pagerduty_client_secret": "op://ncwe4f2fq55zulbsdlldlc7kmi/g5l3gmoil22kry6eaoqummqcu4/credential",
    "pagerduty_client_id": "op://ncwe4f2fq55zulbsdlldlc7kmi/g5l3gmoil22kry6eaoqummqcu4/username",
    "pagerduty_client_domain": "op://ncwe4f2fq55zulbsdlldlc7kmi/g5l3gmoil22kry6eaoqummqcu4/domain",
}

Runner = Callable[..., subprocess.CompletedProcess[bytes]]


class SyncError(RuntimeError):
    """A safe-to-display error that never includes secret output."""


def _run(
    command: Sequence[str],
    *,
    runner: Runner,
    input_bytes: bytes | None = None,
    key: str,
) -> subprocess.CompletedProcess[bytes]:
    try:
        return runner(
            list(command),
            input=input_bytes,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            check=True,
        )
    except FileNotFoundError:
        raise SyncError(f"Required command {command[0]!r} was not found") from None
    except subprocess.CalledProcessError as exc:
        raise SyncError(
            f"{command[0]} failed while processing ESC key {key!r} "
            f"(exit code {exc.returncode}); command output was suppressed"
        ) from None


def sync_secrets(
    environment: str,
    *,
    op_binary: str = "op",
    dry_run: bool = False,
    runner: Runner = subprocess.run,
    output=sys.stdout,
) -> None:
    """Read all source fields, then write them as secret ESC values."""
    if len(environment.split("/")) != 3 or any(
        not part for part in environment.split("/")
    ):
        raise SyncError(
            "Use a fully qualified ESC environment: org/project/environment"
        )

    if dry_run:
        for key in SECRET_REFERENCES:
            print(f"Would sync {key} to {environment}", file=output)
        return

    values: dict[str, bytes] = {}
    for key, reference in SECRET_REFERENCES.items():
        result = _run(
            [op_binary, "read", "--no-newline", reference],
            runner=runner,
            key=key,
        )
        if not result.stdout:
            raise SyncError(f"1Password returned an empty value for {key!r}")
        try:
            result.stdout.decode("utf-8")
        except UnicodeDecodeError:
            raise SyncError(f"1Password value for {key!r} is not UTF-8 text") from None
        values[key] = result.stdout

    for key, value in values.items():
        _run(
            [
                "pulumi",
                "--non-interactive",
                "env",
                "set",
                environment,
                key,
                "--secret",
                "--string",
                "--file",
                "-",
            ],
            runner=runner,
            input_bytes=value,
            key=key,
        )
        print(f"Synced ESC secret {key} to {environment}", file=output)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--environment",
        required=True,
        help="Fully qualified Pulumi ESC environment (org/project/environment)",
    )
    parser.add_argument(
        "--op-binary",
        default=os.environ.get("OP_CLI_PATH") or "op",
        help="Path to the 1Password CLI binary (default: OP_CLI_PATH or op)",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="List keys that would be synchronized without reading or writing secrets",
    )
    args = parser.parse_args(argv)

    try:
        sync_secrets(
            args.environment,
            op_binary=args.op_binary,
            dry_run=args.dry_run,
        )
    except SyncError as exc:
        print(str(exc), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
