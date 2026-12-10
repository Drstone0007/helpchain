"""helpchain CLI.

Usage
-----
    python -m helpchain ingest
    python -m helpchain ask "Who can teach me Docker?"
    python -m helpchain ask "Whats a warm intro from Maya Okonkwo to Rohan Patel?"
    python -m helpchain ask "Who can swap skills?"
    python -m helpchain show needs
    python -m helpchain show people
    python -m helpchain show skills
    python -m helpchain show history
    python -m helpchain search Docker
    python -m helpchain export out/graph.html
    python -m helpchain cypher "MATCH (p:Person) RETURN p.name LIMIT 5"
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .graph import build_graph
from . import questions as q
from .export import export_html

DEFAULT_STORE = "out/context.rl"


def _open(store: str):
    from .graph import HelpGraph
    graph = HelpGraph(store)
    return graph


def _cmd_ingest(args) -> int:
    store_path = Path(args.store)
    store_path.parent.mkdir(parents=True, exist_ok=True)
    graph = build_graph(str(store_path))
    counts = graph.counts()
    print(f"Ingested community graph into {store_path}")
    for label, count in sorted(counts.items()):
        print(f"  {label:20s} {count}")
    graph.close()
    return 0


def _cmd_ask(args) -> int:
    text = " ".join(args.text or []).strip()
    if not text:
        print("Usage: python -m helpchain ask \"Who can teach me Docker?\"")
        return 2
    lower = text.lower()
    graph = _open(args.store)
    try:
        # Specific intents first: "Who can swap skills?" and "What skills are
        # wanted but nobody can teach yet?" would otherwise be swallowed by
        # the generic "who can" learn-a-skill branch below.
        if "warm intro" in lower or "introduction" in lower:
            asker, helper = _extract_intro_pair(text)
            if not asker or not helper:
                print("Usage: ... from <name> to <name>")
                print("  Example: python -m helpchain ask \"Whats a warm intro from Maya Okonkwo to Rohan Patel?\"")
                return 1
            rows = q.warm_intro(graph, asker, helper)
            if not rows:
                print(f"No introduction path from {asker} to {helper} in the graph.")
            else:
                for row in rows[:2]:
                    print(f"  {' -> '.join(row['people'])}  ({row['hops_count']} hops: {', '.join(row['hops'])})")
            q.store_question(graph, text, f"Warm intro {asker} -> {helper}")
            return 0

        if "swap" in lower or "exchange" in lower or "each other" in lower:
            rows = q.mutual_swap(graph)
            if not rows:
                print("No mutual swaps in the graph yet.")
            for row in rows:
                print(f"  {row['person_a']} <-> {row['person_b']}")
                print(f"    {row['person_a']} learns: {', '.join(row['a_learns_from_b'])}")
                print(f"    {row['person_b']} learns: {', '.join(row['b_learns_from_a'])}")
            q.store_question(graph, text, "Asked about skill swaps")
            return 0

        if ("need" in lower or "unmet" in lower or "missing" in lower
                or "nobody can teach" in lower or "no one can teach" in lower
                or "wanted but" in lower):
            rows = q.unmet_needs(graph)
            if not rows:
                print("No unmet needs: every wanted skill has a helper.")
            for row in rows:
                print(f"  {row['skill']} (wanted by: {', '.join(row['wanted_by'])})")
            q.store_question(graph, text, "Asked about unmet needs")
            return 0

        if "teach me" in lower or "can help" in lower or "who can" in lower:
            skill = _extract_skill(lower, text)
            if not skill:
                print("Could not find a skill name in that question.")
                return 1
            rows = q.find_helper(graph, skill)
            if not rows:
                print(f"No one in the graph can help with {skill} yet.")
                print("Try 'show skills' to see documented skills,")
                print("or 'show needs' to see what is still missing.")
            else:
                print(f"For {skill}:")
                for row in rows:
                    print(f"  {row['name']} ({row['role']}, {row['location']})")
                    print(f"    Helps with: {', '.join(row['helps'] or [])}")
                    print(f"    Tools: {', '.join(row['tools'] or [])}")
            q.store_question(graph, text, f"Asked who can help with {skill}")
            return 0

        # Fallback: search.
        rows = graph.search(text)
        print(f"No specific question matched. Search results for '{text}':")
        for row in rows:
            print(f"  {row['uid']}  {row['props'].get('name', '')} ({', '.join(row['labels'])})")
        q.store_question(graph, text, "General search")
        return 0
    finally:
        graph.close()
    return 0


def _extract_skill(lower: str, text: str) -> str | None:
    """Pull a skill name out of a 'teach me X' style question."""
    from .graph import SKILLS
    known = {name.lower(): name for name, _ in SKILLS}
    # Longest match wins so "GitHub Actions" beats "Git".
    for name in sorted(known, key=len, reverse=True):
        if name in lower:
            return known[name]
    # Fallback: capitalised words after "me ".
    if " me " in lower:
        tail = lower.split(" me ", 1)[1].strip(" ?.")
        return tail.title() if tail else None
    return None


def _extract_intro_pair(text: str) -> tuple[str | None, str | None]:
    """Parse 'from Maya Okonkwo to Rohan Patel' out of free text."""
    from .graph import PEOPLE
    names = [p["name"] for p in PEOPLE]
    found = [n for n in names if n.lower() in text.lower()]
    # Order by first appearance.
    found.sort(key=lambda n: text.lower().index(n.lower()))
    if len(found) >= 2:
        return found[0], found[1]
    return (found[0] if found else None), (found[1] if len(found) > 1 else None)


def _cmd_show(args) -> int:
    graph = _open(args.store)
    try:
        topic = args.topic.lower()
        if topic == "people":
            rows = graph.query(
                "MATCH (p:Person) RETURN p.name AS name, p.role AS role, "
                "p.location AS location ORDER BY p.name"
            )
            for r in rows:
                print(f"  {r['name']} — {r['role']} ({r['location']})")
        elif topic == "skills":
            rows = graph.query(
                "MATCH (s:Skill) RETURN s.name AS name, s.category AS category "
                "ORDER BY s.category, s.name"
            )
            for r in rows:
                print(f"  {r['name']} ({r['category']})")
        elif topic == "needs":
            rows = q.unmet_needs(graph)
            if not rows:
                print("No unmet needs.")
            for r in rows:
                print(f"  {r['skill']} (wanted by: {', '.join(r['wanted_by'])})")
        elif topic == "history":
            rows = graph.query(
                "MATCH (qq:Question) RETURN qq.text AS text, qq.note AS note "
                "ORDER BY qq.date"
            )
            if not rows:
                print("No questions stored yet.")
            for r in rows:
                print(f"  {r['text']}")
                if r.get("note"):
                    print(f"    -> {r['note']}")
        else:
            print(f"Unknown topic '{args.topic}'. Try: people, skills, needs, history")
            return 1
        return 0
    finally:
        graph.close()


def _cmd_search(args) -> int:
    graph = _open(args.store)
    try:
        term = " ".join(args.term)
        rows = graph.search(term)
        for row in rows:
            print(f"  {row['uid']}  {row['props'].get('name', '')} ({', '.join(row['labels'])})")
        return 0
    finally:
        graph.close()


def _cmd_export(args) -> int:
    graph = _open(args.store)
    try:
        out = Path(args.path)
        out.parent.mkdir(parents=True, exist_ok=True)
        export_html(graph, out)
        print(f"Wrote {out}")
        return 0
    finally:
        graph.close()


def _cmd_cypher(args) -> int:
    graph = _open(args.store)
    try:
        rows = graph.query(args.query)
        print(json.dumps(rows, indent=2, default=str))
        return 0
    finally:
        graph.close()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="helpchain",
                                     description="Connected help-matching on Relate")
    parser.add_argument("--store", default=DEFAULT_STORE,
                        help=f"Relate store path (default {DEFAULT_STORE})")
    sub = parser.add_subparsers(dest="command")

    sub.add_parser("ingest", help="Build the seeded community graph")

    p_ask = sub.add_parser("ask", help="Ask a question about the graph")
    p_ask.add_argument("text", nargs="+")

    p_show = sub.add_parser("show", help="Show people / skills / needs / history")
    p_show.add_argument("topic")

    p_search = sub.add_parser("search", help="Search people by name/role/location")
    p_search.add_argument("term", nargs="+")

    p_export = sub.add_parser("export", help="Export a self-contained HTML graph page")
    p_export.add_argument("path")

    p_cypher = sub.add_parser("cypher", help="Run raw Cypher against the store")
    p_cypher.add_argument("query")

    args = parser.parse_args(argv)
    cmd = getattr(args, "command", None)
    if not cmd:
        parser.print_help()
        return 0
    if cmd == "ingest":
        return _cmd_ingest(args)
    if cmd == "ask":
        return _cmd_ask(args)
    if cmd == "show":
        return _cmd_show(args)
    if cmd == "search":
        return _cmd_search(args)
    if cmd == "export":
        return _cmd_export(args)
    if cmd == "cypher":
        return _cmd_cypher(args)
    parser.print_help()
    return 0


if __name__ == "__main__":
    sys.exit(main())
