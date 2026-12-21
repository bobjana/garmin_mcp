"""Unit tests for Garmin authentication and token-store management."""

from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from garminconnect import GarminConnectAuthenticationError

from garmin_health_mcp import auth


class _FakeNativeClient:
    def dump(self, target_dir: str) -> None:
        Path(target_dir).mkdir(parents=True, exist_ok=True)
        (Path(target_dir) / "garmin_tokens.json").write_text("{}", encoding="utf-8")


class _FakeGarmin:
    instances: list["_FakeGarmin"] = []

    def __init__(self, email: str | None = None, password: str | None = None) -> None:
        self.email = email
        self.password = password
        self.login_tokenstore: str | None = None
        self.client = _FakeNativeClient()
        _FakeGarmin.instances.append(self)

    def login(self, tokenstore: str | None = None) -> None:
        self.login_tokenstore = tokenstore

    def get_full_name(self) -> str:
        return "Test Athlete"


class TestAuth(unittest.TestCase):
    def setUp(self) -> None:
        auth.reset_client_cache()
        _FakeGarmin.instances.clear()

    def tearDown(self) -> None:
        auth.reset_client_cache()

    def test_get_client_logs_in_via_1password_when_tokens_missing(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            token_dir = Path(tmp) / "tokens"
            with (
                mock.patch.dict(os.environ, {"GARMIN_TOKEN_DIR": str(token_dir)}),
                mock.patch("garmin_health_mcp.auth.Garmin", _FakeGarmin),
                mock.patch("garmin_health_mcp.secrets.credentials", return_value=("u@test", "pw")),
            ):
                client = auth.get_client()

            self.assertIsInstance(client, _FakeGarmin)
            self.assertEqual(client.email, "u@test")
            self.assertEqual(client.password, "pw")
            self.assertTrue((token_dir / "garmin_tokens.json").exists())

    def test_get_client_reuses_saved_tokenstore(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            token_dir = Path(tmp) / "tokens"
            token_dir.mkdir(parents=True)
            (token_dir / "oauth2_token.json").write_text("{}", encoding="utf-8")

            with (
                mock.patch.dict(os.environ, {"GARMIN_TOKEN_DIR": str(token_dir)}),
                mock.patch("garmin_health_mcp.auth.Garmin", _FakeGarmin),
                mock.patch("garmin_health_mcp.secrets.credentials") as creds_mock,
            ):
                client = auth.get_client()

            self.assertEqual(client.login_tokenstore, str(token_dir))
            creds_mock.assert_not_called()

    def test_call_with_reauth_refreshes_once_on_auth_error(self) -> None:
        attempts = {"count": 0}

        def flaky_call(client):
            attempts["count"] += 1
            if attempts["count"] == 1:
                raise GarminConnectAuthenticationError("expired")
            return {"ok": True}

        with mock.patch("garmin_health_mcp.auth.get_client", side_effect=["c1", "c2"]) as get_mock:
            result = auth.call_with_reauth(flaky_call)

        self.assertEqual(result, {"ok": True})
        self.assertEqual(get_mock.call_count, 2)
        self.assertEqual(get_mock.call_args_list[1].kwargs, {"force_refresh": True})


if __name__ == "__main__":
    unittest.main()
