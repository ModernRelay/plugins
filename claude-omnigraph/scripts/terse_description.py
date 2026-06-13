#!/usr/bin/env python3
"""Rewrite a vendored SKILL.md's frontmatter `description:` to the terse,
plugin-specific variant. The cookbooks repo keeps a rich description (good for
`npx skills add` discovery); inside the plugin the description is always-on token
cost every session at user scope, so we trim it here on every re-sync.

Usage: terse_description.py <path-to-SKILL.md>
"""
import re
import sys

TERSE = (
    "Operate an Omnigraph graph database well (CLI + .pg schemas + .gq queries). "
    "Use whenever you see `omnigraph` commands (query/mutate/load/schema/lint/branch/login/cluster), "
    ".pg or .gq files, a cluster.yaml / omnigraph.yaml / ~/.omnigraph/config.yaml, S3 graph URIs, "
    "bearer-authed graph endpoints, or 504s. Covers the two 0.7.0 config surfaces "
    "(team cluster.yaml + operator ~/.omnigraph/config.yaml), schema plan/apply, query linting, "
    "data writes (mutate; load --mode/--from), branches, embeddings, Cedar policy, and "
    "remote-write verification. Read before any schema apply, load, .pg/.gq edit, or remote write."
)


def main(path):
    with open(path, "r", encoding="utf-8") as f:
        lines = f.readlines()
    # operate only inside the first frontmatter block (--- ... ---)
    if not lines or lines[0].strip() != "---":
        print("no frontmatter; skipping", file=sys.stderr)
        return 1
    end = next((i for i in range(1, len(lines)) if lines[i].strip() == "---"), None)
    if end is None:
        print("unterminated frontmatter; skipping", file=sys.stderr)
        return 1
    for i in range(1, end):
        if re.match(r"^description:\s", lines[i]):
            lines[i] = "description: %s\n" % TERSE
            with open(path, "w", encoding="utf-8") as f:
                f.writelines(lines)
            return 0
    print("no description line found; skipping", file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]) if len(sys.argv) > 1 else 1)
