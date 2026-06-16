#!/usr/bin/env bash
# Re-vendor the canonical `omnigraph` agent skill from the ModernRelay/omnigraph
# repo (skills/omnigraph) into this plugin as a real copy — marketplace installs are
# cache-copied, so a symlink to an external repo would not survive — then trim the
# always-on description.
#
# The skill lives in the omnigraph repo (not the cookbooks) so it tracks the CLI
# (RFC-011/012 land with the code). We read it from origin/main via `git archive`,
# which never touches the clone's working tree.
#
# Usage: scripts/sync-skill.sh [path-to-omnigraph-repo] [git-ref]
#        OMNIGRAPH_REPO=/path/to/omnigraph scripts/sync-skill.sh
set -euo pipefail
PLUGIN_DIR="$(cd "$(dirname "$0")/.." && pwd)"
REPO="${1:-${OMNIGRAPH_REPO:-$HOME/conductor/repos/omnigraph}}"
REF="${2:-origin/main}"

if [ ! -d "${REPO}/.git" ]; then
  echo "usage: sync-skill.sh <path-to-omnigraph-repo> [ref]   (or set OMNIGRAPH_REPO)" >&2
  echo "       expected a git checkout of ModernRelay/omnigraph at ${REPO}" >&2
  exit 1
fi

DST="${PLUGIN_DIR}/skills/omnigraph"

# Freshen the ref we read from (best-effort; archive reads the ref, not the work tree).
git -C "${REPO}" fetch -q origin main || echo "warning: could not fetch origin/main; using local ${REF}" >&2

if ! git -C "${REPO}" rev-parse -q --verify "${REF}:skills/omnigraph" >/dev/null 2>&1; then
  echo "error: ${REF}:skills/omnigraph not found in ${REPO}" >&2
  exit 1
fi

rm -rf "${DST}" "${PLUGIN_DIR}/skills/omnigraph-best-practices"   # drop old + any prior name
git -C "${REPO}" archive "${REF}" skills/omnigraph | tar -x -C "${PLUGIN_DIR}"
cp "${PLUGIN_DIR}/LICENSE" "${DST}/LICENSE" 2>/dev/null || true   # skill frontmatter references a LICENSE
python3 "${PLUGIN_DIR}/scripts/terse_description.py" "${DST}/SKILL.md"

ver="$(sed -n 's/^[[:space:]]*version:[[:space:]]*"\{0,1\}\([^"]*\)"\{0,1\}/\1/p' "${DST}/SKILL.md" | head -1)"
echo "synced omnigraph skill (version ${ver:-unknown}) from ${REPO}@${REF}:skills/omnigraph"
echo "  -> ${DST} (description trimmed for always-on cost)"
