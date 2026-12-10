# helpchain

**Connected help-matching for communities, built on [Relate by Neo4j](https://relatedb.ai/).**

A community member asks a question: *"Who can teach me Docker?"* A searchable profile list can find the word "Docker". `helpchain` answers with a path through relationships: who can teach it, what else they know, what tools they use, and — when nobody is a direct match — who can introduce you.

Every answer is a traversal. The questions are stored in the same graph, so the next question starts from accumulated context instead of a blank page.

> Built for the **Relate by Neo4j Hackathon 2026** — *Context, connected*.

---

## Why a graph?

"I want to learn Kubernetes" only becomes useful when it is connected: Rohan teaches Kubernetes and uses Kubectl; Luca wants Kubernetes and knows Priya; Priya knows Rohan. The answer is not a skill name, it is a chain of people, skills, tools and introductions.

```
Maya Okonkwo ──KNOWS──> Aisha Ndiaye ──RECOMMENDS──> Rohan Patel
     │                      │
     └── WANTS_TO_LEARN     └── HELPS_WITH ──> Pandas
          Git, React              Carlos Mendez ──HELPS_WITH──> Docker
```

`helpchain` is intentionally small: a seeded community ingester, a question engine, and a CLI. The point is the shape of the graph and the queries it enables.

---

## How it uses Relate

- **Mode: single file.** The graph lives in one `out/context.rl` file.
  `relate.connect()` opens it in process, Cypher runs against it directly, and
  the same file reopens on the next run with the questions still in it.
- **Why this mode:** the point is context that travels with the community. A file can
  be copied, inspected, diffed and deleted like any other artifact, with no
  server, no credentials and no import step.
- **What the graph models:** people, skills, tools, and the edges that answer
  help questions (`HELPS_WITH`, `WANTS_TO_LEARN`, `KNOWS_TOOL`, `KNOWS`,
  `RECOMMENDS`), plus the questions themselves.

Rebuild the store with:

```powershell
python -m helpchain ingest
```

---

## Quickstart

```powershell
python -m pip install -r requirements.txt
python demo.py
```

`demo.py` builds the seeded community, asks the four headline questions, and
leaves a reusable `out/demo.rl` store behind.

Use the CLI on the seeded community:

```powershell
python -m helpchain ingest
python -m helpchain ask "Who can teach me Docker?"
python -m helpchain ask "Whats a warm intro from Maya Okonkwo to Rohan Patel?"
python -m helpchain ask "Who can swap skills?"
python -m helpchain ask "What skills are wanted but nobody can teach yet?"
python -m helpchain show people
python -m helpchain show skills
python -m helpchain show needs
python -m helpchain show history
python -m helpchain search Docker
python -m helpchain cypher "MATCH (p:Person)-[:HELPS_WITH]->(s:Skill {name: 'Docker'}) RETURN p.name AS helper"
```

Export the whole thing as one interactive page:

```powershell
python -m helpchain export out/graph.html
```

Open `out/graph.html` in any browser. Drag to pan, wheel to zoom, hover to
inspect properties, search to filter. The file is self-contained: inline data,
CSS and JavaScript, no server and no network.

---

## Example session

```text
> python -m helpchain ask "Who can teach me Docker?"
For Docker:
  Carlos Mendez (DevOps engineer, Bogotá, Colombia)
    Helps with: Kubernetes, AWS, GitHub Actions, Docker
    Tools: VS Code, Git, Terraform, Docker

> python -m helpchain ask "Whats a warm intro from Maya Okonkwo to Rohan Patel?"
  Maya Okonkwo -> Aisha Ndiaye -> Rohan Patel  (2 hops: KNOWS, RECOMMENDS)

> python -m helpchain ask "Who can swap skills?"
  Aisha Ndiaye <-> Carlos Mendez
    Aisha Ndiaye learns: GitHub Actions, Docker
    Carlos Mendez learns: Pandas

> python -m helpchain ask "What skills are wanted but nobody can teach yet?"
  Git (wanted by: Maya Okonkwo)
  GraphQL (wanted by: Priya Sharma)
```

---

## Data model

| Node | Meaning | Example |
|---|---|---|
| `Person` | A community member | `Carlos Mendez` — name, role, location |
| `Skill` | Something someone can teach | `Docker`, `React`, `Kubernetes` |
| `Tool` | Software or hardware a person knows | `Terraform`, `VS Code`, `Git` |
| `Question` | A question that was asked, with its note | `Who can teach me Docker?` |

| Edge | From → To | Meaning |
|---|---|---|
| `HELPS_WITH` | `Person` → `Skill` | Can teach / help with |
| `WANTS_TO_LEARN` | `Person` → `Skill` | Wants to learn |
| `KNOWS_TOOL` | `Person` → `Tool` | Knows a tool |
| `KNOWS` | `Person` → `Person` | Knows them (direct connection) |
| `RECOMMENDS` | `Person` → `Person` | Would introduce you to them |

Note: the same label can be both a Skill and a Tool (for example `Docker` or
`Git`). They are separate nodes with separate relationships: a person can
*know the tool* without being able to *teach the skill*, and vice versa.

---

## The four questions that do the work

**1. Who can teach me X?** — helpers ranked by how much else they know, with their tools:

```cypher
MATCH (h:Person)-[:HELPS_WITH]->(s:Skill {name: $skill})
OPTIONAL MATCH (h)-[:KNOWS_TOOL]->(t:Tool)
WITH h, collect(DISTINCT t.name) AS tools
OPTIONAL MATCH (h)-[:HELPS_WITH]->(other:Skill)
WITH h, tools, collect(DISTINCT other.name) AS helps
ORDER BY size(helps) DESC, h.name
RETURN h.name AS name, h.role AS role, h.location AS location, tools, helps
```

**2. Warm intro** — the introduction path from asker to helper, shortest first.
Relate's Cypher does not expose `nodes(path)` the way Neo4j does, so the query
walks depth 1, then 2, then 3 and returns the first path found:

```cypher
MATCH (a:Person {name: $asker})-[:KNOWS|RECOMMENDS]-(m:Person)-[:KNOWS|RECOMMENDS]-(b:Person {name: $helper})
RETURN a.name AS n0, m.name AS n1, b.name AS n2
LIMIT 1
```

**3. Who can swap skills?** — pairs who can teach each other what the other wants to learn:

```cypher
MATCH (a:Person)-[:WANTS_TO_LEARN]->(s:Skill)<-[:HELPS_WITH]-(b:Person)
WHERE a <> b
WITH a, b, s
MATCH (b)-[:WANTS_TO_LEARN]->(want:Skill)<-[:HELPS_WITH]-(a)
RETURN a.name AS person_a, b.name AS person_b,
       collect(DISTINCT s.name) AS a_learns_from_b,
       collect(DISTINCT want.name) AS b_learns_from_a
```

**4. What is wanted but unteachable (yet)?** — skills somebody wants that nobody can teach:

```cypher
MATCH (p:Person)-[:WANTS_TO_LEARN]->(s:Skill)
WHERE NOT EXISTS { MATCH (h:Person)-[:HELPS_WITH]->(s) }
RETURN s.name AS skill, collect(DISTINCT p.name) AS wanted_by
ORDER BY size(wanted_by) DESC, s.name
```

Relate runs these directly against the embedded store; no database server,
no import step, no credentials.

---

## Explore the graph in a browser

```powershell
python -m helpchain export out/graph.html
```

The exporter reads the store with Cypher and writes a single HTML file. Node
colors follow the labels in the data model (`Person`, `Skill`, `Tool`,
`Question`); hover a node to see its properties, click to pin it, and use the
search box to isolate a term such as `Docker`.

No external libraries, fonts or network calls. It works from `file://`.

---

## Checks

```powershell
python -m unittest discover -s tests -v
```

The tests rebuild the seeded graph in memory and check the shape, the helper
answer for Docker, the Maya → Rohan intro path, unique swap pairs, the unmet
needs, question storage, and the self-contained export.

---

## Project layout

```text
helpchain/
├── demo.py                 # end-to-end story on the seeded community
├── helpchain/
│   ├── graph.py            # seeded community + Relate wrapper
│   ├── questions.py        # Cypher queries and question storage
│   ├── export.py           # one-file interactive HTML graph
│   ├── cli.py              # ingest / ask / show / search / cypher / export
│   └── __main__.py
├── tests/
│   └── test_helpchain.py   # headline-question and export checks
├── pyproject.toml          # installable package, `helpchain` command
├── SUBMISSION.md           # Devpost copy and demo script
├── LICENSE                 # MIT
├── requirements.txt
└── out/                    # generated .rl stores and HTML (git-ignored)
```

---

## Design notes and honest limits

- **Seeded, not scraped.** The six people, 22 skills and 11 tools are a small
  hand-written community chosen so every headline question has a real answer.
  Point `build_graph` at your own roster to reuse the shape.
- **"Git" the skill vs "Git" the tool.** Maya wants to learn Git as a skill;
  several people know Git as a tool. They are different nodes on purpose, so
  the graph does not claim someone can teach Git just because they use it.
  That is why Git shows up as an unmet need.
- **Warm intro is undirected past hop 1.** Introductions are walked in either
  direction over `KNOWS|RECOMMENDS`, because a recommendation edge reads both
  ways socially. Depth 3 still follows edge direction.
- **Skill extraction is deliberately small.** `ask` matches against the known
  skill list (longest match wins, so "GitHub Actions" beats "Git") and falls
  back to a title-cased tail after "me". Unknown skills search instead of
  guessing.
- **Questions are stored, answers are not.** A `Question` node keeps the text
  and a short note; re-running an `ask` re-derives the answer from the graph,
  so answers never go stale.

---

## Why Relate

- One `.rl` file, embedded in the process — the whole community context travels
  with the agent and works offline.
- Real Cypher, including variable-length patterns, so the questions above are
  queries rather than hand-written traversal code.
- Durable across runs: `out/context.rl` reopens with the questions already in it.
- No server, no signup, no connection string — a good fit for a local agent
  that needs to remember who knows what.

## Next steps

- Ingest a real roster (meetup attendees, open-source contributors) instead of
  the seed set.
- Expose `find_helper`, `warm_intro` and `unmet_needs` as MCP tools so any
  agent can query the graph directly.
- Rank helpers by intro distance: prefer "Carlos can teach you Docker and
  Priya knows him" over a stranger with marginally more skills.

## License

MIT. See [LICENSE](LICENSE).

Submission notes and a demo script live in [SUBMISSION.md](SUBMISSION.md).
