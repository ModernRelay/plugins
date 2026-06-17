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
        "Omnigraph is configured — operate it via the `omnigraph` CLI.",
        "Load the `omnigraph:omnigraph` skill before operating a graph — it carries the "
        "operational rules (lint/plan/apply, schema & query patterns, data writes, gotchas).",
    ]
    if op:
        lines.append(
            "Your operator config below lists the servers (graphs), aliases, and defaults available "
            "to you. Address a graph with `--server <name> --graph <id>`; run a stored query with "
            "`omnigraph alias <name>`.\n`%s`:\n%s" % (op_path, _fenced(_cap(_redact(op)))))
    if cl is not None:
        lines.append(
            "This project is an omnigraph cluster (graphs live under `graphs/<id>.omni`).\n"
            "`%s`:\n%s" % (cl_path, _fenced(_cap(_redact(cl)))))
    lines += [
        "Consult the relevant configured graph before answering from it, and capture what the user "
        "states into it. Writes go to a branch, never main.",
        "Read the LIVE schema before your first query of a graph (it drifts — memory-based queries "
        "reference dead fields): `omnigraph schema show --server <name> --graph <id> > /tmp/omni-<name>.pg`, "
        "then read the file (avoids stdout truncation).",
    ]
    _emit("SessionStart", "\n".join(lines))


def prompt_nudge():
    if not _has_graph_context():
        return  # silent

    ev = _event()
    sid = re.sub(r"\s+", "", str(ev.get("session_id") or ""))[:8] or "session"
    branch = "cc-%s" % sid

    capture_on = os.environ.get("CLAUDE_PLUGIN_OPTION_CAPTURE", "true").lower() != "false"
    domains = os.environ.get("CLAUDE_PLUGIN_OPTION_CAPTURE_DOMAINS", "") or DEFAULT_DOMAINS

    capture = ((" If this message states %s, capture it into the relevant configured graph — "
                "`omnigraph mutate <name>` (or `omnigraph alias <name>`) onto branch `%s`, never main."
                % (domains, branch)) if capture_on else "")
    retrieve = (" Before answering from a graph, retrieve first (`omnigraph alias <name>`); "
                "empty = say so, don't invent.")
    schema = " Read the graph's schema first if you haven't this session."
    _emit("UserPromptSubmit",
          "[omnigraph] Graphs are configured (~/.omnigraph/config.yaml).%s%s%s" % (capture, retrieve, schema))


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
