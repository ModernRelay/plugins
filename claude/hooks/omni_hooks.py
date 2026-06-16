#!/usr/bin/env python3
"""omnigraph nudge hooks — shared detection + entrypoints.

Dispatched by the bash wrappers:
    OMNI_EVENT='<event json>' python3 omni_hooks.py session-start
    OMNI_EVENT='<event json>' python3 omni_hooks.py prompt-nudge

Design rules:
- Fail-open: any error => no output, exit 0. Never break a session.
- The operator config is the source of truth for which graphs exist. The plugin
  keeps NO graph list of its own — it nudges Claude to consult the graphs already
  configured in ~/.omnigraph/config.yaml (`servers:`) plus any project cluster.yaml.
  Silent when neither exists.
- No PyYAML dependency: we extract only the few keys we need from a constrained
  2-space-indented YAML subset.
- CLI-version aware: RFC-011 reworked addressing (`--target`/`--alias`/`--uri`
  removed; `alias` subcommand; `schema show --server <n> --graph <id>`; stores via
  `--store file://…`). The released v0.7.0 carries it, but a pre-RFC-011 0.7.0 build
  reports the SAME version string — so we detect by capability (`omnigraph alias`),
  cached per binary, and emit the matching command forms either way.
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


def _state_dir():
    return os.environ.get("CLAUDE_PLUGIN_DATA") or os.path.join(
        os.environ.get("TMPDIR", "/tmp"), "omnigraph")


def _read(path):
    try:
        with open(os.path.expanduser(path), "r", encoding="utf-8") as f:
            return f.read()
    except Exception:
        return None


# --- minimal YAML extraction (no PyYAML) -----------------------------------

def _block_keys(text, block):
    """Keys at indent 2 under a top-level `<block>:` map (e.g. servers, graphs)."""
    keys, in_b = [], False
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
                keys.append(m.group(1))
    return keys


def _block_field(text, block, name, field):
    """servers.<name>.<field> — handles both block style and inline flow style
    (`name: { field: value }`), since operator configs use either."""
    in_b, in_n = False, False
    for line in (text or "").splitlines():
        if re.match(r"^" + re.escape(block) + r":\s*(#.*)?$", line):
            in_b = True
            continue
        if not in_b:
            continue
        if line.strip() == "" or line.lstrip().startswith("#"):
            continue
        if not line.startswith(" "):
            break
        m = re.match(r"^  ([A-Za-z0-9_.-]+):\s*(.*)$", line)
        if m:
            in_n = (m.group(1) == name)
            if in_n:
                fm = re.search(r"(?:^|[,{\s])" + re.escape(field) + r"\s*:\s*([^,}\s]+)", m.group(2))
                if fm:
                    return fm.group(1).strip().strip("\"'")
            continue
        if in_n:
            f = re.match(r"^\s+" + re.escape(field) + r":\s*(.+?)\s*$", line)
            if f:
                return f.group(1).strip().strip("\"'")
    return None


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


def _operator_config_path():
    """$OMNIGRAPH_CONFIG, else $OMNIGRAPH_HOME/config.yaml, else ~/.omnigraph/config.yaml.
    (Note: RFC-011 removed $OMNIGRAPH_CONFIG from the CLI, but honoring it here is
    harmless and keeps tests/overrides working.)"""
    c = os.environ.get("OMNIGRAPH_CONFIG")
    if c:
        return os.path.expanduser(c)
    home = os.environ.get("OMNIGRAPH_HOME") or os.path.join(os.path.expanduser("~"), ".omnigraph")
    return os.path.join(home, "config.yaml")


def _cli_caps():
    """True if the installed CLI is the RFC-011 model (has the `alias` subcommand
    in place of the `--alias` flag). Stat-cached per omnigraph binary so prompt-nudge
    stays subprocess-free in steady state and recomputes only when the binary changes.
    Tests: OMNI_FORCE_RFC011=1|0 forces the answer."""
    forced = os.environ.get("OMNI_FORCE_RFC011")
    if forced in ("0", "1"):
        return forced == "1"
    import shutil
    binpath = shutil.which("omnigraph")
    if not binpath:
        return False  # no CLI on PATH → assume pre-RFC-011 (nudges are advisory anyway)
    try:
        st = os.stat(binpath)
        sig = "%s:%d:%d" % (binpath, int(st.st_mtime), st.st_size)
    except Exception:
        sig = binpath
    cache = os.path.join(_state_dir(), "cli-caps")
    try:
        c = open(cache).read().strip().split("\t")
        if len(c) == 2 and c[0] == sig:
            return c[1] == "1"
    except Exception:
        pass
    import subprocess
    rfc011 = False
    try:
        r = subprocess.run([binpath, "alias", "--help"],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=5)
        rfc011 = (r.returncode == 0)  # `alias` subcommand exists only post-RFC-011
    except Exception:
        rfc011 = False
    try:
        os.makedirs(_state_dir(), exist_ok=True)
        with open(cache, "w") as f:
            f.write("%s\t%s" % (sig, "1" if rfc011 else "0"))
    except Exception:
        pass
    return rfc011


# --- detection --------------------------------------------------------------

def _detect(need_urls=False):
    """Graph contexts, sourced from config (no plugin-side list), in CLI-version-aware
    command forms:
      - project-local cluster.yaml          -> mode 'cluster'  (scope project)
      - every server in the operator config -> mode 'operator' (scope global)
    Returns dicts: name, mode, scope, schema_cmd, invoke, url.
    `invoke` is the addressing for `branch list` (monitors); empty => not addressable.
    """
    rfc011 = _cli_caps()
    graphs = []
    pd = _project_dir()
    op = _read(_operator_config_path())
    default_graph = _nested(op, "defaults", "default_graph") if op else None

    # 1. Project-local cluster deployment.
    cl = _read(os.path.join(pd, "cluster.yaml"))
    if cl is not None:
        for g in (_block_keys(cl, "graphs") or [_nested(cl, "metadata", "name") or "graph"]):
            if rfc011:
                root = "file://%s" % os.path.join(pd, "graphs", "%s.omni" % g)
                schema_cmd = "omnigraph schema show --store %s" % root
                invoke = "--store %s" % root
            else:
                schema_cmd = ("omnigraph schema show graphs/%s.omni  "
                              "# or against the running `omnigraph-server --cluster .`" % g)
                invoke = "--uri graphs/%s.omni" % g
            graphs.append({"name": g, "mode": "cluster", "scope": "project",
                           "schema_cmd": schema_cmd, "invoke": invoke, "url": None})

    # 2. Operator graphs — every server declared in ~/.omnigraph/config.yaml.
    for name in _block_keys(op, "servers"):
        url = _block_field(op, "servers", name, "url") if need_urls else None
        if rfc011:
            # servers are multi-graph: addressing needs --graph. Use defaults.default_graph
            # when set; the nudge shows <id> as a placeholder, the monitor skips if unknown.
            gsel = (" --graph %s" % default_graph) if default_graph else " --graph <id>"
            schema_cmd = "omnigraph schema show --server %s%s" % (name, gsel)
            invoke = ("--server %s --graph %s" % (name, default_graph)) if default_graph else ""
        else:
            schema_cmd = "omnigraph --server %s schema show" % name
            invoke = "--server %s" % name
        graphs.append({"name": name, "mode": "operator", "scope": "global",
                       "schema_cmd": schema_cmd, "invoke": invoke, "url": url})
    return graphs


def _emit(event_name, text):
    print(json.dumps({"hookSpecificOutput": {
        "hookEventName": event_name,
        "additionalContext": text,
    }}))


# --- entrypoints ------------------------------------------------------------

def session_start():
    graphs = _detect()
    if not graphs:
        return  # silent — no omnigraph config / project graph here

    rfc011 = _cli_caps()
    servers = [g["name"] for g in graphs if g["scope"] == "global"]
    cluster = [g["name"] for g in graphs if g["scope"] == "project"]
    where = []
    if servers:
        where.append("servers in ~/.omnigraph/config.yaml: " + ", ".join(servers))
    if cluster:
        where.append("project cluster.yaml: " + ", ".join(cluster))
    schema_eg = ("omnigraph schema show --server <name> --graph <id>" if rfc011
                 else "omnigraph --server <name> schema show")
    lines = [
        "Omnigraph is configured — graphs available via the `omnigraph` CLI (%s)." % "; ".join(where),
        "Load the `omnigraph:omnigraph` skill before operating a graph — it carries the "
        "operational rules (lint/plan/apply, schema & query patterns, data writes, gotchas).",
        "Consult the relevant configured graph before answering from it, and capture what "
        "the user states into it. Check the config for the graph + how to address it.",
        "Read the LIVE schema before your first query of a graph (it drifts — memory-based "
        "queries reference dead fields): `%s > /tmp/omni-<name>.pg`, then read the file "
        "(avoids stdout truncation). Writes go to a branch, never main." % schema_eg,
    ]
    _emit("SessionStart", "\n".join(lines))


def prompt_nudge():
    graphs = _detect()
    if not graphs:
        return  # silent

    rfc011 = _cli_caps()
    ev = _event()
    sid = re.sub(r"\s+", "", str(ev.get("session_id") or ""))[:8] or "session"
    branch = "cc-%s" % sid

    capture_on = os.environ.get("CLAUDE_PLUGIN_OPTION_CAPTURE", "true").lower() != "false"
    domains = os.environ.get("CLAUDE_PLUGIN_OPTION_CAPTURE_DOMAINS", "") or DEFAULT_DOMAINS

    mutate_cmd = "`omnigraph mutate <name>` (or `omnigraph alias <name>`)" if rfc011 else \
                 "`omnigraph mutate` (or a mutate alias)"
    query_cmd = "`omnigraph alias <name>`" if rfc011 else "`omnigraph query --alias <name>`"

    capture = ((" If this message states %s, capture it into the relevant configured graph — "
                "%s onto branch `%s`, never main." % (domains, mutate_cmd, branch))
               if capture_on else "")
    retrieve = (" Before answering from a graph, retrieve first (%s); "
                "empty = say so, don't invent." % query_cmd)
    schema = " Read the graph's schema first if you haven't this session."
    _emit("UserPromptSubmit",
          "[omnigraph] Graphs are configured (~/.omnigraph/config.yaml).%s%s%s" % (capture, retrieve, schema))


def monitor_targets():
    """TSV for monitors: name<TAB>scope<TAB>mode<TAB>url-or-'-'<TAB>invoke-args.
    Used by graph-health.sh (url) and capture-hygiene.sh (invoke)."""
    for g in _detect(need_urls=True):
        print("\t".join([
            g["name"], g["scope"], g["mode"],
            g.get("url") or "-", g.get("invoke", ""),
        ]))


def parse_branches():
    """Read `branch list --json` output on stdin; print the count of capture
    branches (name starts with 'cc-'). Verified shape is {"branches": ["<name>", ...]}
    (names only — no head commit id). Print -1 on an unrecognized shape so the
    monitor stays quiet if the contract ever drifts."""
    try:
        data = json.loads(sys.stdin.read() or "null")
    except Exception:
        print(-1)
        return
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
