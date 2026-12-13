#!/usr/bin/env python3
"""omnigraph nudge hooks — SessionStart + UserPromptSubmit entrypoints.

Dispatched by the bash wrappers:
    OMNI_EVENT='<event json>' python3 omni_hooks.py session-start
    OMNI_EVENT='<event json>' python3 omni_hooks.py prompt-nudge

Design:
- Fail-open: any error => no output, exit 0. Never break a session.
- No YAML parsing, CLI calls or network. SessionStart includes bounded excerpts
  of the operator config and project deployment source. The CLI resolves targets.
- The prompt nudge checks only for file presence. Both hooks stay silent when
  neither file exists.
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


def _capture_enabled():
    return os.environ.get("CLAUDE_PLUGIN_OPTION_CAPTURE", "true").lower() != "false"


_SECRET_KEY = re.compile(r"(?i)\b(token|secret|password|bearer|credential|api[_-]?key)\b\s*:")


def _redact(text):
    """Mask common single-line secret keys. Keep secrets out of config files."""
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
        "Omnigraph configuration found. Load the `omnigraph:omnigraph` skill before working "
        "with a graph. Confirm the intended target and graph before accessing data.",
        "Avoid remote `load --check` unless every server handling the request supports it. "
        "Omnigraph 0.17.1 can ignore the check and write the batch even on HTTP contract 0.14.",
    ]
    if op:
        lines.append("Check targets, profiles and defaults in the operator file "
                     "`%s`.\n%s" % (op_path, _fenced(_cap(_redact(op)))))
    if cl is not None:
        lines.append("The project file `%s` is deployment source. It does not select a target "
                     "or establish a graph's storage path.\n%s" % (cl_path, _fenced(_cap(_redact(cl)))))
    lines += [
        "When the answer might be in a graph, read its live schema and query it first. "
        "Report empty results explicitly.",
    ]
    if _capture_enabled():
        lines.append("Capture authorized user-stated facts on a review branch, never main.")
    _emit("SessionStart", "\n".join(lines))


def prompt_nudge():
    if not _has_graph_context():
        return  # silent

    domains = os.environ.get("CLAUDE_PLUGIN_OPTION_CAPTURE_DOMAINS", "") or DEFAULT_DOMAINS

    retrieve = " If a graph may hold the answer, confirm the target and query it first."
    capture = ((" When authorized, capture new facts about %s on a review branch, never main."
                % domains) if _capture_enabled() else "")
    _emit("UserPromptSubmit",
          "[Omnigraph] Configuration found.%s%s See the `omnigraph:omnigraph` skill."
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
