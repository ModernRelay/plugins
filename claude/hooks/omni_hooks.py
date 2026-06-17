#!/usr/bin/env python3
"""omnigraph nudge hooks — SessionStart + UserPromptSubmit entrypoints.

Dispatched by the bash wrappers:
    OMNI_EVENT='<event json>' python3 omni_hooks.py session-start
    OMNI_EVENT='<event json>' python3 omni_hooks.py prompt-nudge

Design:
- Fail-open: any error => no output, exit 0. Never break a session.
- No YAML parsing, no subprocess, no network. SessionStart LOADS the operator
  config (and any project cluster.yaml) and passes it verbatim, so Claude reads the
  real servers/aliases/defaults itself — robust to any config-format change.
  prompt-nudge just checks that omnigraph is configured and emits a short
  capture/retrieve nudge.
- Silent when omnigraph isn't configured here (no ~/.omnigraph/config.yaml and no
  project cluster.yaml) — a nudge in an unrelated repo is the fastest path to uninstall.
- Targets the RFC-011 addressing model (the omnigraph release line): `--server <n>
  --graph <id>`, `alias <name>`, `--store file://…`.
"""

import json
import os
import re
import sys

DEFAULT_DOMAINS = ("people, events, commitments, tasks, places, projects, "
                   "notes, media, relationships")


def _event():
    try:
        return json.loads(os.environ.get("OMNI_EVENT", "") or "{}")
    except Exception:
        return {}


def _project_dir():
    d = os.environ.get("CLAUDE_PROJECT_DIR")
    if d and os.path.isdir(d):
        return d
    ev = _event()
    return ev.get("cwd") or os.getcwd()


def _read(path):
    try:
        with open(os.path.expanduser(path), "r", encoding="utf-8") as f:
            return f.read()
    except Exception:
        return None


def _operator_config_path():
    """$OMNIGRAPH_HOME/config.yaml, else ~/.omnigraph/config.yaml.
    ($OMNIGRAPH_CONFIG honored as an override for tests.)"""
    c = os.environ.get("OMNIGRAPH_CONFIG")
    if c:
        return os.path.expanduser(c)
    home = os.environ.get("OMNIGRAPH_HOME") or os.path.join(os.path.expanduser("~"), ".omnigraph")
    return os.path.join(home, "config.yaml")


def _has_graph_context():
    """Cheap existence check (no parsing): operator config present, or a project cluster.yaml."""
    return (os.path.exists(_operator_config_path())
            or os.path.exists(os.path.join(_project_dir(), "cluster.yaml")))


_SECRET_KEY = re.compile(r"(?i)\b(token|secret|password|bearer|credential|api[_-]?key)\b\s*:")


def _redact(text):
    """Redact values of any secret-bearing key before injecting a file into context.
    The operator config holds none today (tokens live in ~/.omnigraph/credentials);
    this guards against a hand-added stray secret."""
    out = []
    for line in (text or "").splitlines():
        out.append(re.sub(r"(:\s*).+$", r"\1<redacted>", line) if _SECRET_KEY.search(line) else line)
    return "\n".join(out)


def _cap(text, limit=49152):
    """Bound a dumped file (safety guard against a pathologically large config)."""
    text = text or ""
    return text if len(text) <= limit else text[:limit] + "\n# … (truncated — read the file for the rest)"


def _fenced(text):
    """Wrap text in a code fence whose length exceeds any backtick run inside it,
    so a value containing ``` can't break out of the block."""
    longest = max((len(m) for m in re.findall(r"`+", text)), default=0)
    f = "`" * max(3, longest + 1)
    return "%syaml\n%s\n%s" % (f, text, f)


def _emit(event_name, text):
    print(json.dumps({"hookSpecificOutput": {
        "hookEventName": event_name,
        "additionalContext": text,
    }}))


def session_start():
    pd = _project_dir()
    op_path = _operator_config_path()
    op = _read(op_path)
    cl_path = os.path.join(pd, "cluster.yaml")
    cl = _read(cl_path)
    if not op and cl is None:
        return  # silent — omnigraph not configured here

    lines = [
        "Omnigraph is configured — you have graph(s) available via the `omnigraph` CLI.",
        "Load the `omnigraph:omnigraph` skill before working with a graph — it has the how "
        "(commands, addressing, schema/query patterns, data writes, gotchas).",
    ]
    if op:
        lines.append("Your operator config below lists the graphs/servers, aliases, and defaults "
                     "available to you:\n`%s`:\n%s" % (op_path, _fenced(_cap(_redact(op)))))
    if cl is not None:
        lines.append("This project is an omnigraph cluster (graphs under `graphs/<id>.omni`):\n"
                     "`%s`:\n%s" % (cl_path, _fenced(_cap(_redact(cl)))))
    lines += [
        "For any question, first consider whether the answer might live in one of these graphs — "
        "if so, query the graph rather than guessing (empty result = say so, don't invent).",
        "Capture facts the user states into the relevant graph (on a review branch, never main).",
        "Read a graph's live schema before querying it — it drifts, so don't query from memory.",
    ]
    _emit("SessionStart", "\n".join(lines))


def prompt_nudge():
    if not _has_graph_context():
        return  # silent

    capture_on = os.environ.get("CLAUDE_PLUGIN_OPTION_CAPTURE", "true").lower() != "false"
    domains = os.environ.get("CLAUDE_PLUGIN_OPTION_CAPTURE_DOMAINS", "") or DEFAULT_DOMAINS

    retrieve = (" If answering this might draw on facts a configured graph holds, query the graph "
                "first rather than guessing — empty result = say so, don't invent.")
    capture = ((" If it states new %s worth keeping, capture them into the relevant graph "
                "(review branch, not main)." % domains) if capture_on else "")
    _emit("UserPromptSubmit",
          "[omnigraph] Graph(s) configured.%s%s (The `omnigraph:omnigraph` skill has the how.)"
          % (retrieve, capture))


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else ""
    try:
        if mode == "session-start":
            session_start()
        elif mode == "prompt-nudge":
            prompt_nudge()
    except Exception:
        pass  # fail-open
    return 0


if __name__ == "__main__":
    sys.exit(main())
