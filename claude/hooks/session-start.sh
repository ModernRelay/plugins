#!/usr/bin/env bash
# omnigraph — SessionStart hook.
# Loads the omnigraph config + injects it with a schema-first reminder.
# Fail-open: any error => no output, exit 0. Never break the session.
ROOT="${CLAUDE_PLUGIN_ROOT:-$(cd "$(dirname "$0")/.." && pwd)}"
OMNI_EVENT="$(cat 2>/dev/null)" \
  python3 "${ROOT}/hooks/omni_hooks.py" session-start 2>/dev/null
exit 0
