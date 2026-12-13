# plugins

ModernRelay's agent-harness plugins, organized **by harness**. The repository
root defines the Claude Code marketplace (`modernrelay`). The Omnigraph plugin
lives in [`claude/`](./claude).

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
| [`claude/`](./claude) | `omnigraph` | ✅ | Makes Claude use the Omnigraph CLI well: schema-first reads, capture/retrieve nudges. No execution surface. |
| `codex/` | — | planned | — |
| `hermes/` | — | planned | — |
| `openclaw/` | — | planned | — |

## Conventions

- One harness per top-level folder; the marketplace's `source` points at it (`./claude`).
- Each plugin is self-contained — skills/hooks live under its own dir — so a marketplace install (which cache-copies the dir) works with no outward path references.
- Keep vendored content inside each plugin. Refresh the Omnigraph skill with the
  [CLI exporter](./claude/README.md#maintaining-the-vendored-skill).
