#!/usr/bin/env bash
# claude-omnigraph — SessionStart hook.
# Detects the active Omnigraph graph(s) and injects a schema-first reminder.
# Fail-open: any error => no output, exit 0. Never break the session.
OMNI_EVENT="$(cat 2>/dev/null)" \
  python3 "${CLAUDE_PLUGIN_ROOT}/hooks/omni_hooks.py" session-start 2>/dev/null
exit 0
