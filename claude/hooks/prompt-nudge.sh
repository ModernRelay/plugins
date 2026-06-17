#!/usr/bin/env bash
# omnigraph — UserPromptSubmit hook.
# Injects a per-prompt capture/retrieve/schema nudge for the active graph(s).
# Zero network I/O; silent outside graph contexts. Fail-open: exit 0 always.
ROOT="${CLAUDE_PLUGIN_ROOT:-$(cd "$(dirname "$0")/.." && pwd)}"
OMNI_EVENT="$(cat 2>/dev/null)" \
  python3 "${ROOT}/hooks/omni_hooks.py" prompt-nudge 2>/dev/null
exit 0
