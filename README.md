# plugins

A Claude Code **plugin marketplace** — ModernRelay's agent-harness plugins.

## Add the marketplace

```bash
/plugin marketplace add ModernRelay/plugins
/plugin install <plugin>@modernrelay
```

(Update later with `/plugin marketplace update`.)

## Plugins

| Plugin | Status | What it does |
|---|---|---|
| [`claude-omnigraph`](./claude-omnigraph) | ✅ | Makes Claude use the Omnigraph CLI well: schema-first reads, capture/retrieve nudges, ambient graph health. No execution surface. |
| `hermes` | planned | — |
| `codex` | planned | — |
| `openclaw` | planned | — |

## Layout

```
plugins/
├── .claude-plugin/marketplace.json   # the catalog (name, owner, plugins[])
└── <plugin>/                          # one self-contained plugin per dir
    └── .claude-plugin/plugin.json
```

Each plugin is self-contained (its skills/hooks/monitors live under its own dir) so a marketplace install — which cache-copies the plugin directory — works without outward path references.

## Conventions

- Plugin dirs sit at the repo root; `marketplace.json` lists each with `source: ./<plugin>`.
- Vendored content (e.g. `claude-omnigraph`'s `omnigraph-best-practices` skill) is a **real copy** kept in sync from its source repo via the plugin's own `scripts/` — never a symlink out of the plugin root.
- Monitors require **user-scope** installation (Claude Code does not load plugin monitors at project scope).
