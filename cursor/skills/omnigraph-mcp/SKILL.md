---
name: omnigraph-mcp
description: Work with an Omnigraph cluster through the Omnigraph MCP connector. Use when listing graphs, reading schemas or snapshots, running stored or ad hoc queries, mutating or loading data, or creating, diffing, and merging branches.
---

# Omnigraph MCP

The Omnigraph plugin connects to one cluster `/mcp` URL. Every call runs as the signed-in account, under that cluster's policy.

## Working loop

1. Call `graphs` and pick the graph id. If the list is empty, the cluster has no registered graphs.
2. Call `schema` and `queries` before writing GQ. Prefer a stored read by `name`. Pass every value as a declared, typed parameter.
3. Call `query` for reads. `query` refuses mutations. Use `mutate` for writes, including a stored mutation by `name` with no `query`.
4. For a read-modify-write, pass the read's `graph_commit_id` to `mutate` as `if_graph_commit`. A 412 means nothing was written.
5. Inspect `snapshot`, `branches_list`, `commits_list`, `diff`, and `changes_poll` when the question is about history or a branch.

## Writes

- `mutate`, `load`, `blobs_clear`, `branches_create`, `branches_delete`, `branches_merge`, `commits_publish`, and `commits_drop` each publish at most one commit.
- The server never retries a write. A result with `outcome_unknown`, or no response, means the write may have landed. Read the target or list commits before replaying, and replay a `mutate` with `if_graph_commit`.
- Schema changes and cluster deployment stay in the CLI and console. Blob payloads, `export`, and the change-feed baseline are HTTP or CLI, not MCP tools.

## Limits

A read is refused with `result_too_large` rather than cut short. Narrow it with filters, a lower `limit`, or fewer returned properties.
