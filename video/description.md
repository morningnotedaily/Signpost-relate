# YouTube upload — Signpost demo

**File:** `work/relate-hackathon/video/signpost-demo.mp4` (58 s, 1600×1000, 4.2 MB, silent)

**Title**

Signpost — the context graph your coding agent reads first (Relate by Neo4j Hackathon 2026)

**Visibility:** Unlisted or Public (both are fine for judges; Private is not — the rules
require the video to be watchable without a login).

**Description**

```
A coding agent about to change a service reads the wrong thing: the ADR that was
superseded three months ago, the runbook for a service that no longer exists. Signpost is a
Relate graph of a codebase's memory — decisions, incidents, docs, owners and the services
they hang off — and it answers one question well: what should I read before I touch this,
and what is no longer true?

The pack is ranked by graph paths, not keyword overlap. Every item carries the path that
pulled it in (ADR-031 --ABOUT--> checkout-api <-TARGETS- T-101). Superseded decisions are
withheld and reported with the decision that replaced them; docs that still cite a dead
decision are flagged.

Everything runs locally: relate 1.6.0 embedded in Python, one .rl file, plain Cypher, no
LLM call, no API keys, no network.

0:00 one task, four years of decisions behind it
0:06 the pack, and the path behind every item
0:12 keyword search still returns the dead decisions
0:19 the pack is a token budget
0:27 another task, same engine
0:44 the same pack on stdout

Code: https://github.com/morningnotedaily/Signpost-relate
Built with relate by Neo4j (relatedb.ai), Python, vanilla JS.

Relate by Neo4j Hackathon 2026 — "Context, connected".
```

**Tags**

relate, neo4j, graph database, ai agents, context engineering, coding agents, developer tools, devpost, hackathon

**Thumbnail (optional):** `work/relate-hackathon/video/intro.png` (1600×1000). If YouTube
asks for 1280×720, the same image works.
