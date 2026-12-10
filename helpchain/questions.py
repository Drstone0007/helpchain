"""Cypher questions over the help graph.

Each question is a traversal, not a keyword search:

- ``find_helper`` -- people who can help with a skill, ranked by how many
  related skills they also know, with their tools and location.
- ``warm_intro`` -- a connection path from one person to a helper, so the
  asker gets an introduction instead of a cold message.
- ``mutual_swap`` -- two people who can teach each other what the other wants
  to learn.
- ``unmet_needs`` -- skills someone wants to learn that nobody in the graph
  can teach yet.
"""

from __future__ import annotations

from typing import Any

import hashlib

from .graph import HelpGraph


def find_helper(graph: HelpGraph, skill: str) -> list[dict[str, Any]]:
    """People who help with ``skill``, best first."""
    return graph.query(
        """
        MATCH (h:Person)-[:HELPS_WITH]->(s:Skill {name: $skill})
        OPTIONAL MATCH (h)-[:KNOWS_TOOL]->(t:Tool)
        WITH h, collect(DISTINCT t.name) AS tools
        OPTIONAL MATCH (h)-[:HELPS_WITH]->(other:Skill)
        WITH h, tools, collect(DISTINCT other.name) AS helps
        ORDER BY size(helps) DESC, h.name
        RETURN h.name AS name, h.role AS role, h.location AS location,
               tools, helps
        """,
        skill=skill,
    )


def warm_intro(graph: HelpGraph, asker: str, helper: str) -> list[dict[str, Any]]:
    """Shortest introduction path from ``asker`` to ``helper``."""
    # Try direct connection first (depth 1)
    rows = graph.query(
        """
        MATCH (a:Person {name: $asker})-[r:KNOWS|RECOMMENDS]->(b:Person {name: $helper})
        RETURN a.name AS n0, b.name AS n1, type(r) AS h
        LIMIT 1
        """,
        asker=asker,
        helper=helper,
    )
    if rows:
        first = rows[0]
        return [{
            "people": [first["n0"], first["n1"]],
            "hops": [first["h"]],
            "hops_count": 1,
        }]

    # Try depth 2: asker -> m -> helper.  Undirected, so a RECOMMENDS or
    # KNOWS edge in either direction counts as an introduction path.
    rows = graph.query(
        """
        MATCH (a:Person {name: $asker})-[:KNOWS|RECOMMENDS]-(m:Person)-[:KNOWS|RECOMMENDS]-(b:Person {name: $helper})
        RETURN a.name AS n0, m.name AS n1, b.name AS n2
        LIMIT 1
        """,
        asker=asker,
        helper=helper,
    )
    if rows:
        first = rows[0]
        return [{
            "people": [first["n0"], first["n1"], first["n2"]],
            "hops": ["KNOWS", "RECOMMENDS"],
            "hops_count": 2,
        }]

    # Try depth 3: asker -> m1 -> m2 -> helper
    rows = graph.query(
        """
        MATCH (a:Person {name: $asker})-[r1:KNOWS|RECOMMENDS]->(m1:Person)-[r2:KNOWS|RECOMMENDS]->(m2:Person)-[r3:KNOWS|RECOMMENDS]->(b:Person {name: $helper})
        RETURN a.name AS n0, m1.name AS n1, m2.name AS n2, b.name AS n3, type(r1) AS h1, type(r2) AS h2, type(r3) AS h3
        LIMIT 1
        """,
        asker=asker,
        helper=helper,
    )
    if rows:
        first = rows[0]
        return [{
            "people": [first["n0"], first["n1"], first["n2"], first["n3"]],
            "hops": [first["h1"], first["h2"], first["h3"]],
            "hops_count": 3,
        }]

    return []


def mutual_swap(graph: HelpGraph) -> list[dict[str, Any]]:
    """Pairs who can teach each other what the other wants to learn.

    Returns each unordered pair once, in canonical ``A <-> B`` order.
    """
    rows = graph.query(
        """
        MATCH (a:Person)-[:WANTS_TO_LEARN]->(s:Skill)<-[:HELPS_WITH]-(b:Person)
        WHERE a <> b
        WITH a, b, s
        MATCH (b)-[:WANTS_TO_LEARN]->(want:Skill)<-[:HELPS_WITH]-(a)
        RETURN a.name AS person_a, b.name AS person_b,
               collect(DISTINCT s.name) AS a_learns_from_b,
               collect(DISTINCT want.name) AS b_learns_from_a
        ORDER BY person_a, person_b
        """,
    )
    merged: dict[tuple[str, str], dict[str, Any]] = {}
    for row in rows:
        ordered = sorted([row["person_a"], row["person_b"]])
        flipped = row["person_a"] != ordered[0]
        a_learns = (row["b_learns_from_a"] if flipped
                      else row["a_learns_from_b"])
        b_learns = (row["a_learns_from_b"] if flipped
                      else row["b_learns_from_a"])
        key = (ordered[0], ordered[1])
        if key not in merged:
            merged[key] = {
                "person_a": ordered[0], "person_b": ordered[1],
                "a_learns_from_b": list(a_learns),
                "b_learns_from_a": list(b_learns),
            }
        else:
            for skill in a_learns:
                if skill not in merged[key]["a_learns_from_b"]:
                    merged[key]["a_learns_from_b"].append(skill)
            for skill in b_learns:
                if skill not in merged[key]["b_learns_from_a"]:
                    merged[key]["b_learns_from_a"].append(skill)
    return sorted(merged.values(), key=lambda r: (r["person_a"], r["person_b"]))


def unmet_needs(graph: HelpGraph) -> list[dict[str, Any]]:
    """Skills someone wants to learn that nobody can teach."""
    return graph.query(
        """
        MATCH (p:Person)-[:WANTS_TO_LEARN]->(s:Skill)
        WHERE NOT EXISTS {
            MATCH (h:Person)-[:HELPS_WITH]->(s)
        }
        RETURN s.name AS skill,
               collect(DISTINCT p.name) AS wanted_by
        ORDER BY size(wanted_by) DESC, s.name
        """,
    )


def store_question(graph: HelpGraph, text: str, note: str,
                   asked_by: str = "agent") -> str:
    """Persist a question so context survives in the same .rl file."""
    # Stable across runs (Python's hash() is salted per process).
    digest = hashlib.sha256((text + asked_by).encode("utf-8")).hexdigest()[:6]
    uid = f"question:{digest}"
    graph.node(uid, "Question", text=text, note=note,
               asked_by=asked_by, date="2026-12-10")
    graph.refresh()
    return uid