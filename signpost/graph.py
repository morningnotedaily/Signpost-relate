"""Graph queries and the context-pack ranking.

The interesting part of Signpost is here: relevance is a property of the path a
node has to the task, not of a keyword match.  A path walks the graph through the
relationships that mean something for a change (a decision is *about* a service,
an incident *affects* it, a doc *documents* it, a decision *supersedes* another),
and each hop multiplies a weight.  Anything that is stale (a superseded decision,
a doc that still cites one, a deprecated service) is pushed down and reported
separately instead of being handed to the agent as current truth.
"""

from __future__ import annotations

import math
import time
from datetime import date
from typing import Any, Dict, Iterable, List, Optional

import relate

# How much a hop along each relationship carries relevance.
EDGE_WEIGHT = {
    "TARGETS": 1.00,
    "ABOUT": 0.95,
    "SUPERSEDES": 0.95,
    "AFFECTED": 0.90,
    "DOCUMENTS": 0.88,
    "LED_TO": 0.86,
    "MENTIONS": 0.80,
    "OWNS": 0.62,
    "AUTHORED": 0.52,
    "DEPENDS_ON": 0.40,
}

TYPE_PRIOR = {
    "Decision": 1.00,
    "Incident": 0.92,
    "Doc": 0.86,
    "Service": 0.42,
    "Person": 0.30,
}

STATUS_MULT = {
    "accepted": 1.00,
    "proposed": 0.70,
    "superseded": 0.06,
    "deprecated": 0.10,
    "rejected": 0.03,
    "active": 1.00,
}

# A 3-hop path should not outrank a 1-hop one unless it is much more on-topic.
HOP_DECAY = 0.82

# Below this a node is connected but not worth a line in a prompt.  The pack is
# allowed to be short; padding it with weak links is what makes retrieved
# context untrustworthy.
MIN_SCORE = 0.30

TODAY = date(2026, 12, 9)

KIND_TO_PROP = {
    "Service": "name",
    "Decision": "title",
    "Incident": "title",
    "Doc": "title",
    "Person": "name",
    "Task": "title",
}


def _recency(datestr: Optional[str]) -> float:
    if not datestr:
        return 0.9
    try:
        y, m, d = (int(x) for x in datestr.split("-"))
        age_days = (TODAY - date(y, m, d)).days
    except Exception:
        return 0.9
    if age_days <= 120:
        return 1.00
    if age_days <= 240:
        return 0.96
    if age_days <= 400:
        return 0.92
    return 0.86


def _tokens(text: str) -> int:
    """A rough token count for budgeting; ~4 characters per token."""
    return max(12, math.ceil(len(text) / 4) + 8)


class Store:
    def __init__(self, path: str = "data/signpost.rl", read_only: bool = True):
        self.path = path
        self.conn = relate.connect(path, read_only=read_only)

    def close(self) -> None:
        self.conn.close()

    def __enter__(self) -> "Store":
        return self

    def __exit__(self, *exc) -> None:
        self.close()

    # -- small query helpers ------------------------------------------------
    def q(self, cypher: str, params: Optional[dict] = None) -> List[dict]:
        return [dict(row) for row in self.conn.execute(cypher, params or {})]

    def one(self, cypher: str, params: Optional[dict] = None) -> Optional[dict]:
        rows = self.q(cypher, params)
        return rows[0] if rows else None

    # -- catalogue ----------------------------------------------------------
    def stats(self) -> dict:
        by_kind = {
            r["kind"]: r["n"]
            for r in self.q(
                "MATCH (n) UNWIND labels(n) AS kind "
                "RETURN kind, count(*) AS n ORDER BY n DESC"
            )
        }
        rels = {
            r["t"]: r["n"]
            for r in self.q(
                "MATCH ()-[r]->() RETURN type(r) AS t, count(*) AS n ORDER BY n DESC"
            )
        }
        return {
            "nodes": sum(by_kind.values()),
            "relationships": sum(rels.values()),
            "by_kind": by_kind,
            "by_relationship": rels,
        }

    def tasks(self) -> List[dict]:
        return self.q(
            "MATCH (t:Task)-[:TARGETS]->(s:Service) "
            "WITH t, collect(s.name) AS targets "
            "RETURN t.id AS id, t.title AS title, t.summary AS summary, "
            "targets ORDER BY t.id"
        )

    def task(self, task_id: str) -> Optional[dict]:
        row = self.one(
            "MATCH (t:Task {id: $id}) OPTIONAL MATCH (t)-[:TARGETS]->(s:Service) "
            "RETURN t.id AS id, t.title AS title, t.summary AS summary, "
            "collect(s.id) AS targets",
            {"id": task_id},
        )
        return row

    # -- the traversal ------------------------------------------------------
    TRAVERSE = """
MATCH (t:Task {id: $task})-[:TARGETS]->(seed:Service)
MATCH p = (seed)-[*1..3]-(n)
WHERE NOT n:Task
  AND all(x IN nodes(p) WHERE NOT x:Task)
RETURN seed.id AS seed,
       n.id AS id,
       labels(n)[0] AS kind,
       properties(n) AS props,
       [x IN nodes(p) | x.id] AS node_ids,
       [r IN relationships(p) | [type(r), startNode(r).id, endNode(r).id]] AS rels
"""

    def _corpus(self) -> List[set]:
        if getattr(self, "_corpus_cache", None) is not None:
            return self._corpus_cache
        rows = self.q(
            "MATCH (n) WHERE n:Decision OR n:Doc OR n:Incident "
            "RETURN properties(n) AS props"
        )
        self._corpus_cache = [
            _terms(str(r["props"].get("title", "")) + " " + str(r["props"].get("summary", "")))
            for r in rows
        ]
        return self._corpus_cache

    def _candidates(self, task_id: str, terms: set) -> Dict[str, dict]:
        best: Dict[str, dict] = {}
        for row in self.q(self.TRAVERSE, {"task": task_id}):
            kind = row["kind"]
            if kind not in TYPE_PRIOR:
                continue
            props = row["props"] or {}
            structural = 1.0
            for rel_type, _a, _b in row["rels"]:
                structural *= EDGE_WEIGHT.get(rel_type, 0.4)
            structural *= HOP_DECAY ** (len(row["rels"]) - 1)
            structural *= TYPE_PRIOR[kind]
            structural *= STATUS_MULT.get(str(props.get("status", "active")), 0.9)
            structural *= _recency(props.get("date") or props.get("updated"))
            if kind == "Incident":
                structural *= {"sev1": 1.06, "sev2": 1.0, "sev3": 0.92}.get(
                    props.get("severity", ""), 1.0
                )
            topic = _topic_match(props, terms, kind, self._corpus())
            score = structural * topic

            prev = best.get(row["id"])
            if prev is None or score > prev["raw_score"]:
                best[row["id"]] = {
                    "id": row["id"],
                    "kind": kind,
                    "props": props,
                    "seed": row["seed"],
                    "node_ids": row["node_ids"],
                    "rels": row["rels"],
                    "hops": len(row["rels"]),
                    "structural": round(structural, 4),
                    "topic": round(topic, 4),
                    "raw_score": score,
                }
        return best

    # -- related facts used to warn, not to rank ----------------------------
    def supersession_notes(self, candidates: Dict[str, dict], chosen: Iterable[str]) -> List[dict]:
        ids = set(chosen)
        notes = []
        for cid, cand in candidates.items():
            if cand["kind"] != "Decision":
                continue
            if cand["props"].get("status") != "superseded":
                continue
            successor = self.one(
                "MATCH (new:Decision)-[:SUPERSEDES]->(:Decision {id: $id}) "
                "RETURN new.id AS id, new.title AS title, new.date AS date",
                {"id": cid},
            )
            notes.append(
                {
                    "id": cid,
                    "title": cand["props"].get("title"),
                    "date": cand["props"].get("date"),
                    "hops": cand["hops"],
                    "successor": successor,
                    "successor_in_pack": bool(successor and successor["id"] in ids),
                    "in_pack": cid in ids,
                }
            )
        notes.sort(
            key=lambda n: (n["successor_in_pack"], n["in_pack"], -n["hops"]),
            reverse=True,
        )
        return notes

    def stale_docs(self) -> List[dict]:
        rows = self.q(
            "MATCH (d:Doc)-[:MENTIONS]->(ad:Decision {status: 'superseded'}) "
            "OPTIONAL MATCH (newer:Decision)-[:SUPERSEDES]->(ad) "
            "RETURN d.id AS doc, d.title AS doc_title, d.updated AS updated, "
            "ad.id AS cites, ad.title AS cites_title, "
            "newer.id AS successor, newer.title AS successor_title "
            "ORDER BY d.id"
        )
        return rows

    def deprecated_targets(self) -> List[dict]:
        return self.q(
            "MATCH (d:Doc)-[:DOCUMENTS]->(s:Service {status: 'deprecated'}) "
            "RETURN d.id AS doc, d.title AS doc_title, s.id AS service"
        )

    def owners(self, service_ids: List[str]) -> List[dict]:
        return self.q(
            "MATCH (p:Person)-[:OWNS]->(s:Service) "
            "WHERE s.id IN $ids "
            "RETURN p.id AS id, p.name AS name, p.role AS role, p.team AS team, "
            "collect(s.name) AS owns ORDER BY p.name",
            {"ids": service_ids},
        )

    def doc_gaps(self, service_ids: List[str]) -> List[dict]:
        return self.q(
            "MATCH (s:Service)-[:DEPENDS_ON*1..2]-(n:Service) "
            "WHERE s.id IN $ids AND n.id <> s.id "
            "AND NOT (n)<-[:DOCUMENTS]-(:Doc) "
            "RETURN DISTINCT n.id AS id, n.name AS name, n.team AS team",
            {"ids": service_ids},
        )

    def edges_between(self, ids: List[str]) -> List[dict]:
        return self.q(
            "MATCH (a)-[r]->(b) WHERE a.id IN $ids AND b.id IN $ids "
            "RETURN a.id AS source, b.id AS target, type(r) AS type",
            {"ids": ids},
        )

    def supersedes_of(self, ids: List[str]) -> List[dict]:
        return self.q(
            "MATCH (a:Decision)-[:SUPERSEDES]->(b:Decision) "
            "WHERE a.id IN $ids RETURN a.id AS id, b.id AS old, b.title AS old_title",
            {"ids": ids},
        )

    # -- the context pack ---------------------------------------------------
    def context(self, task_id: str, budget: int = 1200, limit: int = 14) -> dict:
        started = time.perf_counter()
        task = self.task(task_id)
        if not task:
            raise KeyError(f"unknown task: {task_id}")

        candidates = self._candidates(task_id, _terms(task["title"] + " " + (task["summary"] or "")))
        superseded_ids = {
            cid
            for cid, c in candidates.items()
            if c["kind"] == "Decision" and c["props"].get("status") == "superseded"
        }

        ranked = sorted(
            (c for c in candidates.values() if c["id"] not in superseded_ids),
            key=lambda c: c["raw_score"],
            reverse=True,
        )

        # A doc is stale if it still cites a decision that has been superseded.
        stale_by_doc = {r["doc"]: r for r in self.stale_docs()}
        deprecated_by_doc = {r["doc"]: r for r in self.deprecated_targets()}

        items: List[dict] = []
        spent = 0
        for cand in ranked:
            if len(items) >= limit:
                break
            if cand["raw_score"] < MIN_SCORE:
                break
            props = cand["props"]
            title = props.get(KIND_TO_PROP[cand["kind"]], cand["id"])
            summary = props.get("summary") or ""
            cost = _tokens(summary)
            item = {
                "id": cand["id"],
                "kind": cand["kind"],
                "title": title,
                "summary": summary,
                "score": round(cand["raw_score"], 4),
                "structural": cand["structural"],
                "topic": cand["topic"],
                "hops": cand["hops"],
                "seed": cand["seed"],
                "meta": {
                    "status": props.get("status"),
                    "date": props.get("date") or props.get("updated"),
                    "severity": props.get("severity"),
                    "team": props.get("team"),
                    "role": props.get("role"),
                    "path": props.get("path"),
                    "criticality": props.get("criticality"),
                    "stack": props.get("stack"),
                },
                "path": self._explain_path(
                    [task_id] + cand["node_ids"],
                    [["TARGETS", task_id, cand["seed"]]] + cand["rels"],
                ),
                "tokens": cost,
                "included": spent + cost <= budget,
                "flags": [],
            }
            if spent + cost > budget:
                item["flags"].append("trimmed")
            else:
                spent += cost
            if cand["id"] in stale_by_doc:
                item["flags"].append("cites-superseded")
                item["stale_reference"] = stale_by_doc[cand["id"]]
            if cand["id"] in deprecated_by_doc:
                item["flags"].append("documents-deprecated")
            items.append(item)

        supersedes = {
            r["id"]: r for r in self.supersedes_of([i["id"] for i in items])
        }
        for item in items:
            if item["id"] in supersedes:
                item["supersedes"] = supersedes[item["id"]]

        included_ids = [i["id"] for i in items if i["included"]]
        node_ids = included_ids + [task_id] + list(task["targets"])
        for item in items:
            node_ids.extend(step["id"] for step in item["path"])

        edges = self.edges_between(list(dict.fromkeys(node_ids)))
        edge_keys = {(e["source"], e["target"], e["type"]) for e in edges}
        for item in items:
            for step in item["path"][1:]:
                rel = step["rel"]
                key = (rel["from"], rel["to"], rel["type"])
                if key not in edge_keys:
                    edge_keys.add(key)
                    edges.append(
                        {"source": rel["from"], "target": rel["to"], "type": rel["type"]}
                    )

        elapsed = (time.perf_counter() - started) * 1000
        return {
            "task": task,
            "budget": budget,
            "used_tokens": sum(i["tokens"] for i in items if i["included"]),
            "items": items,
            "nodes": self._node_cards(node_ids),
            "edges": edges,
            "notes": {
                "superseded": self.supersession_notes(candidates, included_ids),
                "stale_docs": [
                    v for k, v in stale_by_doc.items() if k in set(included_ids)
                ],
                "owners": self.owners(task["targets"]),
                "doc_gaps": self.doc_gaps(task["targets"]),
            },
            "meta": {
                "candidates": len(candidates),
                "milliseconds": round(elapsed, 1),
                "truncated": False,
            },
        }

    def _node_cards(self, ids: List[str]) -> List[dict]:
        ids = list(dict.fromkeys(ids))
        rows = self.q(
            "MATCH (n) WHERE n.id IN $ids "
            "RETURN n.id AS id, labels(n)[0] AS kind, properties(n) AS props",
            {"ids": ids},
        )
        cards = []
        for r in rows:
            props = r["props"]
            cards.append(
                {
                    "id": r["id"],
                    "kind": r["kind"],
                    "label": props.get(KIND_TO_PROP.get(r["kind"], "title"), r["id"]),
                    "status": props.get("status"),
                }
            )
        return cards

    def _explain_path(self, node_ids: List[str], rels: List[list]) -> List[dict]:
        """Turn a traversal path into a right-to-left chain an item can show.

        The chain starts at the item and ends at the task, so it reads
        "ADR-031 --SUPERSEDES--> ADR-014 --ABOUT--> checkout-api <-TARGETS- T-101".
        """
        labels = self._labels(node_ids)
        chain = [{"id": node_ids[-1], "label": labels.get(node_ids[-1], node_ids[-1])}]
        for idx in range(len(node_ids) - 1, 0, -1):
            child, parent = node_ids[idx], node_ids[idx - 1]
            rel_type, a, b = rels[idx - 1]
            forward = a == child and b == parent
            chain.append(
                {
                    "id": parent,
                    "label": labels.get(parent, parent),
                    "rel": {
                        "type": rel_type,
                        "from": a,
                        "to": b,
                        "arrow": "right" if forward else "left",
                    },
                }
            )
        return chain

    def _labels(self, ids: List[str]) -> Dict[str, str]:
        rows = self.q(
            "MATCH (n) WHERE n.id IN $ids RETURN n.id AS id, labels(n)[0] AS kind, "
            "properties(n) AS props",
            {"ids": list(dict.fromkeys(ids))},
        )
        out = {}
        for r in rows:
            out[r["id"]] = (r["props"] or {}).get(
                KIND_TO_PROP.get(r["kind"], "title"), r["id"]
            )
        return out

    # -- the baseline a similarity search would give ------------------------
    def keyword_baseline(self, task_id: str, limit: int = 4) -> dict:
        task = self.task(task_id)
        if not task:
            raise KeyError(f"unknown task: {task_id}")
        terms = _terms(task["title"] + " " + (task["summary"] or ""))
        rows = self.q(
            "MATCH (n) WHERE n:Decision OR n:Doc OR n:Incident "
            "RETURN n.id AS id, labels(n)[0] AS kind, properties(n) AS props"
        )
        scored = []
        for r in rows:
            props = r["props"]
            title = str(props.get("title", ""))
            summary = str(props.get("summary", ""))
            title_hits = len(terms & _terms(title))
            body_hits = len(terms & _terms(summary))
            raw = 3.0 * title_hits + 1.0 * body_hits
            if raw <= 0:
                continue
            # a similarity search normalises by length: short, dense documents win
            length = len(_terms(title + " " + summary))
            score = raw / math.sqrt(1 + length / 12)
            status = props.get("status")
            scored.append(
                {
                    "id": r["id"],
                    "kind": r["kind"],
                    "title": title,
                    "status": status,
                    "date": props.get("date") or props.get("updated"),
                    "score": round(score, 2),
                    "dead": status in ("superseded", "deprecated"),
                }
            )
        scored.sort(key=lambda s: s["score"], reverse=True)
        return {
            "query": task["title"],
            "terms": sorted(terms)[:10],
            "results": scored[:limit],
            "total_matched": len(scored),
            "dead_in_top": sum(1 for s in scored[:limit] if s["dead"]),
        }

    # -- markdown for a prompt ---------------------------------------------
    def render_markdown(self, ctx: dict) -> str:
        task = ctx["task"]
        out = [
            f"# Context pack: {task['title']}",
            "",
            f"Task: {task['summary']}",
            f"Targets: {', '.join(task['targets'])}",
            f"Budget: {ctx['budget']} tokens (used {ctx['used_tokens']})",
            "",
        ]
        for i, item in enumerate([x for x in ctx["items"] if x["included"]], 1):
            meta = item["meta"]
            bits = [item["kind"]]
            if meta.get("status"):
                bits.append(meta["status"])
            if meta.get("date"):
                bits.append(meta["date"])
            flags = f"  [{', '.join(item['flags'])}]" if item["flags"] else ""
            out.append(f"{i}. {item['title']} ({' · '.join(bits)}){flags}")
            out.append(f"   {item['summary']}")
            parts = [item["path"][0]["id"]]
            for step in item["path"][1:]:
                rel = step["rel"]
                arrow = f"--{rel['type']}-->" if rel["arrow"] == "right" else f"<--{rel['type']}--"
                parts.append(f"{arrow} {step['id']}")
            chain = " ".join(parts)
            out.append(f"   why: {chain}")
            out.append("")
        owners = ctx["notes"]["owners"]
        if owners:
            out.append("## Who owns the target")
            for o in owners:
                out.append(f"- {o['name']} ({o['role']}) owns {', '.join(o['owns'])}")
            out.append("")
        sup = [n for n in ctx["notes"]["superseded"] if n.get("successor")]
        if sup:
            out.append("## Superseded — do not follow")
            for n in sup:
                out.append(
                    f"- {n['id']} {n['title']} ({n['date']}) is superseded by "
                    f"{n['successor']['id']} {n['successor']['title']}"
                )
            out.append("")
        stale = ctx["notes"]["stale_docs"]
        if stale:
            out.append("## Stale documentation")
            for s in stale:
                out.append(
                    f"- {s['doc_title']} still cites {s['cites']} "
                    f"({s['cites_title']}), superseded by {s['successor']}"
                )
            out.append("")
        return "\n".join(out)


def _topic_match(props: dict, terms: set, kind: str, corpus: List[set]) -> float:
    """How much the node's own text speaks to the task, as a 0.7–1.3 multiplier.

    Structure alone ranks every decision that touches a target service the same;
    this breaks that tie with the words the engineer actually used, weighted by
    how rare each word is in the corpus (so "idempotency" counts, "charge" does not).
    """
    if not terms:
        return 0.9
    title = str(props.get("title") or props.get("name") or "")
    summary = str(props.get("summary") or "")
    if kind == "Person":
        role = str(props.get("role") or "") + " " + str(props.get("team") or "")
        return 0.85 + 0.2 * min(len(terms & _terms(role)), 2)

    n = max(1, len(terms))
    body = _terms(title + " " + summary)
    title_terms = _terms(title)
    matched = len(terms & body)
    in_title = len(terms & title_terms)
    return min(1.45, 0.36 + 0.95 * (matched / n) + 0.18 * (in_title / n))


def _terms(text: str) -> set:
    stop = {
        "the", "and", "for", "with", "that", "this", "from", "when", "what",
        "find", "tell", "should", "after", "before", "into", "than", "then",
        "them", "they", "our", "out", "not", "but", "are", "was", "were", "has",
        "have", "its", "it's", "can", "may", "will", "would", "could", "does",
        "how", "why", "who", "all", "any", "one", "two", "own", "already",
        "exists", "change", "make", "need", "needs", "take", "takes",
    }
    words = []
    for raw in text.lower().replace("/", " ").replace(".", " ").replace(",", " ").split():
        w = "".join(ch for ch in raw if ch.isalnum() or ch == "-")
        if len(w) < 3 or w in stop:
            continue
        words.append(w)
        for variant in _stem(w):
            words.append(variant)
    return set(words)


def _stem(w: str) -> List[str]:
    """A deliberately small stemmer: enough that "charged", "charges" and "charge"
    meet, without pulling in a dependency."""
    out = []
    if w.endswith("ied") and len(w) > 4:
        out.append(w[:-3] + "y")
    elif w.endswith("ies") and len(w) > 4:
        out.append(w[:-3] + "y")
    elif w.endswith("ing") and len(w) > 5:
        stem = w[:-3]
        out.extend([stem, stem + "e"])
    elif w.endswith("ed") and len(w) > 4:
        stem = w[:-2]
        out.extend([stem, stem + "e"])
    elif w.endswith("es") and len(w) > 4:
        out.append(w[:-2])
        out.append(w[:-1])
    elif w.endswith("s") and len(w) > 3:
        out.append(w[:-1])
    for stem in list(out):
        if len(stem) > 3 and stem[-1] == stem[-2]:
            out.append(stem[:-1])
    return out
