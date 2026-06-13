#!/usr/bin/env bash
# claude-omnigraph — UserPromptSubmit hook.
# Injects a per-prompt capture/retrieve/schema nudge for the active graph(s).
# Zero network I/O; silent outside graph contexts. Fail-open: exit 0 always.
OMNI_EVENT="$(cat 2>/dev/null)" \
  python3 "${CLAUDE_PLUGIN_ROOT}/hooks/omni_hooks.py" prompt-nudge 2>/dev/null
exit 0
