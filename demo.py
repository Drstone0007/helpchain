"""End-to-end demo: build the graph and ask the four headline questions."""

from pathlib import Path

from helpchain.graph import build_graph
from helpchain import questions as q

STORE = Path("out/demo.rl")


def main() -> None:
    STORE.parent.mkdir(parents=True, exist_ok=True)
    graph = build_graph(str(STORE))
    counts = graph.counts()
    print("helpchain demo")
    print("=" * 60)
    print(f"Store: {STORE}")
    print(f"Nodes / relationships: {counts}")
    print()

    print('> ask "Who can teach me Docker?"')
    for row in q.find_helper(graph, "Docker"):
        print(f"  {row['name']} ({row['role']}, {row['location']})")
        print(f"    Helps with: {', '.join(row['helps'])}")
        print(f"    Tools: {', '.join(row['tools'])}")
    print()

    print('> ask "What is a warm intro from Maya Okonkwo to Rohan Patel?"')
    for row in q.warm_intro(graph, "Maya Okonkwo", "Rohan Patel"):
        print(f"  {' -> '.join(row['people'])} ({row['hops_count']} hops)")
    print()

    print('> ask "Who can swap skills?"')
    for row in q.mutual_swap(graph):
        print(f"  {row['person_a']} learns {row['a_learns_from_b']} from {row['person_b']}")
        print(f"  {row['person_b']} learns {row['b_learns_from_a']} from {row['person_a']}")
    print()

    print('> ask "What skills are wanted but nobody can teach yet?"')
    for row in q.unmet_needs(graph):
        print(f"  {row['skill']} (wanted by: {', '.join(row['wanted_by'])})")
    print()

    print('Stored questions in the same .rl file:')
    for row in graph.query(
        "MATCH (qq:Question) RETURN qq.text AS text ORDER BY qq.date"
    ):
        print(f"  - {row['text']}")

    graph.close()


if __name__ == "__main__":
    main()
