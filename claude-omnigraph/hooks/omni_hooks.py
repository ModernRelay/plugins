#!/usr/bin/env python3
"""claude-omnigraph nudge hooks — shared detection + two entrypoints.

Dispatched by the bash wrappers:
    OMNI_EVENT='<event json>' python3 omni_hooks.py session-start
    OMNI_EVENT='<event json>' python3 omni_hooks.py prompt-nudge

Design rules (see the plugin README / RFC):
- Fail-open: any error => no output, exit 0. Never break a session.
- Silent when no graph context is detected (no project cluster.yaml/omnigraph.yaml
  and no user_config `graphs`). A nudge in an unrelated repo is the fastest path
  to uninstall.
- No PyYAML dependency: we extract only the few keys we need from a constrained
  2-space-indented YAML subset.
- Only session-start does network I/O (a bounded /healthz probe); prompt-nudge
  does zero network and fires on every prompt.
- The plugin stores POINTERS only; identity/credentials/URLs live in omnigraph's
  own config (operator ~/.omnigraph/config.yaml or legacy omnigraph.yaml).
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


# --- minimal YAML extraction (no PyYAML) -----------------------------------

def _graph_names(text):
    """Keys at indent 2 under a top-level `graphs:` block."""
    names, in_g = [], False
    for line in (text or "").splitlines():
        if re.match(r"^graphs:\s*(#.*)?$", line):
            in_g = True
            continue
        if in_g:
            if line.strip() == "" or line.lstrip().startswith("#"):
                continue
            if not line.startswith(" "):
                break
            m = re.match(r"^  ([A-Za-z0-9_.-]+):", line)
            if m:
                names.append(m.group(1))
    return names


def _block_field(text, block, name, field):
    """`<block>: -> <name>: -> <field>: value` from a 2-space-indented YAML subset.

    Used to read `servers.<name>.url` from the operator config (~/.omnigraph/config.yaml)."""
    in_b, in_n = False, False
    for line in (text or "").splitlines():
        if re.match(r"^" + re.escape(block) + r":\s*(#.*)?$", line):
            in_b = True
            continue
        if in_b:
            if line.strip() == "" or line.lstrip().startswith("#"):
                continue
            if not line.startswith(" "):
                break
            m = re.match(r"^  ([A-Za-z0-9_.-]+):", line)
            if m:
                in_n = (m.group(1) == name)
                continue
            if in_n:
                f = re.match(r"^\s+" + re.escape(field) + r":\s*(.+?)\s*$", line)
                if f:
                    return f.group(1).strip().strip("\"'")
    return None


def _graphs_env():
    """Parse the `graphs` user_config (multiple:true). The runtime may export it
    space/comma-separated OR as a JSON array string — handle both."""
    raw = (os.environ.get("CLAUDE_PLUGIN_OPTION_GRAPHS", "") or "").strip()
    if not raw:
        return []
    if raw[0] == "[":
        try:
            v = json.loads(raw)
            if isinstance(v, list):
                return [str(x).strip() for x in v if str(x).strip()]
        except Exception:
            pass
    return [p for p in re.split(r"[\s,]+", raw) if p]


def _operator_config_path():
    """Locate the operator config: $OMNIGRAPH_CONFIG, else $OMNIGRAPH_HOME/config.yaml,
    else ~/.omnigraph/config.yaml."""
    c = os.environ.get("OMNIGRAPH_CONFIG")
    if c:
        return os.path.expanduser(c)
    home = os.environ.get("OMNIGRAPH_HOME") or os.path.join(os.path.expanduser("~"), ".omnigraph")
    return os.path.join(home, "config.yaml")


def _nested(text, parent, child):
    """parent: -> child: value (2-space indent)."""
    in_p = False
    for line in (text or "").splitlines():
        if re.match(r"^" + re.escape(parent) + r":\s*(#.*)?$", line):
            in_p = True
            continue
        if in_p:
            if line.strip() == "" or line.lstrip().startswith("#"):
                continue
            if not line.startswith(" "):
                break
            m = re.match(r"^  " + re.escape(child) + r":\s*(.+?)\s*$", line)
            if m:
                return m.group(1).strip().strip("\"'")
    return None


# --- detection --------------------------------------------------------------

def _detect(need_urls=False):
    """Return a list of graph dicts: name, mode, scope, schema_cmd, invoke, url.

    Two surfaces only (legacy omnigraph.yaml is intentionally NOT supported):
      - project-local cluster.yaml         -> mode 'cluster'
      - operator `server#graph` pointers   -> mode 'operator' (resolved via
        ~/.omnigraph/config.yaml; health URL read from its `servers:` map)
    """
    graphs = []
    pd = _project_dir()

    # 1. Project-local cluster deployment.
    cl = _read(os.path.join(pd, "cluster.yaml"))
    if cl is not None:
        for g in (_graph_names(cl) or [_nested(cl, "metadata", "name") or "graph"]):
            graphs.append({
                "name": g, "mode": "cluster", "scope": "project",
                # cluster schema-read needs the derived root or a running --cluster
                # server (verified: `schema show --config .` errors). Emit guidance.
                "schema_cmd": ("omnigraph schema show graphs/%s.omni  "
                               "# or against the running `omnigraph-server --cluster .`" % g),
                "invoke": "--uri graphs/%s.omni" % g,
                "url": None,
            })

    # 2. Operator graphs from user_config `graphs` = `server[#graph]` pointers.
    op = _read(_operator_config_path()) if need_urls else None
    for ptr in _graphs_env():
        srv, _, gid = ptr.partition("#")
        extra = (" --graph %s" % gid) if gid else ""
        url = _block_field(op, "servers", srv, "url") if op else None
        graphs.append({
            "name": gid or srv, "mode": "operator", "scope": "global",
            "schema_cmd": "omnigraph --server %s%s schema show" % (srv, extra),
            "invoke": "--server %s%s" % (srv, extra),
            "url": url if (url or "").startswith("http") else None,
        })
    return graphs


def _healthz(url):
    import urllib.request
    try:
        with urllib.request.urlopen(url.rstrip("/") + "/healthz", timeout=1.5) as r:
            code = getattr(r, "status", None) or r.getcode()
            return "up" if 200 <= code < 300 else "down"
    except Exception:
        return "unknown"


def _emit(event_name, text):
    print(json.dumps({"hookSpecificOutput": {
        "hookEventName": event_name,
        "additionalContext": text,
    }}))


# --- entrypoints ------------------------------------------------------------

def session_start():
    graphs = _detect(need_urls=True)
    if not graphs:
        return  # silent — not a graph context

    probed = 0
    for g in graphs:
        if g["url"] and probed < 2:
            g["health"] = _healthz(g["url"])
            probed += 1

    names = ", ".join(g["name"] for g in graphs)
    lines = ["Omnigraph graphs active this session: %s." % names]
    for g in graphs:
        h = (", health: %s" % g["health"]) if g.get("health") else ""
        lines.append("- %s (%s%s) — schema: %s" % (g["name"], g["mode"], h, g["schema_cmd"]))
    lines.append("Read the LIVE schema before your first query (it drifts — "
                 "memory-based queries reference dead fields). Redirect to a file to "
                 "dodge stdout truncation: `<schema cmd> > /tmp/omni-<graph>.pg`, then read it.")
    lines.append("Writes go to a branch, never main; review before merge.")
    if any(g.get("health") == "down" for g in graphs):
        lines.append("A graph server looks DOWN — cluster: "
                     "`omnigraph-server --cluster . --unauthenticated`; classic: "
                     "`omnigraph-server --config omnigraph.yaml --unauthenticated`; "
                     "remote: check network/VPN/token.")
    _emit("SessionStart", "\n".join(lines))


def prompt_nudge():
    graphs = _detect(need_urls=False)
    if not graphs:
        return  # silent

    ev = _event()
    sid = re.sub(r"\s+", "", str(ev.get("session_id") or ""))[:8] or "session"
    branch = "cc-%s" % sid

    proj = [g for g in graphs if g["scope"] == "project"]
    glob = [g for g in graphs if g["scope"] == "global"]
    target = (proj[0] if proj else (glob[0] if glob else graphs[0]))["name"]
    others = [g["name"] for g in graphs if g["name"] != target]
    tag = target + ((" +%s" % ", ".join(others)) if others else "")

    capture_on = os.environ.get("CLAUDE_PLUGIN_OPTION_CAPTURE", "true").lower() != "false"
    domains = os.environ.get("CLAUDE_PLUGIN_OPTION_CAPTURE_DOMAINS", "") or DEFAULT_DOMAINS

    retrieve = ("Answering from the %s graph? Query it first "
                "(`omnigraph query --alias <name>`); empty = say so, don't invent." % target)
    capture = ((" New %s stated here? Capture via `omnigraph mutate` (or a graph "
                "mutate alias) onto branch `%s` with provenance — never main." % (domains, branch))
               if capture_on else "")
    schema = " Read the live schema first if you haven't this session."
    _emit("UserPromptSubmit", "[omnigraph:%s] %s%s%s" % (tag, retrieve, capture, schema))


def monitor_targets():
    """TSV for monitors: name<TAB>scope<TAB>mode<TAB>url-or-'-'<TAB>invoke-args.

    Used by graph-health.sh (url) and capture-hygiene.sh (invoke).
    """
    for g in _detect(need_urls=True):
        print("\t".join([
            g["name"], g["scope"], g["mode"],
            g.get("url") or "-", g.get("invoke", ""),
        ]))


def parse_branches():
    """Read `branch list --json` output on stdin; print the count of capture
    branches (name starts with 'cc-'). Print -1 if the shape is unrecognized so
    the monitor can stay quiet (S-B: the JSON shape is not yet verified)."""
    try:
        data = json.loads(sys.stdin.read() or "null")
    except Exception:
        print(-1)
        return
    # Accept several plausible shapes defensively.
    items = None
    if isinstance(data, list):
        items = data
    elif isinstance(data, dict):
        for k in ("branches", "items", "data"):
            if isinstance(data.get(k), list):
                items = data[k]
                break
    if items is None:
        print(-1)
        return
    count = 0
    for it in items:
        name = it if isinstance(it, str) else (
            it.get("name") or it.get("branch") or it.get("id") or ""
            if isinstance(it, dict) else "")
        if str(name).startswith("cc-"):
            count += 1
    print(count)


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else ""
    try:
        if mode == "session-start":
            session_start()
        elif mode == "prompt-nudge":
            prompt_nudge()
        elif mode == "monitor-targets":
            monitor_targets()
        elif mode == "parse-branches":
            parse_branches()
    except Exception:
        pass  # fail-open
    return 0


if __name__ == "__main__":
    sys.exit(main())
