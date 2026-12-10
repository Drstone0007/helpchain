"""Turn a community of people into a connected help-matching graph.

The graph holds People, Skills, Tools and the relationships between them:

- Person --HELPS_WITH--> Skill      (what they can teach or do)
- Person --WANTS_TO_LEARN--> Skill   (what they need help with)
- Person --KNOWS_TOOL--> Tool        (software or hardware they know)
- Person --KNOWS--> Person           (mutual connection, how they met)
- Person --RECOMMENDS--> Person      (who they'd introduce you to)

Every relationship carries a short note and a date.  Questions are stored as
Question nodes in the same store, so the next question starts from context
the agent already has.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import relate

NODE_LABELS = {
    "Person", "Skill", "Tool", "Question",
}
EDGE_TYPES = {
    "HELPS_WITH", "WANTS_TO_LEARN", "KNOWS_TOOL",
    "KNOWS", "RECOMMENDS",
    "ASKED_BY", "RESOLVED_BY",
}

# Seed data: a small open-source community that needs to find each other.
# Each person: name, role, location, what they help with, what they want to
# learn, tools they know, people they know, and who they'd recommend.
PEOPLE = [
    {
        "name": "Aisha Ndiaye",
        "role": "Data analyst",
        "location": "Lagos, Nigeria",
        "helps": ["Python", "Pandas", "SQL", "Data visualization"],
        "wants": ["Docker", "GitHub Actions"],
        "tools": ["Jupyter", "Tableau", "Git"],
        "knows": ["Carlos Mendez", "Priya Sharma"],
        "recommends": ["Rohan Patel"],
    },
    {
        "name": "Carlos Mendez",
        "role": "DevOps engineer",
        "location": "Bogotá, Colombia",
        "helps": ["Docker", "GitHub Actions", "AWS", "Kubernetes"],
        "wants": ["Pandas", "React"],
        "tools": ["Docker", "Terraform", "Git", "VS Code"],
        "knows": ["Aisha Ndiaye", "Rohan Patel"],
        "recommends": ["Aisha Ndiaye"],
    },
    {
        "name": "Priya Sharma",
        "role": "Frontend developer",
        "location": "Bengaluru, India",
        "helps": ["React", "TypeScript", "CSS", "Accessibility"],
        "wants": ["Docker", "GraphQL"],
        "tools": ["VS Code", "Git", "Figma", "Node"],
        "knows": ["Aisha Ndiaye", "Luca Rossi"],
        "recommends": ["Luca Rossi"],
    },
    {
        "name": "Rohan Patel",
        "role": "Site reliability engineer",
        "location": "Pune, India",
        "helps": ["Kubernetes", "Terraform", "Monitoring", "On-call"],
        "wants": ["React", "Python"],
        "tools": ["Kubectl", "Terraform", "Git", "Bash"],
        "knows": ["Carlos Mendez", "Luca Rossi"],
        "recommends": ["Carlos Mendez"],
    },
    {
        "name": "Luca Rossi",
        "role": "Full-stack developer",
        "location": "Milan, Italy",
        "helps": ["React", "Node", "TypeScript", "PostgreSQL"],
        "wants": ["Terraform", "Kubernetes"],
        "tools": ["VS Code", "Docker", "Git", "Figma"],
        "knows": ["Priya Sharma", "Rohan Patel"],
        "recommends": ["Priya Sharma"],
    },
    {
        "name": "Maya Okonkwo",
        "role": "Technical writer",
        "location": "Accra, Ghana",
        "helps": ["Documentation", "Markdown", "Technical editing"],
        "wants": ["Git", "React"],
        "tools": ["Git", "VS Code", "Markdown"],
        "knows": ["Aisha Ndiaye"],
        "recommends": [],
    },
]

SKILLS = [
    ("Python", "language"),
    ("Pandas", "data"),
    ("SQL", "data"),
    ("Data visualization", "data"),
    ("Docker", "devops"),
    ("GitHub Actions", "devops"),
    ("AWS", "cloud"),
    ("Kubernetes", "devops"),
    ("React", "frontend"),
    ("TypeScript", "frontend"),
    ("CSS", "frontend"),
    ("Accessibility", "frontend"),
    ("GraphQL", "backend"),
    ("Terraform", "devops"),
    ("Monitoring", "devops"),
    ("On-call", "devops"),
    ("Node", "backend"),
    ("PostgreSQL", "database"),
    ("Documentation", "writing"),
    ("Markdown", "writing"),
    ("Technical editing", "writing"),
    ("Git", "version-control"),
]

TOOLS = [
    ("Jupyter", "data-science"),
    ("Tableau", "visualization"),
    ("Git", "version-control"),
    ("VS Code", "editor"),
    ("Docker", "devops"),
    ("Terraform", "devops"),
    ("Figma", "design"),
    ("Node", "runtime"),
    ("Kubectl", "devops"),
    ("Bash", "shell"),
    ("Markdown", "writing"),
]

QUESTIONS = [
    ("Who can teach me Docker?",
     "I'm a data analyst who wants to containerize my analysis scripts."),
    ("I need help with React and TypeScript.",
     "Frontend bugs I can't untangle on my own."),
    ("Can someone review my Terraform plan?",
     "Infrastructure change for a production cluster."),
    ("How do I set up GitHub Actions CI?",
     "First time automating tests on push."),
]


class HelpGraph:
    """Thin, explicit wrapper around an embedded Relate store."""

    def __init__(self, store: str = ":memory:"):
        self.store = store
        self.db = relate.connect(store)
        self._nodes: dict[str, dict[str, Any]] = {}
        self._edges: list[tuple[str, str, str, dict[str, Any]]] = []

    # -- writes ---------------------------------------------------------
    def node(self, uid: str, *labels: str, **props: Any) -> str:
        labels = tuple(label for label in labels if label in NODE_LABELS)
        if not labels:
            raise ValueError(f"unknown labels for {uid}")
        all_props = {"uid": uid, **props}
        label_text = ":".join(labels)
        self.db.execute(
            f"MERGE (n:{label_text} {{uid: $uid}}) SET n = $props",
            {"uid": uid, "props": all_props},
        )
        self._nodes[uid] = {"uid": uid, "labels": list(labels), "props": all_props}
        return uid

    def edge(self, start: str, rel: str, end: str, **props: Any) -> None:
        if rel not in EDGE_TYPES:
            raise ValueError(f"unknown edge type {rel}")
        uid = f"{rel}:{start}->{end}"
        if "date" in props:
            uid += f":{props['date']}"
        all_props = {"uid": uid, **props}
        self.db.execute(
            "MATCH (a {uid: $start}), (b {uid: $end}) "
            f"MERGE (a)-[r:{rel} {{uid: $uid}}]->(b) SET r = $props",
            {"start": start, "end": end, "uid": uid, "props": all_props},
        )

    # -- reads ----------------------------------------------------------
    def refresh(self) -> None:
        self._nodes = {
            row["uid"]: {
                "uid": row["uid"],
                "labels": row["labels"],
                "props": row["props"],
            }
            for row in self.db.execute(
                "MATCH (n) RETURN n.uid AS uid, labels(n) AS labels, "
                "properties(n) AS props"
            )
        }
        self._edges = [
            (row["a"], row["rel"], row["b"], row["props"] or {})
            for row in self.db.execute(
                "MATCH (a)-[r]->(b) RETURN a.uid AS a, type(r) AS rel, "
                "b.uid AS b, properties(r) AS props"
            )
        ]

    def query(self, cypher: str, **params: Any) -> list[dict[str, Any]]:
        return list(self.db.execute(cypher, params))

    def counts(self) -> dict[str, int]:
        self.refresh()
        out: dict[str, int] = {}
        for node in self._nodes.values():
            for label in node["labels"]:
                out[label] = out.get(label, 0) + 1
        out["relationships"] = len(self._edges)
        return out

    def neighbors(self, uid: str, rel: str | None = None,
                  outgoing: bool = True) -> list[str]:
        self.refresh()
        result = []
        for start, kind, end, _ in self._edges:
            if rel and kind != rel:
                continue
            if outgoing and start == uid:
                result.append(end)
            elif not outgoing and end == uid:
                result.append(start)
        return sorted(set(result))

    def search(self, term: str, limit: int = 12) -> list[dict[str, Any]]:
        return self.query(
            """
            MATCH (n)
            WHERE toLower(coalesce(n.name, '')) CONTAINS toLower($term)
               OR toLower(coalesce(n.role, '')) CONTAINS toLower($term)
               OR toLower(coalesce(n.location, '')) CONTAINS toLower($term)
            RETURN n.uid AS uid, labels(n) AS labels, properties(n) AS props
            LIMIT $limit
            """,
            term=term,
            limit=limit,
        )

    def close(self) -> None:
        self.db.close()


# ---------------------------------------------------------------------------
# Ingest
# ---------------------------------------------------------------------------

def build_graph(store: str = ":memory:") -> HelpGraph:
    """Build the seeded community help graph in a fresh Relate store."""
    graph = HelpGraph(store)

    today = "2026-12-10"

    # Skill and tool nodes.
    for name, category in SKILLS:
        graph.node(f"skill:{name}", "Skill", name=name, category=category)
    for name, category in TOOLS:
        graph.node(f"tool:{name}", "Tool", name=name, category=category)

    # Person nodes and their relationships.
    person_uid: dict[str, str] = {}
    for person in PEOPLE:
        name = person["name"]
        uid = f"person:{name}"
        person_uid[name] = uid
        graph.node(
            uid, "Person",
            name=name, role=person["role"], location=person["location"],
        )

    for person in PEOPLE:
        uid = person_uid[person["name"]]
        for skill in person["helps"]:
            graph.edge(uid, "HELPS_WITH", f"skill:{skill}",
                       date=today, note=f"{person['name']} can help with {skill}")
        for skill in person["wants"]:
            graph.edge(uid, "WANTS_TO_LEARN", f"skill:{skill}",
                       date=today, note=f"{person['name']} wants to learn {skill}")
        for tool in person["tools"]:
            graph.edge(uid, "KNOWS_TOOL", f"tool:{tool}",
                       date=today, note=f"{person['name']} knows {tool}")
        for other in person["knows"]:
            if other in person_uid:
                graph.edge(uid, "KNOWS", person_uid[other],
                           date=today, note=f"{person['name']} knows {other}")
        for other in person["recommends"]:
            if other in person_uid:
                graph.edge(uid, "RECOMMENDS", person_uid[other],
                           date=today, note=f"{person['name']} recommends {other}")

    # Stored questions.
    for i, (text, note) in enumerate(QUESTIONS, 1):
        uid = f"question:{i}"
        graph.node(uid, "Question", text=text, note=note, date=today)

    graph.refresh()
    return graph
