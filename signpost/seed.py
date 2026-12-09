"""Build the Signpost store: one .rl file with the demo graph.

    python -m signpost.seed [--out data/signpost.rl]

The seed is deterministic.  Running it replaces the store file, which is the
persistent artifact committed to the repository.
"""

from __future__ import annotations

import argparse
import os
import sys

import relate

from . import fixtures

LABELS = [
    ("Service", fixtures.SERVICES),
    ("Decision", fixtures.DECISIONS),
    ("Incident", fixtures.INCIDENTS),
    ("Doc", fixtures.DOCS),
    ("Person", fixtures.PEOPLE),
    ("Task", fixtures.TASKS),
]

# Relationship types used by the fixture; seeding rejects anything else so a typo
# cannot create a silently different graph.
EDGE_TYPES = {
    "DEPENDS_ON",
    "ABOUT",
    "SUPERSEDES",
    "AFFECTED",
    "LED_TO",
    "DOCUMENTS",
    "MENTIONS",
    "OWNS",
    "AUTHORED",
    "TARGETS",
}


def seed(out: str = "data/signpost.rl", verbose: bool = True) -> dict:
    if os.path.exists(out):
        os.remove(out)
    parent = os.path.dirname(out)
    if parent:
        os.makedirs(parent, exist_ok=True)

    conn = relate.connect(out)
    counts = {"nodes": 0, "relationships": 0}
    try:
        for label, rows in LABELS:
            for row in rows:
                conn.execute(f"CREATE (n:{label} $props)", {"props": dict(row)})
                counts["nodes"] += 1

        for rel_type, src, dst in fixtures.EDGES:
            if rel_type not in EDGE_TYPES:
                raise ValueError(f"unknown relationship type: {rel_type}")
            cur = conn.execute(
                f"MATCH (a {{id: $src}}), (b {{id: $dst}}) "
                f"CREATE (a)-[:{rel_type}]->(b)",
                {"src": src, "dst": dst},
            )
            if cur.stats["relationships_created"] != 1:
                raise ValueError(f"edge not created: {rel_type} {src}->{dst}")
            counts["relationships"] += 1

        # Uniqueness is a property of the fixture, not of the engine: verify it.
        dup = list(
            conn.execute(
                "MATCH (n) WITH n.id AS id, count(*) AS c WHERE c > 1 RETURN id, c"
            )
        )
        if dup:
            raise ValueError(f"duplicate ids: {dup}")
    finally:
        conn.close()

    if verbose:
        print(f"wrote {out}: {counts['nodes']} nodes, {counts['relationships']} relationships")
    return counts


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Build the Signpost demo store.")
    parser.add_argument("--out", default="data/signpost.rl", help="store path (.rl file)")
    args = parser.parse_args(argv)
    seed(args.out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
