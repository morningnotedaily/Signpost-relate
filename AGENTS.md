## relate

relate, the embedded Cypher graph database (relatedb.ai).

- Install: `pip install relate-db` (the import is `import relate`)
- Open a store: `relate.connect("data/signpost.rl", read_only=True)`
- Query: `db.execute("MATCH (n) RETURN count(n) AS n")` — parameters as `{"name": value}`
- Reads are enough for this repo. Rebuilding the store is `python -m signpost.cli seed`.

## signpost

- `python -m signpost.cli context T-101 --budget 1200` prints a context pack.
- `python -m signpost.cli serve` runs the UI on http://127.0.0.1:8777.
- Ranking weights and the traversal live in `signpost/graph.py`.
