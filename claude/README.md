# Omnigraph for Claude Code

The `omnigraph@modernrelay` plugin bundles the [Omnigraph](https://github.com/ModernRelay/omnigraph)
CLI skill and two reminder hooks. The hooks never run the CLI, call a server
or write to a graph. The CLI resolves credentials and executes graph commands.

## Install

In Claude Code, add the marketplace and install the plugin.

```text
/plugin marketplace add ModernRelay/plugins
/plugin install omnigraph@modernrelay
```

For local development, run `claude --plugin-dir ./claude` from the repository
root. The hooks require Python 3. Install the matching Omnigraph CLI separately.

## Compatibility

This copy of the skill targets Omnigraph **0.18.1** and HTTP contract **0.14**.
Check the installed CLI with `omnigraph version`. Use `omnigraph skill show`
for instructions specific to that binary.

**Remote load checks can write data on older servers.** Avoid `load --check`
unless every server that can receive the request supports checks. A 0.17.1
server can ignore the flag and commit the batch. Both versions speak HTTP
contract 0.14, so that header alone cannot establish support.

## What it ships

| Component | Behavior |
|---|---|
| `omnigraph:omnigraph` skill | The CLI's working guide and references for setup, targeting, schemas, queries, writes and recovery. |
| `SessionStart` hook | Includes excerpts of the operator file and project deployment source in Claude's context. Reminds Claude to verify the target and read the live schema. |
| `UserPromptSubmit` hook | Checks for configuration files and reminds Claude to query relevant graphs first and capture authorized facts on a review branch. |

Both hooks stay silent when neither configuration file applies. Hook failures
leave the session running. Reminders do not enforce permissions.

## Configuration

Configure the plugin in `/plugin`.

| Key | Type | Purpose |
|---|---|---|
| `capture` | boolean (default `true`) | Turn off to suppress capture reminders in both hooks. |
| `capture_domains` | string | Comma-separated topics for the per-prompt capture reminder. |

The hooks look for the following files.

- The operator file is `~/.omnigraph/config.yaml` or `$OMNIGRAPH_HOME/config.yaml`.
  It may define targets, profiles and defaults. An operator file can activate
  the hooks in any project. The hooks also accept `OMNIGRAPH_CONFIG` as a test
  override. That override does not change the CLI's operator file.
- The project's `cluster.yaml` counts only when it declares top-level `graphs:`.
  Other tools use the same file name, and the hooks ignore their files.
  An Omnigraph `cluster.yaml` is deployment source. Its location does not
  select a storage root, server or managed cluster. Confirm the intended
  `--target` and, when applicable, `--graph` before running commands.
  See [targets and credentials](skills/omnigraph/references/targets.md).

Keep secrets out of both files. As a safety net, the session hook masks

- keys that contain words such as `token`, `secret`, `password`, `credential`,
  `api_key`, `access_key` or `private_key`, with the lines nested under them
- credentials inside URLs, such as `postgres://user:password@host`

It does not recognize a secret stored under another name, parse YAML or follow
credential references. Each excerpt is limited to 49,152 characters. Treat the
excerpts as visible to Claude.

## Maintaining the vendored skill

From the repository root, select the intended release on `PATH` and run

```bash
omnigraph version
omnigraph skill export --force --json claude/skills/omnigraph
python3 -m unittest discover -s tests
claude plugin validate claude
claude plugin validate .
```

Commit the exported files verbatim with `.omnigraph-skill.json`, update the
compatibility note above and keep the existing `LICENSE`. The export record
lets the next refresh remove obsolete files whose contents are unchanged.
Review any files the exporter reports as kept. Marketplace installs copy the
plugin directory, so keep all skill files inside it.
