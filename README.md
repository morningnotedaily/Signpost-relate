# Signpost

**The context graph your coding agent reads before it changes code.**

Signpost turns a codebase's memory — decisions (ADRs), incidents, docs, owners and the
services they hang off — into a **Relate** graph, and answers one question well:

> *"I'm about to change this. What should I read, and what is no longer true?"*

It ships a context pack: a ranked, token-budgeted reading list where every item carries the
path that pulled it in, and where superseded decisions are **withheld** and reported with the
decision that replaced them. It runs as a CLI and as a small local web UI; the whole backend is
`relate` embedded in a Python process, with the graph in one `.rl` file.

![Signpost, context pack for T-101](docs/screenshots/overview.png)

---

## Use case

Every team has a knowledge base that is *topically* searchable and *historically* wrong.
A vector search over docs returns the ADR from February that was superseded in June, the
runbook that still describes a service you deleted, and the postmortem that explains why the
current rule exists — all with equal confidence. An agent handed that context will follow a
dead decision and re-introduce a bug the team already paid for.

The relationships are what settle it:

- a decision is **about** a service, and another decision **supersedes** it;
- an incident **affected** a service and **led to** the decision that fixed it;
- a doc **documents** a service and **mentions** a decision (maybe an old one);
- a person **owns** the service and **authored** the decision;
- a task **targets** the service the engineer is about to touch.

Signpost walks those edges from the task, ranks what it reaches, and makes staleness a
first-class outcome instead of a footnote.

Who benefits:

- **Coding agents** get a deterministic, auditable context pack (no embeddings, no model call,
  no API key) of the handful of things that actually govern a change, with reasons.
- **New engineers** get the same pack on day one, plus the owner to ask.
- **Reviewers** get the supersession chain: *this doc still cites ADR-014, which ADR-031 replaced.*

Six example tasks ship with the store (duplicate charges, proration, month-end invoices, lost
refund webhooks, key rotation, ledger backfill). Any task can be added by writing one `Task`
node and its `TARGETS` edges.

## How it uses Relate

**Mode: single file** — `data/signpost.rl`.

**Why this mode**

- Judges and reviewers get **one artifact** to inspect: `relate -d data/signpost.rl "MATCH …"`.
  Nothing to start, nothing to restore, no fixtures to load.
- The app opens it **read-only** (`relate.connect(path, read_only=True)`), so serving the UI can
  never mutate the graph a reviewer is inspecting. Writes happen only in the seed step, which
  builds the file and closes it.
- In-memory was rejected because the graph would vanish when the process stops and there would be
  nothing to inspect. A directory store was rejected because a single file is easier to copy,
  checksum and diff at this size (68 nodes / 156 edges, ~200 KB).
- Relate runs **inside** the Python process: the web server, the CLI and the tests all call
  `conn.execute(...)` directly — no Bolt, no HTTP, no server to babysit. `relate`'s row results,
  parameters and read-only open are the only database API the app uses.

**What the graph models**

| Node | Properties | Meaning |
| --- | --- | --- |
| `Task` | `id, title, summary` | A change someone is about to make |
| `Service` | `id, name, team, stack, criticality, status, summary` | A deployable piece of the system |
| `Decision` | `id, title, status, date, summary` | An ADR: `accepted`, `superseded`, `deprecated` |
| `Incident` | `id, title, severity, date, summary` | Something that happened in production |
| `Doc` | `id, title, path, updated, summary` | Runbook, postmortem, design note |
| `Person` | `id, name, role, team, tz` | Owner / author |

| Relationship | From → To | Used for |
| --- | --- | --- |
| `TARGETS` | Task → Service | the entry point of every traversal |
| `ABOUT` | Decision → Service | which service a decision governs |
| `SUPERSEDES` | Decision → Decision | the version chain (new → old) |
| `AFFECTED` | Incident → Service | blast radius of an incident |
| `LED_TO` | Incident → Decision | the rule an incident produced |
| `DOCUMENTS` | Doc → Service | what a doc is for |
| `MENTIONS` | Doc → Decision | which decisions a doc still cites |
| `OWNS` | Person → Service | who to ask |
| `AUTHORED` | Person → Decision / Doc | provenance |
| `DEPENDS_ON` | Service → Service | the neighbourhood beyond the target |

The traversal is one Cypher statement (`signpost/graph.py: TRAVERSE`):

```cypher
MATCH (t:Task {id: $task})-[:TARGETS]->(seed:Service)
MATCH p = (seed)-[*1..3]-(n)
WHERE NOT n:Task
  AND all(x IN nodes(p) WHERE NOT x:Task)
RETURN seed.id AS seed, n.id AS id, labels(n)[0] AS kind, properties(n) AS props,
       [x IN nodes(p) | x.id] AS node_ids,
       [r IN relationships(p) | [type(r), startNode(r).id, endNode(r).id]] AS rels
```

(`all(x IN nodes(p) WHERE NOT x:Task)` keeps a path from routing through another team's
ticket — a real bug in the first build, where "this decision → that task → my service" read
as a justification.)

Each returned path is scored in Python, path by path:

```
score = Π(edge weight) × hop decay × type prior × status × recency × topic match
```

- **edge weight** — how much a hop carries: `TARGETS 1.00`, `ABOUT 0.95`, `SUPERSEDES 0.95`,
  `AFFECTED 0.90`, `DOCUMENTS 0.88`, `LED_TO 0.86`, `MENTIONS 0.80`, `OWNS 0.62`,
  `AUTHORED 0.52`, `DEPENDS_ON 0.40`.
- **hop decay** — `0.82^(hops-1)`: a direct edge beats a detour.
- **type prior** — `Decision 1.00`, `Incident 0.92`, `Doc 0.86`, `Service 0.42`, `Person 0.30`.
- **status** — `accepted 1.00`, `proposed 0.70`, `deprecated 0.10`, `superseded 0.06`.
  This single multiplier is why a superseded ADR cannot outrank its successor even though it is
  closer to the service.
- **recency** — a gentle 0.86–1.00 by age.
- **topic match** — 0.36–1.45 from the words the engineer actually used (light stemming, no
  embeddings). Structure decides *what is connected*; words only break ties between equally
  connected nodes.

Candidates below a score of 0.30 are left out entirely — a short pack is better than a padded
one — and the rest are packed under a token budget, keeping the best path per node as their
justification. Items that do not fit the budget are returned as `trimmed`, not dropped silently.

### What it refuses to hand you

Three graph facts are reported separately instead of ranked:

1. **Superseded decisions** — reachable, but held out of the pack, with the successor that
   replaced them (`ADR-014 → ADR-031`).
2. **Stale documents** — a doc whose `MENTIONS` still points at a superseded decision, or whose
   `DOCUMENTS` target is a `deprecated` service, gets a `cites-superseded` /
   `documents-deprecated` flag on its card.
3. **Documentation gaps** — services one or two `DEPENDS_ON` hops from the target with no
   incoming `DOCUMENTS` edge are listed as `no docs`.

## Setup and run

Prerequisites: Python 3.9+, `pip`.

```bash
git clone https://github.com/morningnotedaily/Signpost-relate.git
cd signpost-relate
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt          # relate-db==1.6.0, nothing else
```

### A first result (30 seconds)

The store is committed, so you can query it before running the app:

```bash
python -m signpost.cli stats
python -m signpost.cli context T-101
```

`context T-101` prints the pack for *"Fix duplicate charges on checkout retries"*: the two
incidents that produced the rule, the postmortem, the current decision (`ADR-031`), the docs,
the owner, and a note that `ADR-014` is superseded by `ADR-031` and was withheld.

Other entry points:

```bash
python -m signpost.cli tasks                        # the six demo tasks
python -m signpost.cli context T-105 --budget 600   # tighter prompt budget
python -m signpost.cli context T-101 --markdown    # paste-ready pack for an agent prompt
python -m signpost.cli context T-101 --json        # the same pack as data
python -m signpost.cli keyword T-101               # what a keyword search would return
python -m signpost.cli serve --port 8777           # web UI at http://127.0.0.1:8777
```

### Web UI

```bash
python -m signpost.cli serve
# open http://127.0.0.1:8777
```

Pick a task on the left; the pack fills in. Click any card or graph node to trace its path in
**The walk** panel. Drag **Prompt budget** to watch items fall out of the pack. Press
**Compare with keyword search** to see the same task answered by word overlap — including the
superseded decisions it hands you anyway.

No JavaScript dependencies, no fonts fetched, no telemetry: two static files and a JSON API.

### Rebuild the graph (optional)

```bash
python -m signpost.cli seed          # rewrites data/signpost.rl from signpost/fixtures.py
```

The seed is deterministic and replaces the file, so the committed store and the seed script can
be compared by rebuilding and querying.

### Tests

```bash
python -m unittest discover -s tests -v
```

14 tests cover the store shape, ranking (the current decision is present, the superseded one is
not), budget behaviour, path explanations, stale-doc flags, owner lookup and the keyword
contrast. They build their own store in a temp directory, so they do not touch `data/`.

## Where the data lives

```
data/signpost.rl        the persistent Relate store (single file), committed
signpost/fixtures.py    the seed content, readable and diffable
```

Inspect it without the app:

```bash
pip install relate-db          # or the relate CLI: curl -sSfL https://relatedb.ai/install.sh | bash
python - <<'PY'
import relate
db = relate.connect("data/signpost.rl", read_only=True)
for row in db.execute("MATCH (n) RETURN labels(n)[0] AS kind, count(*) AS n ORDER BY n DESC"):
    print(dict(row))
PY
```

Or, with the CLI:

```bash
relate -d data/signpost.rl --read-only "MATCH (n) RETURN labels(n)[0] AS kind, count(*) AS n"
relate -d data/signpost.rl --read-only \
  "MATCH (new:Decision)-[:SUPERSEDES]->(old:Decision) RETURN new.id, old.id ORDER BY old.id"
relate -d data/signpost.rl --read-only \
  "MATCH (d:Doc)-[:MENTIONS]->(ad:Decision {status:'superseded'}) RETURN d.id, ad.id"
```

The third query is the stale-document report; it returns three docs, which is why the pack can
flag them.

## The six demo tasks

| Task | Targets | The interesting part |
| --- | --- | --- |
| T-101 Fix duplicate charges on checkout retries | checkout-api, payments-worker | two incidents, one failed fix (`ADR-014`) and the decision that replaced it |
| T-102 Add proration on mid-cycle upgrade | pricing-engine, invoice-renderer | the newest decision (`ADR-053`) outranks older invoice rules |
| T-103 Cut month-end invoice generation time | invoice-renderer | the incident (INC-131) and the checklist, not the pricing ADRs |
| T-104 Stop refund webhooks from being lost | webhook-dispatcher, payments-worker | at-least-once (`ADR-023`) + retry window (`ADR-033`) + the deprecated refunds service |
| T-105 Rotate auth signing keys without logging users out | auth-gateway | `ADR-052` first; the revoke incident explains the constraint |
| T-106 Backfill ledger entries | ledger-db, payments-worker | `ADR-045` (single-write + replay) beats the deprecated dual-write `ADR-040` |

## Screenshots

| | |
| --- | --- |
| ![Pack](docs/screenshots/overview.png) | ![Path traced](docs/screenshots/path.png) |
| A pack for T-101: incidents, postmortem, current decision, owners | Clicking a card traces its path through the graph |
| ![Keyword comparison](docs/screenshots/keyword.png) | ![Second task](docs/screenshots/auth.png) |
| The same task by keyword search: superseded decisions still returned | T-105: key rotation, ranked from the graph |

## Limits

- The fixture is a small, fictional product ("Lumen", a subscription billing platform) built to
  show the mechanism. Signpost is a working tool, not a crawler: it reads whatever `Task`,
  `Service`, `Decision`, `Incident`, `Doc` and `Person` nodes you put in the store.
- The traversal is bounded at three hops and 14 items by design — a context pack is a budget,
  not a search engine.
- Topic matching is lexical (with light stemming) on purpose: it is deterministic, offline and
  auditable. It is a tie-breaker, not the ranking.
- One writer per store is Relate's model; the app only reads, so this never comes up. Rebuilding
  the store is a stop-the-world seed step.

## AI assistance

The code, fixtures and documentation were written with an AI coding assistant (Claude) and
reviewed and run by the author. No AI is used at runtime: no LLM call, no embedding service, no
API key, no network access. The graph ranking is plain arithmetic over Relate query results.

## Third-party

- [relate-db](https://relatedb.ai) (Apache-2.0) — the embedded graph engine.
- No other runtime dependencies. The UI is hand-written HTML/CSS/JS.

## License

MIT — see [LICENSE](LICENSE).
