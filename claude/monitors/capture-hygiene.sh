#!/usr/bin/env bash
# omnigraph — capture-hygiene monitor (user scope only).
# Watches the unmerged capture-branch (cc-*) backlog per graph; notifies when it
# crosses a threshold. Open branches block `schema apply`, so a growing backlog
# is worth surfacing. `branch list --json` shape is verified: {"branches": ["<name>", ...]}
# (names only). parse-branches returns -1 on any unrecognized shape, so the monitor
# stays quiet if the contract ever drifts; the raw JSON is still stashed once for inspection.
# Set OMNI_MONITOR_ONCE=1 to run a single iteration (for tests).
set -u
ROOT="${CLAUDE_PLUGIN_ROOT:-$(cd "$(dirname "$0")/.." && pwd)}"
STATE="${CLAUDE_PLUGIN_DATA:-${TMPDIR:-/tmp}/omnigraph}"
mkdir -p "$STATE" 2>/dev/null || true
OG="$(command -v omnigraph 2>/dev/null || true)"
[ -n "$OG" ] || exit 0
THRESH="${OMNI_CAPTURE_BACKLOG_THRESHOLD:-5}"

TFILE="$STATE/hygiene-targets.$$"
python3 "$ROOT/hooks/omni_hooks.py" monitor-targets > "$TFILE" 2>/dev/null || { rm -f "$TFILE"; exit 0; }
[ -s "$TFILE" ] || { rm -f "$TFILE"; exit 0; }

key() { printf '%s' "$1" | cksum | tr -d ' '; }

while true; do
  while IFS="$(printf '\t')" read -r name scope mode url invoke; do
    [ -n "$invoke" ] || continue
    raw="$(eval "\"$OG\" branch list $invoke --json" 2>/dev/null)" || continue
    [ -n "$raw" ] || continue
    # probe-first: stash the raw shape once for later inspection (no notification)
    shapef="$STATE/branch-shape-$(key "$name").json"
    [ -f "$shapef" ] || printf '%s' "$raw" > "$shapef"
    count="$(printf '%s' "$raw" | python3 "$ROOT/hooks/omni_hooks.py" parse-branches 2>/dev/null || echo -1)"
    case "$count" in ''|*[!0-9-]*) continue ;; esac   # not an int -> skip
    [ "$count" -lt 0 ] && continue                     # unknown shape -> stay quiet
    prevf="$STATE/backlog-$(key "$name")"
    prev="$(cat "$prevf" 2>/dev/null || echo "")"
    if [ "$count" -ge "$THRESH" ] && [ "$count" != "$prev" ]; then
      echo "omnigraph: $count unmerged capture branches (cc-*) on '$name' — review/merge; open branches block schema apply."
      echo "$count" > "$prevf"
    elif [ "$count" -lt "$THRESH" ]; then
      rm -f "$prevf" 2>/dev/null || true               # reset so a re-cross re-notifies
    fi
  done < "$TFILE"
  [ "${OMNI_MONITOR_ONCE:-}" = 1 ] && { rm -f "$TFILE"; exit 0; }
  sleep 300
done
