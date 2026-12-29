import io
import subprocess
import unittest
from unittest import mock

from scripts.cache_1password_secrets import (
    SECRET_REFERENCES,
    SyncError,
    sync_secrets,
)


class CacheOnePasswordSecretsTests(unittest.TestCase):
    def test_dry_run_lists_keys_without_running_commands(self):
        runner = mock.Mock()
        output = io.StringIO()

        sync_secrets(
            "crdavis/faerun/pulumi-secrets",
            dry_run=True,
            runner=runner,
            output=output,
        )

        runner.assert_not_called()
        self.assertIn("cloudflare_api_token", output.getvalue())
        self.assertNotIn("op://", output.getvalue())

    def test_secret_values_are_sent_to_stdin_and_not_arguments(self):
        secret_value = b"do-not-print-this"
        runner = mock.Mock(
            side_effect=[
                subprocess.CompletedProcess([], 0, stdout=secret_value, stderr=b"")
                for _ in SECRET_REFERENCES
            ]
            + [
                subprocess.CompletedProcess([], 0, stdout=b"", stderr=b"")
                for _ in SECRET_REFERENCES
            ]
        )
        output = io.StringIO()

        sync_secrets(
            "crdavis/faerun/pulumi-secrets",
            runner=runner,
            output=output,
        )

        calls = runner.call_args_list
        write_calls = calls[len(SECRET_REFERENCES) :]
        for call in write_calls:
            command = call.args[0]
            self.assertIn("--secret", command)
            self.assertIn("--file", command)
            self.assertEqual(call.kwargs["input"], secret_value)
            self.assertNotIn(secret_value.decode(), command)
        self.assertNotIn(secret_value.decode(), output.getvalue())

    def test_invalid_environment_is_rejected_before_reading_secrets(self):
        runner = mock.Mock()

        with self.assertRaisesRegex(SyncError, "fully qualified"):
            sync_secrets("pulumi-secrets", runner=runner)

        runner.assert_not_called()

    def test_failed_read_does_not_write_partial_values(self):
        runner = mock.Mock(
            side_effect=[
                subprocess.CompletedProcess([], 0, stdout=b"value", stderr=b""),
                subprocess.CalledProcessError(
                    1, ["op", "read"], output=b"sensitive-output", stderr=b"error"
                ),
            ]
        )

        with self.assertRaisesRegex(SyncError, "output was suppressed"):
            sync_secrets("crdavis/faerun/pulumi-secrets", runner=runner)

        self.assertEqual(runner.call_count, 2)
        self.assertNotIn("sensitive-output", str(runner.call_args_list))


if __name__ == "__main__":
    unittest.main()
