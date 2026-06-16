# plugins

ModernRelay's agent-harness plugins, organized **by harness**. The Claude Code
folder (`claude/`) is also a Claude Code **plugin marketplace** (`modernrelay`).

## Add the marketplace (Claude Code)

```bash
/plugin marketplace add ModernRelay/plugins
/plugin install omnigraph@modernrelay
```

(Update later with `/plugin marketplace update`.)

## Layout (by harness)

```
plugins/
├── .claude-plugin/marketplace.json   # Claude Code catalog (name: modernrelay)
├── claude/                           # Claude Code — the `omnigraph` plugin
│   └── .claude-plugin/plugin.json    #   name: omnigraph  -> omnigraph@modernrelay
├── codex/        (planned)           # Codex integration
├── hermes/       (planned)           # Hermes integration
└── openclaw/     (planned)           # OpenClaw integration
```

| Harness folder | Plugin | Status | What it does |
|---|---|---|---|
| [`claude/`](./claude) | `omnigraph` | ✅ | Makes Claude use the Omnigraph CLI well: schema-first reads, capture/retrieve nudges, ambient graph health. No execution surface. |
| `codex/` | — | planned | — |
| `hermes/` | — | planned | — |
| `openclaw/` | — | planned | — |

## Conventions

- One harness per top-level folder; the marketplace's `source` points at it (`./claude`).
- Each plugin is self-contained — skills/hooks/monitors live under its own dir — so a marketplace install (which cache-copies the dir) works with no outward path references.
- Vendored content (e.g. the `omnigraph` skill under `claude/`, sourced from `ModernRelay/omnigraph`'s `skills/omnigraph`) is a **real copy** kept in sync via the plugin's own `scripts/` — never a symlink out of the plugin root.
- Monitors require **user-scope** installation (Claude Code does not load plugin monitors at project scope).
