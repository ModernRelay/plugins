# Omnigraph for Grok Bot and Cursor

The `omnigraph` plugin connects Grok Bot or Cursor to one Omnigraph cluster
over that cluster's MCP URL. The agent can list graphs, read schemas and
snapshots, run stored and ad hoc queries, mutate and load data, and create,
diff, and merge branches. Every call runs as the signed-in Omnigraph account,
under the cluster policy.

The plugin stores no token. After you set the MCP URL, Grok Bot or Cursor
signs in with OAuth discovery and PKCE.

## Install

1. Copy the cluster MCP URL. In Omnigraph Cloud, open the cluster **Connect**
   tab. The URL looks like
   `https://<id>-<incarnation>.graphs.platform.omnigraph.dev/mcp`. A
   self-hosted server uses `https://<cluster-host>/mcp`. The URL must use
   HTTPS, end in `/mcp`, and have no trailing slash.
2. Install the plugin from this repository path `cursor`.
3. When asked for **Omnigraph MCP URL**, paste the URL.
4. Sign in with your Omnigraph account and approve access.

To change the URL later, open the plugin configuration and set
`OMNIGRAPH_MCP_URL` again.

## What it ships

| Component | Behavior |
|---|---|
| Remote MCP server | Streamable HTTP to `${OMNIGRAPH_MCP_URL}`. No static `Authorization` header. |
| `omnigraph-mcp` skill | The connector working loop: graphs, schema, stored queries, conditional writes, and unknown outcomes. |
| `omnigraph` skill | The CLI playbook vendored from Omnigraph, for agents that also run `omnigraph`. |

## Local development

From the repository root, load `cursor` as a local plugin, set
`OMNIGRAPH_MCP_URL` to a reachable cluster `/mcp` URL, then sign in.

```bash
python3 -m unittest discover -s cursor/tests
python3 -m unittest discover -s tests
```

Refresh the vendored CLI skill with the matching Omnigraph CLI:

```bash
omnigraph version
omnigraph skill export --force --json cursor/skills/omnigraph
```

Commit the exported files verbatim with `.omnigraph-skill.json` and keep the
existing `LICENSE`.
