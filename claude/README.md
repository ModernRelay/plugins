# omnigraph (Claude Code plugin)

> Lives at `plugins/claude/` (the Claude Code harness folder); installs as `omnigraph@modernrelay`.

A Claude Code plugin that makes Claude **use the [Omnigraph](https://github.com/ModernRelay/omnigraph) CLI well** — read the live schema before querying, retrieve from the graph instead of guessing, and capture what you state. It is a *behavioral* layer, not a control layer: it adds **no execution surface** (no MCP bridge, no wrapper binaries, no client-side enforcement). The `omnigraph` CLI stays the only thing that touches a graph; Cedar server-side policy stays the only gate.

## What it ships

| Component | What it does |
|---|---|
| **Skill** `omnigraph` | Vendored copy of the canonical agent skill from the `ModernRelay/omnigraph` repo (`skills/omnigraph`) — Seven Rules, schema/query patterns, data writes, gotchas; tracks the CLI. Fires on-demand when you do Omnigraph work. |
| **Hook** `SessionStart` | Loads your operator config (`~/.omnigraph/config.yaml`) and any project `cluster.yaml` and passes them verbatim, so Claude reads the real servers/aliases/defaults — plus a schema-first reminder. Silent when no omnigraph config is present. No parsing, subprocess, or network. |
| **Hook** `UserPromptSubmit` | On every prompt, a ~1-line **high-level** nudge: if the answer might live in a configured graph, query it first (don't guess); capture user-stated facts into the relevant graph. No command syntax — the skill carries the *how*. |

The hooks are **stateless** and **fail-open** (any error → no output, never break a session), and stay completely silent in non-graph directories. The nudges give *behavior* (query-first, capture), not commands — so they're version-agnostic; the `omnigraph:omnigraph` skill supplies the CLI syntax.

## Configuration (`/plugin` at enable time)

| Key | Type | Purpose |
|---|---|---|
| `capture` | boolean (default `true`) | Master switch for the capture half of the nudge. Turn off for read-only sessions. |
| `capture_domains` | string | Comma-separated kinds of info worth capturing; interpolated into the nudge. |

The plugin has **no graph list of its own** and does **no config parsing** — at session start it loads your **operator config** (`~/.omnigraph/config.yaml`) plus any project `cluster.yaml` and passes them to Claude verbatim (secret-bearing keys redacted defensively, though the operator config holds none). It stores **no** endpoints or tokens; the CLI resolves URLs and credentials (`omnigraph login <server>` → `~/.omnigraph/credentials`, or `OMNIGRAPH_TOKEN_<NAME>`) at call time. Adding/removing a graph is a one-place edit in `config.yaml` — the plugin picks it up with no reconfiguration and is robust to config-format changes (it never keys off specific fields).

## Install

Install at **user scope** (the default) so it's active across all projects — that's the personal-graph-everywhere use case.

```bash
# Via the marketplace (release): cache-copied, self-contained
/plugin marketplace add ModernRelay/plugins
/plugin install omnigraph@modernrelay

# Dev (live edits): symlink the WHOLE plugin dir into your skills dir
ln -s "$PWD" ~/.claude/skills/omnigraph     # run from plugins/claude/
# loads as omnigraph@skills-dir on next session
```

Never symlink the `skills/` subfolder out to the omnigraph repo — installed plugins can't reference files outside their root. The skill is a **real copy**; refresh it with `scripts/sync-skill.sh`.

## Detection model (config-driven; no parsing)

The plugin fires whenever omnigraph is configured — detected by the **presence** of either surface (a cheap existence check, no key parsing):
- **operator config** `~/.omnigraph/config.yaml` (servers, aliases, defaults — addressed `--server <name> --graph <id>`; auth via `omnigraph login`);
- project-local **`cluster.yaml`** (graphs under `graphs/<id>.omni`, addressed `--store file://…`).

If neither exists, the hooks stay silent. SessionStart passes the config file(s) to Claude so it reads the real graph set; the per-prompt nudge points Claude at the configured graphs and lets it pick the relevant one.

The nudges are **command-free** — they give behavior (query-first, capture-to-a-branch), and the `omnigraph:omnigraph` skill supplies the CLI syntax for whatever version is installed. So the plugin carries no addressing assumptions and needs no change across CLI versions. (The legacy combined `omnigraph.yaml` is not read by the CLI or detected here.)

## Maintaining the vendored skill

```bash
OMNIGRAPH_REPO=/path/to/omnigraph scripts/sync-skill.sh        # defaults to ~/conductor/repos/omnigraph
```
Re-copies `skills/omnigraph` from `ModernRelay/omnigraph`'s `origin/main` (via `git archive`, so the clone's working tree is untouched) — **verbatim, no transforms**. The skill is sourced from the omnigraph repo (not the cookbooks), so it tracks the CLI (RFC-011/012 land with the code).

## Known limitations

- **Capture is model-mediated.** The nudge reminds Claude to capture; *how* (which stored mutation/alias, branch convention) comes from the skill and the graph's own setup. Capturing an arbitrary user-stated fact depends on the graph exposing a way to write it — the plugin nudges, it doesn't manufacture the write.

## Compatibility

- **`omnigraph` CLI**: ≥ 0.7.0 (operator config `~/.omnigraph/config.yaml`, `omnigraph login`, `--server`). The deprecated `omnigraph.yaml` is not supported — `omnigraph config migrate --write` moves you onto the operator config.
- **Claude Code**: skill + two hooks; no version-gated components, so `claude plugin validate` passes clean.
- **Dependencies**: `python3` only (the hooks). No `jq`, no PyYAML, no `curl`.
