# omnigraph (Claude Code plugin)

> Lives at `plugins/claude/` (the Claude Code harness folder); installs as `omnigraph@modernrelay`.

A Claude Code plugin that makes Claude **use the [Omnigraph](https://github.com/ModernRelay/omnigraph) CLI well** — read the live schema before querying, retrieve from the graph instead of guessing, and capture what you state. It is a *behavioral* layer, not a control layer: it adds **no execution surface** (no MCP bridge, no wrapper binaries, no client-side enforcement). The `omnigraph` CLI stays the only thing that touches a graph; Cedar server-side policy stays the only gate.

## What it ships

| Component | What it does |
|---|---|
| **Skill** `omnigraph` | Vendored copy of the canonical agent skill from the `ModernRelay/omnigraph` repo (`skills/omnigraph`) — Seven Rules, schema/query patterns, data writes, gotchas; tracks the CLI. Fires on-demand when you do Omnigraph work. |
| **Hook** `SessionStart` | Lists the active graphs found in your config (operator `~/.omnigraph/config.yaml` servers + any project `cluster.yaml`) and injects a schema-first reminder. Silent when no omnigraph config is present. No subprocess/network. |
| **Hook** `UserPromptSubmit` | On every prompt, a ~1-line nudge: capture user-stated facts into the relevant configured graph (`omnigraph mutate` onto a per-session `cc-<session8>` branch, never `main`); retrieve before answering; read the schema first. |
| **Monitor** `graph-health` | Polls `/healthz`; notifies only on an up↔down transition. |
| **Monitor** `capture-hygiene` | Watches the unmerged `cc-*` capture-branch backlog (open branches block `schema apply`). |

The hooks are **stateless** and **fail-open** (any error → no output, never break a session). They stay completely silent in non-graph directories.

## Configuration (`/plugin` at enable time)

| Key | Type | Purpose |
|---|---|---|
| `capture` | boolean (default `true`) | Master switch for the capture half of the nudge. Turn off for read-only sessions. |
| `capture_domains` | string | Comma-separated kinds of info worth capturing; interpolated into the nudge. |

The plugin has **no graph list of its own** — *which* graphs exist is read live from your **operator config** (`~/.omnigraph/config.yaml` `servers:`) plus any project `cluster.yaml`. It stores **no** endpoints or tokens; the CLI resolves URLs (operator config) and credentials (`omnigraph login <server>` → `~/.omnigraph/credentials`, or `OMNIGRAPH_TOKEN_<NAME>`) at call time. So adding/removing a graph is a one-place edit in `config.yaml` — the plugin picks it up with no reconfiguration.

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

Never symlink the `skills/` subfolder out to the omnigraph repo — installed plugins can't reference files outside their root. The skill is a **real copy**; refresh it with `scripts/sync-skill.sh`.

## Detection model (config-driven; no plugin graph list)

The plugin nudges whenever omnigraph is configured, reading the graph set live from two surfaces — it keeps no list of its own:
- **operator config** `~/.omnigraph/config.yaml` → every `servers:` entry (addressed `--server <name> --graph <id>`; auth via `omnigraph login`);
- project-local **`cluster.yaml`** → the project's graph(s), addressed as a local store (`--store file://…/graphs/<id>.omni`).

If neither is present, the hooks stay silent. The nudge points Claude at the configured graphs and lets it pick the relevant one — it does not name a fixed graph.

Targets the **RFC-011** addressing model (the omnigraph release line): `--server`/`--store`/`--cluster` scopes, `--graph <id>` selector, `alias <name>` to run a stored query. Omnigraph isn't released yet, so the plugin doesn't carry pre-RFC-011 forms (`--target`, the `--alias` flag, positional `http://`). The legacy combined `omnigraph.yaml` is not read by the CLI or detected here.

## Maintaining the vendored skill

```bash
OMNIGRAPH_REPO=/path/to/omnigraph scripts/sync-skill.sh        # defaults to ~/conductor/repos/omnigraph
```
Re-copies `skills/omnigraph` from `ModernRelay/omnigraph`'s `origin/main` (via `git archive`, so the clone's working tree is untouched) and trims the SKILL.md `description` to its terse, always-on variant. The skill is sourced from the omnigraph repo — not the cookbooks — so it tracks the CLI (RFC-011/012 land with the code).

## Known limitations

- **Capture path**: the nudge points at `omnigraph mutate <name>` / `omnigraph alias <name>` — invoking a stored mutation by name. Capturing an arbitrary user-stated fact therefore depends on the graph exposing a matching stored mutation/alias (or an ad-hoc `mutate -e` against a local `--store`); the plugin nudges, it doesn't manufacture the write.
- **`capture-hygiene` on operator servers needs a graph id.** Servers are multi-graph, so `branch list` needs `--graph`. The monitor uses `defaults.default_graph` from `~/.omnigraph/config.yaml` when set; otherwise it skips operator servers (local cluster/store graphs, whose id is in the path, are always covered). `branch list --json` shape is verified (`{"branches": ["<name>", …]}`); the monitor still returns quiet on any unrecognized shape.
- **No version straddling.** Targets the RFC-011 release model only. On a pre-RFC-011 build the emitted commands (`alias`, `--store`, `schema show --server … --graph`) won't match — by design, since omnigraph isn't released yet.

## Compatibility

- **`omnigraph` CLI**: ≥ 0.7.0 (operator config `~/.omnigraph/config.yaml`, `omnigraph login`, `--server`). The deprecated `omnigraph.yaml` is not supported — `omnigraph config migrate --write` moves you onto the operator config.
- **Claude Code**: skill + hooks work broadly; **monitors require ≥ 2.1.105** (and user-scope install). The manifest declares them via `experimental.monitors`, so `claude plugin validate` on an older standalone CLI (e.g. 2.1.98) reports `Unrecognized key: "experimental"` — expected, and harmless on current Claude Code, which recognizes the field and otherwise treats unknown keys as warnings.
- **Dependencies**: `python3` and `curl` (both standard on macOS/Linux). No `jq`, no PyYAML, no GNU `timeout` required.
