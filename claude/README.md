# omnigraph (Claude Code plugin)

> Lives at `plugins/claude/` (the Claude Code harness folder); installs as `omnigraph@modernrelay`.

A Claude Code plugin that makes Claude **use the [Omnigraph](https://github.com/ModernRelay/omnigraph) CLI well** — read the live schema before querying, retrieve from the graph instead of guessing, and capture what you state. It is a *behavioral* layer, not a control layer: it adds **no execution surface** (no MCP bridge, no wrapper binaries, no client-side enforcement). The `omnigraph` CLI stays the only thing that touches a graph; Cedar server-side policy stays the only gate.

## What it ships

| Component | What it does |
|---|---|
| **Skill** `omnigraph-best-practices` | Vendored copy of the cookbooks skill (Seven Rules, schema authoring, gotchas, 0.7.0 config model). Fires on-demand when you do Omnigraph work. |
| **Hook** `SessionStart` | Detects the active graph(s) and injects a schema-first reminder (+ a `/healthz` status when reachable). Silent outside graph contexts. |
| **Hook** `UserPromptSubmit` | On every prompt, a ~1-line nudge: retrieve from the graph before answering; capture stated facts via `omnigraph mutate` onto a per-session `cc-<session8>` branch (never `main`); read the schema first if you haven't. |
| **Monitor** `graph-health` | Polls `/healthz`; notifies only on an up↔down transition. |
| **Monitor** `capture-hygiene` | Watches the unmerged `cc-*` capture-branch backlog (open branches block `schema apply`). |

The hooks are **stateless** and **fail-open** (any error → no output, never break a session). They stay completely silent in non-graph directories.

## Configuration (`/plugin` at enable time)

| Key | Type | Purpose |
|---|---|---|
| `graphs` | string (multiple) | Graphs to treat as active in **any** directory, as operator pointers `server[#graph]` resolved via `~/.omnigraph/config.yaml` (authenticate with `omnigraph login <server>`) — e.g. `personal` or `prod#analytics`. Empty → nudge only inside project dirs containing a `cluster.yaml`. |
| `capture` | boolean (default `true`) | Master switch for the capture half of the nudge. |
| `capture_domains` | string | Comma-separated kinds of info worth capturing; interpolated into the nudge. |

The plugin stores **pointers only** — never graph endpoints, token env names, or tokens. Identity (`operator.actor`) and credentials (`omnigraph login <server>` → `~/.omnigraph/credentials`, or `OMNIGRAPH_TOKEN_<NAME>`) are owned by Omnigraph's operator config.

## Install

**User scope is required** — Claude Code does not load plugin monitors at project scope.

```bash
# Via the marketplace (release): cache-copied, self-contained
/plugin marketplace add ModernRelay/plugins
/plugin install omnigraph@modernrelay

# Dev (live edits): symlink the WHOLE plugin dir into your skills dir
ln -s "$PWD" ~/.claude/skills/omnigraph     # run from plugins/claude/
# loads as omnigraph@skills-dir on next session
```

Never symlink only the `skills/` subfolder out to the cookbooks repo — installed plugins can't reference files outside their root. The skill is a **real copy**; refresh it with `scripts/sync-skill.sh`.

## Detection model (operator-first; legacy `omnigraph.yaml` not supported)

Two surfaces only:
- project-local **`cluster.yaml`** → the project's cluster graph(s);
- **operator `server[#graph]` pointers** in `graphs` → resolved via `~/.omnigraph/config.yaml` (`servers:` map + `omnigraph login`).

The deprecated combined **`omnigraph.yaml`** is intentionally **not** detected. If your graph still lives in a legacy `omnigraph.yaml` (or `~/omnigraph.yaml`), migrate it first: `omnigraph config migrate --write` splits it into a `cluster.yaml` + `~/.omnigraph/config.yaml`, after which a `cluster.yaml` project or a `server#graph` pointer is detected normally.

## Maintaining the vendored skill

```bash
OMNIGRAPH_COOKBOOKS=/path/to/omnigraph-cookbooks scripts/sync-skill.sh
```
Re-copies `skills/omnigraph-best-practices/` from the cookbooks repo and trims the SKILL.md `description` to its terse, always-on variant.

## Known limitations / open spikes

- **Capture path**: the nudge points at `omnigraph mutate` / `mutate --alias` (the verified write surface). Operator aliases are read-only today and there is no confirmed stored-mutation HTTP route, so the plugin does not promise alias-based capture.
- **`branch list --json` shape** is not yet verified upstream; `capture-hygiene` is **probe-first** — it records the raw JSON to `${CLAUDE_PLUGIN_DATA}` and only acts once the shape parses cleanly.
- **Cluster schema-read** needs the derived graph root or a running `--cluster` server; SessionStart emits the instruction but does not execute it for cluster graphs.
- **Operator `/healthz`** is skipped (no offline way to read a server URL from `~/.omnigraph/config.yaml` yet); the monitor covers reachability.

## Compatibility

- **`omnigraph` CLI**: ≥ 0.7.0 (operator config `~/.omnigraph/config.yaml`, `omnigraph login`, `--server`). The deprecated `omnigraph.yaml` is not supported — `omnigraph config migrate --write` moves you onto the operator config.
- **Claude Code**: skill + hooks work broadly; **monitors require ≥ 2.1.105** (and user-scope install). The manifest declares them via `experimental.monitors`, so `claude plugin validate` on an older standalone CLI (e.g. 2.1.98) reports `Unrecognized key: "experimental"` — expected, and harmless on current Claude Code, which recognizes the field and otherwise treats unknown keys as warnings.
- **Dependencies**: `python3` and `curl` (both standard on macOS/Linux). No `jq`, no PyYAML, no GNU `timeout` required.
