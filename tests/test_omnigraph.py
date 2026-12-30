"""Exercise the installed layout without reading a real operator file."""

import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest


PLUGIN = Path(__file__).resolve().parents[1] / "claude"


class OmnigraphPlugin(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.project = Path(tmp.name)
        self.home = self.project / "operator"
        self.home.mkdir()

    def hook(self, name, **options):
        result = subprocess.run(
            [str(PLUGIN / "hooks" / f"{name}.sh")],
            input=json.dumps({"cwd": str(self.project)}), text=True, check=True,
            capture_output=True, timeout=5,
            env={"PATH": os.environ["PATH"], "HOME": str(self.project),
                 "OMNIGRAPH_HOME": str(self.home), **options},
        )
        if not result.stdout:
            return ""
        return json.loads(result.stdout)["hookSpecificOutput"]["additionalContext"]

    def test_silent_without_config(self):
        for hook in ("session-start", "prompt-nudge"):
            self.assertEqual(self.hook(hook), "")

    def test_disabled_capture_applies_to_both_hooks(self):
        (self.home / "config.yaml").write_text("version: 1\ndefaults: {target: sample}\n")
        for hook in ("session-start", "prompt-nudge"):
            with self.subTest(hook=hook):
                self.assertIn("review branch", self.hook(hook))
                context = self.hook(hook, CLAUDE_PLUGIN_OPTION_CAPTURE="false")
                self.assertIn("query", context)
                self.assertNotIn("review branch", context)

    def test_deployment_source_does_not_select_storage(self):
        (self.project / "cluster.yaml").write_text("graphs: {}\ntoken: fixture-secret\n")
        context = self.hook("session-start")
        self.assertIn("graphs: {}", context)
        self.assertNotIn("fixture-secret", context)
        self.assertNotIn("graphs/<id>.omni", context)
        self.assertIn("deployment source", context)
        self.assertIn("load --check", context)

    def test_other_tools_cluster_yaml_is_ignored(self):
        for source in ("apiVersion: eksctl.io/v1alpha5\nkind: ClusterConfig\n",
                       "cluster_name: ray\nprovider: {type: aws}\n",
                       "spec:\n  graphs: {}\n", ""):
            (self.project / "cluster.yaml").write_text(source)
            for hook in ("session-start", "prompt-nudge"):
                with self.subTest(hook=hook, source=source):
                    self.assertEqual(self.hook(hook), "")

    def test_omnigraph_cluster_yaml_activates_both_hooks(self):
        for source in ("version: 1\ngraphs:\n  knowledge: {schema: a.pg}\n",
                       '"graphs" : {}\n'):
            (self.project / "cluster.yaml").write_text(source)
            for hook in ("session-start", "prompt-nudge"):
                with self.subTest(hook=hook, source=source):
                    self.assertIn("Omnigraph", self.hook(hook))

    def test_secrets_are_masked_in_both_files(self):
        cases = (
            "token: LEAK", '"token": "LEAK"', "'token':'LEAK'", "access_token: LEAK",
            "client_secret: LEAK", "aws_secret_access_key: LEAK",
            "AWS_SECRET_ACCESS_KEY: LEAK", "aws_access_key_id: LEAK",
            "db_password: LEAK", "passwd: LEAK", "private_key: LEAK", "apiKey: LEAK",
            "AccountKey=LEAK", "Authorization: Bearer LEAK", "# token: LEAK",
            "server: {url: visible, token: LEAK}", 'argv: ["--token=LEAK"]',
            "url: postgres://user:LEAK@host/db", "url: https://LEAK@host/x",
            "url: https://host/x?access_token=LEAK",
            "private_key: |\n  LEAK\n\n  LEAK", "token: >-\n  LEAK",
            "credentials:\n  user: LEAK\n  other: LEAK", "tokens:\n- LEAK\n- LEAK",
            "- token: |\n    LEAK",
        )
        for path in (self.project / "cluster.yaml", self.home / "config.yaml"):
            for case in cases:
                with self.subTest(file=path.name, case=case):
                    path.write_text(f"graphs: {{}}\n{case}\nafter: visible\n")
                    context = self.hook("session-start")
                    self.assertNotIn("LEAK", context)
                    self.assertIn("<redacted>", context)
                    self.assertIn("graphs: {}", context)
                    self.assertIn("after: visible", context)
            path.unlink()

    def test_ordinary_settings_stay_readable(self):
        config = ("version: 1\n"
                  "targets:\n"
                  "  standalone:\n"
                  "    kind: server\n"
                  "    endpoint: https://graph.example.com:8443/path\n"
                  "    auth: {provider: token, source: {store: {}}}\n"
                  "  list:\n"
                  "  - token: hidden\n"
                  "    endpoint: https://other.example.com\n"
                  "defaults: {target: standalone}")
        (self.home / "config.yaml").write_text(config)
        self.assertIn(config.replace("hidden", "<redacted>"), self.hook("session-start"))

    def test_large_files_finish_within_the_hook_timeout(self):
        for filler in ("token" * 60000, "://" * 100000, "token" + " " * 300000, "- " * 150000):
            with self.subTest(filler=filler[:8]):
                (self.project / "cluster.yaml").write_text(f"graphs: {{}}\n{filler}\n")
                self.assertIn("graphs: {}", self.hook("session-start"))

    def test_vendored_files_match_the_export_record(self):
        skill = PLUGIN / "skills" / "omnigraph"
        record = json.loads((skill / ".omnigraph-skill.json").read_text())
        files = {str(p.relative_to(skill)): hashlib.sha256(p.read_bytes()).hexdigest()
                 for p in skill.rglob("*.md")}
        self.assertEqual(files, record["files"])
        self.assertTrue((skill / "LICENSE").is_file())


if __name__ == "__main__":
    unittest.main()
