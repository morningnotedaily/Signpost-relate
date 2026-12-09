"""The command line: what an agent (or a person) actually calls."""

from __future__ import annotations

import argparse
import json
import sys

from .graph import Store
from .seed import seed


def _print_pack(ctx: dict) -> None:
    task = ctx["task"]
    print(f"\n  {task['id']}  {task['title']}")
    print(f"  targets: {', '.join(task['targets'])}   "
          f"budget: {ctx['used_tokens']}/{ctx['budget']} tokens\n")
    for i, item in enumerate([x for x in ctx["items"] if x["included"]], 1):
        meta = item["meta"]
        tag = " · ".join(
            str(x) for x in [item["kind"], meta.get("status"), meta.get("date")] if x
        )
        print(f"  {i:>2}. {item['title']}")
        print(f"      {tag}   score {item['score']:.2f}   {item['hops']} hop(s)"
              + (f"   [{', '.join(item['flags'])}]" if item["flags"] else ""))
        print(f"      {item['summary']}")
        parts = [item["path"][0]["label"]]
        for step in item["path"][1:]:
            rel = step["rel"]
            arrow = f"--{rel['type']}-->" if rel["arrow"] == "right" else f"<--{rel['type']}--"
            parts.append(f"{arrow} {step['label']}")
        print(f"      why: {' '.join(parts)}\n")

    notes = ctx["notes"]
    if notes["owners"]:
        print("  owners to ask:")
        for o in notes["owners"]:
            print(f"    - {o['name']} ({o['role']}) owns {', '.join(o['owns'])}")
    sup = [n for n in notes["superseded"] if n.get("successor")]
    if sup:
        print("\n  superseded, do not follow:")
        for n in sup:
            print(f"    - {n['id']} {n['title']} -> {n['successor']['id']} "
                  f"{n['successor']['title']}")
    if notes["stale_docs"]:
        print("\n  stale documentation:")
        for s in notes["stale_docs"]:
            print(f"    - {s['doc_title']} still cites {s['cites']}")
    print(f"\n  ({ctx['meta']['milliseconds']} ms, "
          f"{ctx['meta']['candidates']} candidate nodes)\n")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="signpost",
        description="The context graph your coding agent reads before it changes code.",
    )
    parser.add_argument("--store", default="data/signpost.rl", help="relate store (.rl file)")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_ctx = sub.add_parser("context", help="build a context pack for a task")
    p_ctx.add_argument("task", help="task id, e.g. T-101")
    p_ctx.add_argument("--budget", type=int, default=1200, help="token budget")
    p_ctx.add_argument("--json", action="store_true", help="print raw JSON")
    p_ctx.add_argument("--markdown", action="store_true", help="print a pack for a prompt")

    p_task = sub.add_parser("tasks", help="list the tasks in the store")
    p_task.add_argument("--json", action="store_true")

    p_kw = sub.add_parser("keyword", help="what a keyword/similarity search returns")
    p_kw.add_argument("task")
    p_kw.add_argument("--json", action="store_true")

    sub.add_parser("stats", help="node and relationship counts")
    p_seed = sub.add_parser("seed", help="rebuild the demo store")
    p_seed.add_argument("--out", default=None)

    p_serve = sub.add_parser("serve", help="run the web UI")
    p_serve.add_argument("--port", type=int, default=8777)
    p_serve.add_argument("--host", default="127.0.0.1")

    args = parser.parse_args(argv)

    if args.cmd == "seed":
        seed(args.out or args.store)
        return 0

    if args.cmd == "serve":
        from .server import serve

        serve(args.store, args.host, args.port)
        return 0

    store = Store(args.store, read_only=True)
    try:
        if args.cmd == "stats":
            print(json.dumps(store.stats(), indent=2))
        elif args.cmd == "tasks":
            tasks = store.tasks()
            if args.json:
                print(json.dumps(tasks, indent=2))
            else:
                for t in tasks:
                    print(f"{t['id']}  {t['title']}  [{', '.join(t['targets'])}]")
        elif args.cmd == "keyword":
            result = store.keyword_baseline(args.task)
            if args.json:
                print(json.dumps(result, indent=2))
            else:
                print(f"keyword search for: {result['query']}")
                for i, r in enumerate(result["results"], 1):
                    flag = "  <- superseded" if r.get("status") == "superseded" else ""
                    print(f"  {i}. {r['id']}  {r['title']}  (score {r['score']}){flag}")
        elif args.cmd == "context":
            ctx = store.context(args.task, args.budget)
            if args.json:
                print(json.dumps(ctx, indent=2, ensure_ascii=False))
            elif args.markdown:
                print(store.render_markdown(ctx))
            else:
                _print_pack(ctx)
    finally:
        store.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
