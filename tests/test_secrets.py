"""Unit tests for 1Password / op-secret credential resolution."""

from __future__ import annotations

import os
import subprocess
import unittest
from unittest import mock

from garmin_health_mcp import secrets


class TestSecrets(unittest.TestCase):
    def setUp(self) -> None:
        self._env_patch = mock.patch.dict(os.environ, {}, clear=True)
        self._env_patch.start()

    def tearDown(self) -> None:
        self._env_patch.stop()

    def test_resolves_credentials_via_op_secret_by_default(self) -> None:
        calls: list[list[str]] = []

        def fake_run(cmd, **kwargs):
            calls.append(cmd)
            ref = cmd[2]
            if ref == "op://Bots/Garmin/username":
                return subprocess.CompletedProcess(cmd, 0, stdout="runner@example.org", stderr="")
            if ref == "op://Bots/Garmin/password":
                return subprocess.CompletedProcess(cmd, 0, stdout="s3cr3t-pass", stderr="")
            raise AssertionError(f"Unexpected ref: {ref}")

        with (
            mock.patch("garmin_health_mcp.config.op_secret_bin", return_value="/mock/op-secret"),
            mock.patch("subprocess.run", side_effect=fake_run),
        ):
            user, pwd = secrets.credentials()

        self.assertEqual(user, "runner@example.org")
        self.assertEqual(pwd, "s3cr3t-pass")
        self.assertEqual(
            calls,
            [
                ["/mock/op-secret", "read", "op://Bots/Garmin/username"],
                ["/mock/op-secret", "read", "op://Bots/Garmin/password"],
            ],
        )

    def test_resolves_op_ref_in_env_vars_via_op_secret(self) -> None:
        os.environ["GARMIN_EMAIL"] = "op://CustomVault/GarminItem/email"
        os.environ["GARMIN_PASSWORD"] = "op://CustomVault/GarminItem/pass"

        def fake_run(cmd, **kwargs):
            return subprocess.CompletedProcess(cmd, 0, stdout=f"val-for-{cmd[2]}", stderr="")

        with (
            mock.patch("garmin_health_mcp.config.op_secret_bin", return_value="/mock/op-secret"),
            mock.patch("subprocess.run", side_effect=fake_run),
        ):
            user, pwd = secrets.credentials()

        self.assertEqual(user, "val-for-op://CustomVault/GarminItem/email")
        self.assertEqual(pwd, "val-for-op://CustomVault/GarminItem/pass")

    def test_accepts_pre_resolved_literal_env_for_docker(self) -> None:
        os.environ["GARMIN_EMAIL"] = "athlete@example.org"
        os.environ["GARMIN_PASSWORD"] = "docker-injected-pass"

        with mock.patch("subprocess.run") as run_mock:
            user, pwd = secrets.credentials()

        self.assertEqual((user, pwd), ("athlete@example.org", "docker-injected-pass"))
        run_mock.assert_not_called()

    def test_rejects_placeholder_values_from_env_and_1password(self) -> None:
        os.environ["GARMIN_EMAIL"] = "your-email@example.com"
        os.environ["GARMIN_PASSWORD"] = "real-password"
        with self.assertRaises(secrets.MissingCredentialsError):
            secrets.credentials()

        os.environ.clear()
        with (
            mock.patch("garmin_health_mcp.config.op_secret_bin", return_value="/mock/op-secret"),
            mock.patch(
                "subprocess.run",
                return_value=subprocess.CompletedProcess([], 0, stdout="REPLACE_ME", stderr=""),
            ),
        ):
            with self.assertRaises(secrets.MissingCredentialsError):
                secrets.credentials()

    def test_op_secret_failure_raises_without_leaking_secrets(self) -> None:
        with (
            mock.patch("garmin_health_mcp.config.op_secret_bin", return_value="/mock/op-secret"),
            mock.patch(
                "subprocess.run",
                return_value=subprocess.CompletedProcess([], 1, stdout="", stderr="op-secret: keychain locked\n"),
            ),
        ):
            with self.assertRaises(secrets.MissingCredentialsError) as ctx:
                secrets.credentials()

        self.assertIn("op://Bots/Garmin/username", str(ctx.exception))
        self.assertIn("keychain locked", str(ctx.exception))

    def test_describe_credential_sources_never_exposes_values(self) -> None:
        os.environ["GARMIN_EMAIL"] = "athlete@example.org"
        os.environ["GARMIN_PASSWORD"] = "top-secret-value"
        info = secrets.describe_credential_sources(verify=True)
        self.assertTrue(info["resolvable"])
        self.assertNotIn("top-secret-value", str(info))
        self.assertNotIn("athlete@example.org", str(info))


if __name__ == "__main__":
    unittest.main()
