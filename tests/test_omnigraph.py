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

    def test_vendored_files_match_the_export_record(self):
        skill = PLUGIN / "skills" / "omnigraph"
        record = json.loads((skill / ".omnigraph-skill.json").read_text())
        files = {str(p.relative_to(skill)): hashlib.sha256(p.read_bytes()).hexdigest()
                 for p in skill.rglob("*.md")}
        self.assertEqual(files, record["files"])
        self.assertTrue((skill / "LICENSE").is_file())


if __name__ == "__main__":
    unittest.main()
