#!/usr/bin/env bash
# Re-vendor skills/omnigraph-best-practices from the omnigraph-cookbooks repo into
# this plugin as a real copy (marketplace installs are cache-copied — a symlink to
# the cookbooks repo would not survive), then trim the always-on description.
#
# Usage: scripts/sync-skill.sh [path-to-omnigraph-cookbooks]
#        OMNIGRAPH_COOKBOOKS=/path/to/omnigraph-cookbooks scripts/sync-skill.sh
set -euo pipefail
PLUGIN_DIR="$(cd "$(dirname "$0")/.." && pwd)"
COOKBOOKS="${1:-${OMNIGRAPH_COOKBOOKS:-}}"

if [ -z "${COOKBOOKS}" ] || [ ! -d "${COOKBOOKS}/skills/omnigraph-best-practices" ]; then
  echo "usage: sync-skill.sh <path-to-omnigraph-cookbooks>  (or set OMNIGRAPH_COOKBOOKS)" >&2
  echo "       expected <path>/skills/omnigraph-best-practices to exist" >&2
  exit 1
fi

SRC="${COOKBOOKS}/skills/omnigraph-best-practices"
DST="${PLUGIN_DIR}/skills/omnigraph-best-practices"

rm -rf "${DST}"
cp -R "${SRC}" "${DST}"
cp "${COOKBOOKS}/LICENSE" "${DST}/LICENSE" 2>/dev/null || true
python3 "${PLUGIN_DIR}/scripts/terse_description.py" "${DST}/SKILL.md"

ver="$(grep -E '^\s*version:' "${DST}/SKILL.md" | head -1 | sed 's/.*version:[[:space:]]*//; s/"//g' || true)"
echo "synced omnigraph-best-practices (skill version ${ver:-unknown}) from ${SRC}"
echo "  -> ${DST} (description trimmed for always-on cost)"
