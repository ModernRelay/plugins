#!/usr/bin/env bash
# claude-omnigraph — graph-health monitor (user scope only; project scope drops monitors).
# Polls /healthz for each resolvable graph; prints a line ONLY on an up<->down
# transition (each stdout line becomes a notification). Quiet otherwise.
# Set OMNI_MONITOR_ONCE=1 to run a single iteration (for tests).
set -u
ROOT="${CLAUDE_PLUGIN_ROOT:-$(cd "$(dirname "$0")/.." && pwd)}"
STATE="${CLAUDE_PLUGIN_DATA:-${TMPDIR:-/tmp}/claude-omnigraph}"
mkdir -p "$STATE" 2>/dev/null || true

TFILE="$STATE/health-targets.$$"
python3 "$ROOT/hooks/omni_hooks.py" monitor-targets > "$TFILE" 2>/dev/null || { rm -f "$TFILE"; exit 0; }
# nothing with a pollable URL -> exit quietly
if ! cut -f4 "$TFILE" 2>/dev/null | grep -q '^http'; then rm -f "$TFILE"; exit 0; fi

key() { printf '%s' "$1" | cksum | tr -d ' '; }

while true; do
  while IFS="$(printf '\t')" read -r name scope mode url invoke; do
    case "$url" in http*) ;; *) continue ;; esac
    if curl -fsS --max-time 2 "${url%/}/healthz" >/dev/null 2>&1; then cur=up; else cur=down; fi
    sf="$STATE/health-$(key "$url")"
    prev="$(cat "$sf" 2>/dev/null || true)"
    printf '%s' "$cur" > "$sf"
    [ -z "$prev" ] && continue           # first observation: seed silently
    [ "$cur" = "$prev" ] && continue
    if [ "$cur" = down ]; then
      case "$mode" in
        cluster) hint="omnigraph-server --cluster . --unauthenticated" ;;
        legacy*) hint="omnigraph-server --config omnigraph.yaml --unauthenticated" ;;
        *)       hint="check network/VPN/token" ;;
      esac
      echo "omnigraph: graph '$name' is DOWN ($url) — $hint"
    else
      echo "omnigraph: graph '$name' is back UP ($url)"
    fi
  done < "$TFILE"
  [ "${OMNI_MONITOR_ONCE:-}" = 1 ] && { rm -f "$TFILE"; exit 0; }
  sleep 30
done
