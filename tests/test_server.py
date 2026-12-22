"""Unit tests for the MCP server tool registry and transport security."""

from __future__ import annotations

import asyncio
import os
import unittest
from unittest import mock

from garmin_health_mcp import server


class TestServer(unittest.TestCase):
    def test_expected_tools_are_registered(self) -> None:
        tools = asyncio.run(server.mcp.list_tools())
        names = {tool.name for tool in tools}
        expected = {
            "get_sleep_data",
            "get_body_battery",
            "get_hrv_data",
            "get_heart_rate",
            "get_activities",
            "get_stress_levels",
            "get_summary",
            "get_user_profile",
            "generate_chart",
            "get_extended_metric",
            "query_metric_at_time",
            "get_auth_status",
            "get_golf_summary",
            "get_golf_scorecard",
            "get_golf_shot_data",
        }
        self.assertTrue(expected.issubset(names))

    def test_transport_security_merges_extra_allowed_hosts(self) -> None:
        with mock.patch.dict(
            os.environ,
            {"GARMIN_MCP_ALLOWED_HOSTS": "mac.tailnet.ts.net:*,mac.tailnet.ts.net"},
            clear=False,
        ):
            settings = server.build_transport_security()

        self.assertTrue(settings.enable_dns_rebinding_protection)
        self.assertIn("127.0.0.1:*", settings.allowed_hosts)
        self.assertIn("garmin-health-mcp:*", settings.allowed_hosts)
        self.assertIn("mac.tailnet.ts.net:*", settings.allowed_hosts)

    def test_get_auth_status_tool_returns_non_sensitive_status(self) -> None:
        res = server.get_auth_status()
        self.assertIn("token_dir", res)
        self.assertIn("credentials", res)
        self.assertEqual(res["credentials"]["op_vault"], "Bots")
        self.assertEqual(res["credentials"]["op_item"], "Garmin")


if __name__ == "__main__":
    unittest.main()
