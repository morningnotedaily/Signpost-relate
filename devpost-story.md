## Inspiration

Every team I have worked with has the same knowledge base: a folder of ADRs, a runbook, three
postmortems, a wiki nobody updates. Search it and you get an answer that is *topically* right
and *historically* wrong — the decision from February that June replaced, the runbook for the
service that was merged away, the postmortem that explains why the current rule exists.

An agent handed that context will confidently re-introduce a bug the team already paid for.

I wanted a context pack, not a search result: the handful of things that actually govern a
change, each with the reason it was included, and an explicit list of what is **no longer true**.
That is a graph problem, not a similarity problem. A decision is *about* a service; another
decision *supersedes* it; an incident *affected* the service and *led to* the decision that
fixed it. Those edges decide relevance, and they decide staleness.

## What it does

Signpost stores a codebase's memory as a Relate graph — `Task`, `Service`, `Decision`,
`Incident`, `Doc`, `Person`, joined by `TARGETS`, `ABOUT`, `SUPERSEDES`, `AFFECTED`, `LED_TO`,
`DOCUMENTS`, `MENTIONS`, `OWNS`, `AUTHORED`, `DEPENDS_ON` — and answers:

> *"I'm about to change this. What should I read, and what is no longer true?"*

For the task *"Fix duplicate charges on checkout retries"* it returns:

1. **INC-108** — duplicate charges after a client retry storm (sev1, Feb 2026)
2. **INC-117** — duplicate charges again, this time with an empty key (sev1, May 2026)
3. **DOC-incident-review** — the postmortem, flagged: *still cites ADR-014*
4. **ADR-031** — derive idempotency keys server-side (accepted, Jun 2026)
5. **DOC-idempotency** — idempotency keys, end to end
6. the owners to ask, the doc gaps in the neighbouring services

…and it **withholds ADR-014**, the client-generated idempotency key decision that INC-108
produced and ADR-031 replaced, reporting it separately: *"ADR-014 is superseded by ADR-031."*

Every item carries its path:

```
ADR-031 --ABOUT--> checkout-api <--TARGETS-- T-101
```

so a reviewer (or an agent) can see *why* it is in the pack instead of trusting a score.

Three surfaces, one engine:

- `python -m signpost.cli context T-101 --budget 1200` — a pack in the terminal
- `--markdown` — the same pack, paste-ready for an agent prompt
- `python -m signpost.cli serve` — a local web UI: tasks, pack, token-budget slider, the
  traversed graph ("The walk"), and a **Compare with keyword search** view that shows what a
  similarity search would have handed you — including the dead decisions.

## How I built it

**Relate in single-file mode** (`data/signpost.rl`), embedded in the Python process with
`relate-db`. No server, no Bolt, no HTTP: `relate.connect(path, read_only=True)` and
`conn.execute(...)` are the entire database layer. One file means a judge can inspect exactly
what the app read:

```bash
relate -d data/signpost.rl --read-only \
  "MATCH (d:Doc)-[:MENTIONS]->(ad:Decision {status:'superseded'}) RETURN d.id, ad.id"
```

The ranking is one Cypher traversal and a few lines of arithmetic:

```cypher
MATCH (t:Task {id: $task})-[:TARGETS]->(seed:Service)
MATCH p = (seed)-[*1..3]-(n)
WHERE NOT n:Task AND all(x IN nodes(p) WHERE NOT x:Task)
RETURN seed.id, n.id, labels(n)[0], properties(n),
       [x IN nodes(p) | x.id], [r IN relationships(p) | [type(r), startNode(r).id, endNode(r).id]]
```

Each path is scored as

```
edge weights × 0.82^(hops-1) × type prior × status × recency × topic match
```

The **status** multiplier is the heart of it: a superseded decision is worth 0.06 against 1.00
for an accepted one, so no amount of lexical similarity lets a dead decision outrank its
successor. The topic match (0.36–1.45, light stemming, no embeddings) only breaks ties between
nodes the graph already considers connected. Candidates below 0.30 are dropped — a short pack
is better than a padded one — and the rest are packed under a token budget, with the best path
per node kept as its justification.

Everything is deterministic and offline: no model call, no API key, no network at runtime.

## Challenges

- **Making staleness a first-class result.** The first version ranked the superseded ADR highly
  because it was one hop from the service and full of matching words — exactly what a vector
  search does. Fixing it was not a threshold but a model: `SUPERSEDES` had to be an edge the
  traversal walks, and status had to multiply the score.
- **Not letting the graph lie by association.** Early packs were padded with decisions about
  every service two `DEPENDS_ON` hops away. Lowering the dependency weight, decaying per hop and
  dropping candidates under 0.30 turned 14 mediocre items into 8 that an engineer would accept.
- **Paths that stop making sense.** A traversal through another `Task` node produced a "why"
  chain that read *this decision → another team's ticket → my service*. The Cypher now refuses
  any path that passes through a task.
- **Explaining a score.** A number is not a reason. Each item shows the actual chain, with edge
  directions, and the UI draws the same path on the graph.

## What I learned

Relate's single-file store plus in-process queries make a graph cheap enough to keep in a repo
next to the code it describes — and cheap enough to open read-only in every request. The part
that mattered most was not the engine but the **model**: once supersession was an edge, "what is
still true" became a query instead of a guess.

## What's next

- Importers for the artifacts teams already have (ADRs in git, Jira/Linear incidents, Notion docs)
- An MCP surface so an agent can ask for a pack directly inside its own loop
- A "contradiction" query: two current decisions about the same service that disagree

## Built with

`relate` (Relate by Neo4j 1.6.0, embedded via `relate-db`), Cypher, Python 3 (standard library
only: `http.server` for the UI), vanilla JavaScript/SVG, HTML/CSS.

## AI assistance

The code, fixtures and docs were written with an AI coding assistant (Claude) and reviewed,
run and tested by me. No AI is used at runtime: no LLM call, no embedding service, no API key.
