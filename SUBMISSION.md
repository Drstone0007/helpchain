# Devpost submission copy

> Published at <https://github.com/Drstone0007/helpchain>. Remaining: paste
> these fields into Devpost. Deadline: Dec 12, 2026, 3:00am GMT+1.

## Project name

helpchain

## Tagline

Connected help-matching for communities: ask who can teach you something, and Relate answers with a helper and the introduction path to reach them.

## Inspiration

Communities run on "who do I ask?" — and that question is usually answered by scrolling old chats and hoping. Someone in the group knows Docker end to end, someone else wants to learn it, and the two have never been in the same thread. A profile list can find the word "Docker". It cannot tell you that Carlos knows it, that he also runs Kubernetes and Terraform, that Aisha knows him and wants to learn Docker herself, and that Maya — who only knows Aisha — reaches Rohan in two hops.

Those are relationships. A graph is the natural place to put them, and Relate makes that graph small enough to live beside the community as one embedded file.

## What it does

`helpchain` models a small community as a property graph:

- people, with role and location
- skills they can teach (`HELPS_WITH`) and skills they want to learn (`WANTS_TO_LEARN`)
- tools they know (`KNOWS_TOOL`)
- who knows whom (`KNOWS`) and who would introduce you (`RECOMMENDS`)
- the questions people asked, stored in the same graph

Then it answers questions by traversing relationships:

```text
> helpchain ask "Who can teach me Docker?"
For Docker:
  Carlos Mendez (DevOps engineer, Bogotá, Colombia)
    Helps with: Kubernetes, AWS, GitHub Actions, Docker
    Tools: VS Code, Git, Terraform, Docker

> helpchain ask "Whats a warm intro from Maya Okonkwo to Rohan Patel?"
  Maya Okonkwo -> Aisha Ndiaye -> Rohan Patel  (2 hops: KNOWS, RECOMMENDS)

> helpchain ask "Who can swap skills?"
  Aisha Ndiaye <-> Carlos Mendez
    Aisha Ndiaye learns: GitHub Actions, Docker
    Carlos Mendez learns: Pandas

> helpchain ask "What skills are wanted but nobody can teach yet?"
  Git (wanted by: Maya Okonkwo)
  GraphQL (wanted by: Priya Sharma)
```

Every answer comes back with the surrounding context — what else the helper knows, which tools they use — and the questions survive in the `.rl` file for the next session.

It also exports the whole graph to one self-contained HTML page: drag, zoom, hover, search, inspect properties. No server and no network.

## How I built it

- Python 3.12 and the `relate-db` package. Relate is embedded in the process; there is no database server to start.
- A seeded community of six people with hand-written roles, skills, tools and connections, chosen so each headline question has a real answer. The ingester writes `Person`, `Skill`, `Tool` and `Question` nodes and the five relationships above.
- Cypher queries do the interesting work: `HELPS_WITH` plus aggregation for the ranked helper list, a two-hop `KNOWS|RECOMMENDS` walk for the warm intro, a symmetric `WANTS_TO_LEARN`/`HELPS_WITH` match for skill swaps, and `NOT EXISTS` for unmet needs.
- Skills and tools are separate nodes even when they share a name (Docker, Git). Knowing the Git tool is not the same as being able to teach Git the skill, so the graph does not over-claim — Git shows up as an unmet need, correctly.
- Questions are written back as `Question` nodes in the same store, so the next session starts with context instead of a blank page.
- The exporter reads the store with Cypher and writes one HTML file with inline data, CSS and a small canvas force layout.

## Challenges

- **Keeping claims honest.** A graph makes it easy to imply more than the data knows. Splitting Skill and Tool nodes, and returning "nobody can teach this yet" instead of the nearest profile, keeps answers trustworthy.
- **Relate's Cypher is not Neo4j's.** `nodes(path)` is not available, so the warm-intro query walks depth 1, then 2, then 3 with explicit patterns and returns the first path found.
- **Keyword collisions in natural-language questions.** "Who can swap skills?" contains "who can", and "GitHub Actions" contains "Git". Intent checks run specific-first, and skill extraction takes the longest known match.

## Accomplishments

- A working end-to-end path from seeded community to stored graph to a helper, an introduction path, a swap pair, and an unmet-need list.
- Real Cypher traversals, not hand-written graph walks: aggregation, symmetric matching, `NOT EXISTS`, bounded multi-hop walks.
- Persistence that matters to an agent: questions survive across runs in the `.rl` file, with stable IDs across processes.
- A reusable shape: swap the seed roster for a real meetup or contributor list and the same four questions work unchanged.
- Tests that lock the headline answers and the self-contained export.

## What I learned

- The useful unit for matching people is not a profile card; it is an answer with a path: helper, related skills, tools, and the person who can introduce you.
- Embedded graph databases fit local communities well. There is no connection string to manage, and the context file can be copied, inspected or deleted like any other artifact.
- Small, explicit graph schemas beat clever inference when the output is "you should ask this person".

## What's next

- Ingest a real roster (meetup attendees, open-source contributors) with an import from a CSV or directory of profile files.
- Rank helpers by introduction distance, so "Carlos can teach Docker and Priya knows him" beats a stranger with marginally more skills.
- Expose `find_helper`, `warm_intro` and `unmet_needs` as MCP tools so any agent can query the graph directly.

## Built with

Python, Relate by Neo4j (`relate-db`), Cypher, HTML canvas, JavaScript, `unittest`.

## Try it

```powershell
cd helpchain
python -m pip install -r requirements.txt
python demo.py
python -m helpchain export out/graph.html
```

Open `out/graph.html` in a browser.

Repository contents: `README.md` for the data model and query examples, `tests/` for the checks, `demo.py` for the end-to-end story, `LICENSE` (MIT).

Repository URL: https://github.com/Drstone0007/helpchain

---

## Judging map

| Challenge ask | Where it shows up |
|---|---|
| Connected data helps find relationships that matter | `HELPS_WITH`, `WANTS_TO_LEARN`, `KNOWS_TOOL`, `KNOWS`, `RECOMMENDS` |
| Agent-ready | answers with context, stored questions, Python API and CLI |
| Relate as an embedded library | one `.rl` file, no server, offline |
| Share code and documentation | README, tests, MIT license, one-file HTML export |
| New project or extension | new project built for this hackathon |

## Demo script

1. **0:00** Show the graph export. "A small open-source community, seen as connected context: people, skills, tools, and who knows whom."
2. **0:10** Run `python -m helpchain ask "Who can teach me Docker?"` Show Carlos, his other skills and his tools.
3. **0:30** Run the warm-intro question. Point out Maya reaches Rohan through Aisha — no cold message needed.
4. **0:45** Run "Who can swap skills?" Show the Aisha ↔ Carlos pair.
5. **0:55** Run the unmet-needs question. Show Git and GraphQL: wanted, but nobody can teach them yet.
6. **1:10** Show `show history`: the questions are nodes in the same file.
7. **1:20** Close on the README: one embedded `.rl` file, no server, Cypher traversals, MIT license.
