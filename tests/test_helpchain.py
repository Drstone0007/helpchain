"""End-to-end checks for the helpchain graph. Run: python -m unittest discover -s tests"""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from helpchain import questions
from helpchain.export import export_html, graph_payload
from helpchain.graph import build_graph

ROOT = Path(__file__).resolve().parents[1]


class HelpchainTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.graph = build_graph(":memory:")

    @classmethod
    def tearDownClass(cls) -> None:
        cls.graph.close()

    def test_indexes_the_expected_shape(self) -> None:
        counts = self.graph.counts()
        self.assertEqual(counts["Person"], 6)
        self.assertEqual(counts["Skill"], 22)
        self.assertEqual(counts["Tool"], 11)
        self.assertGreaterEqual(counts["relationships"], 60)

    def test_find_helper_for_docker(self) -> None:
        rows = questions.find_helper(self.graph, "Docker")
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["name"], "Carlos Mendez")
        self.assertIn("Docker", rows[0]["helps"])

    def test_warm_intro_maya_to_rohan(self) -> None:
        rows = questions.warm_intro(self.graph, "Maya Okonkwo", "Rohan Patel")
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["hops_count"], 2)
        self.assertEqual(rows[0]["people"][0], "Maya Okonkwo")
        self.assertEqual(rows[0]["people"][-1], "Rohan Patel")

    def test_mutual_swap_pairs_are_unique(self) -> None:
        rows = questions.mutual_swap(self.graph)
        self.assertGreater(len(rows), 0)
        pairs = [frozenset({r["person_a"], r["person_b"]}) for r in rows]
        self.assertEqual(len(pairs), len(set(pairs)))

    def test_unmet_needs(self) -> None:
        rows = questions.unmet_needs(self.graph)
        skills = {r["skill"] for r in rows}
        self.assertIn("GraphQL", skills)

    def test_question_is_stored_in_the_graph(self) -> None:
        uid = questions.store_question(
            self.graph,
            "Who can teach me Kubernetes?",
            "Test question",
        )
        self.assertTrue(uid.startswith("question:"))
        history = self.graph.query(
            "MATCH (q:Question) WHERE q.text = $text RETURN q.text AS text",
            text="Who can teach me Kubernetes?",
        )
        self.assertEqual(len(history), 1)

    def test_export_is_self_contained(self) -> None:
        payload = graph_payload(self.graph)
        self.assertGreater(len(payload["nodes"]), 30)
        self.assertGreater(len(payload["links"]), 50)
        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder) / "graph.html"
            path = export_html(self.graph, target, "test graph")
            text = path.read_text(encoding="utf-8")
        self.assertIn("const DATA =", text)
        self.assertIn("test graph", text)
        self.assertNotIn("__DATA__", text)
        self.assertNotIn("__PALETTE__", text)
        self.assertNotIn("__EDGE_COLORS__", text)


if __name__ == "__main__":
    unittest.main()
