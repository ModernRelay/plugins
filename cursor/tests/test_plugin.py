"""Keep the Cursor plugin manifest, MCP URL variable, and vendored skill aligned."""

from __future__ import annotations

import hashlib
import json
import unittest
from pathlib import Path


PLUGIN = Path(__file__).resolve().parents[1]
REPO = PLUGIN.parent
SECRET_SUFFIXES = ("_TOKEN", "_KEY", "_SECRET")


class OmnigraphCursorPlugin(unittest.TestCase):
    def setUp(self):
        self.manifest = json.loads((PLUGIN / ".cursor-plugin" / "plugin.json").read_text())
        self.mcp = json.loads((PLUGIN / "mcp.json").read_text())
        self.marketplace = json.loads((REPO / ".cursor-plugin" / "marketplace.json").read_text())

    def test_manifest_identity_and_logo(self):
        self.assertEqual(self.manifest["name"], "omnigraph")
        self.assertEqual(self.manifest["displayName"], "Omnigraph")
        self.assertEqual(
            self.manifest["description"],
            "Query, mutate, branch, and inspect versioned Omnigraph property graphs in your cluster. Read schemas, snapshots, stored queries, and history, then write through the cluster MCP endpoint under your signed-in account.",
        )
        logo = PLUGIN / self.manifest["logo"]
        self.assertTrue(logo.is_file())
        self.assertEqual(logo.suffix, ".svg")

    def test_user_url_variable_interpolates_without_static_auth(self):
        variables = self.manifest["variables"]
        self.assertEqual(variables["type"], "object")
        self.assertIn("OMNIGRAPH_MCP_URL", variables["properties"])
        self.assertEqual(variables["required"], ["OMNIGRAPH_MCP_URL"])
        for name in variables["properties"]:
            self.assertFalse(name.endswith(SECRET_SUFFIXES), name)

        server = self.mcp["mcpServers"]["omnigraph"]
        self.assertEqual(server["type"], "http")
        self.assertEqual(server["url"], "${OMNIGRAPH_MCP_URL}")
        self.assertNotIn("headers", server)
        self.assertNotIn("auth", server)

    def test_marketplace_points_at_this_plugin(self):
        names = {entry["name"]: entry for entry in self.marketplace["plugins"]}
        self.assertIn("omnigraph", names)
        self.assertEqual(names["omnigraph"]["source"], "./cursor")

    def test_vendored_cli_skill_matches_the_export_record(self):
        skill = PLUGIN / "skills" / "omnigraph"
        record = json.loads((skill / ".omnigraph-skill.json").read_text())
        files = {
            str(path.relative_to(skill)): hashlib.sha256(path.read_bytes()).hexdigest()
            for path in skill.rglob("*.md")
        }
        self.assertEqual(files, record["files"])
        self.assertTrue((skill / "LICENSE").is_file())
        self.assertTrue((PLUGIN / "skills" / "omnigraph-mcp" / "SKILL.md").is_file())


if __name__ == "__main__":
    unittest.main()
