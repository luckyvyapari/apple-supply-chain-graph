# Apple Supply Chain Concentration Risk Graph

> Built to demonstrate real Neo4j GDS skill for
> [Lead Graph Engineer, Apple Supply Chain Innovation](https://jobs.apple.com/en-us/details/200663815-1052/lead-graph-engineer?board_id=17682) —
> and a candidate Neo4j GraphAcademy Cup Round of 32 submission.

Apple publishes its own official Supplier List every year — 98% of direct manufacturing
spend, real company names, real countries. This project models 24 of those real suppliers
and the 8 countries they manufacture in as a 32-node graph, then uses Graph Data Science to
answer the exact question Apple's own leadership has publicly discussed for years:
**how concentrated is our manufacturing risk, really?**

### Verified results (live, 2026-07-07, Neo4j 5 + GDS 2.13.11)
- **Degree centrality:** China mainland = 59% of all manufacturing connections in the sample
- **Betweenness centrality:** Flex Limited and Delta Electronics are the real suppliers with
  the widest multi-country footprint — the actual answer to "who could absorb volume if one
  region is disrupted"
- **Louvain:** independently rediscovers regional clusters (Taiwan+Thailand,
  Vietnam+India+US) with zero manual labeling
- **Dijkstra:** shortest real bridge from Taiwan to Thailand — one supplier, two hops

### Why this, why now
The target job explicitly asks for: *"designing graph models, writing Cypher queries...
understanding of graph theory concepts — nodes, relationships, traversals, and centrality
algorithms... familiarity with... GDS library... exposure to supply chain."* This project is
built directly against that list, using data Apple itself published.

### Start here
- **Full build guide:** [`docs/OUTLINE.md`](docs/OUTLINE.md)
- **The real data + real question:** [`docs/PROBLEM_EVIDENCE.md`](docs/PROBLEM_EVIDENCE.md)
- **Contest submission draft:** [`docs/SUBMISSION.md`](docs/SUBMISSION.md)
- **JD requirement → repo evidence:** [`docs/JD_COVERAGE.md`](docs/JD_COVERAGE.md)

### What's in the repo
- `cypher/` — schema, seed (32 nodes / 32 edges), GDS pipeline (5 algorithms: degree,
  betweenness, Louvain, node similarity, Dijkstra)
- `api/main.py` — FastAPI microservice, 6 endpoints, parameterized Cypher (not hardcoded
  strings), tested live against the running graph
- `scripts/graph_rag_demo.py` — GraphRAG demo: retrieves real facts via Cypher, grounds an
  LLM prompt in only those facts, calls Claude if `ANTHROPIC_API_KEY` is set
- `.github/workflows/ci.yml` — CI smoke test: seeds the graph, asserts 32/32, hits the API

### Run
```bash
docker run --name neo4j-apple -p 7474:7474 -p 7687:7687 \
  -e NEO4J_AUTH=neo4j/password -e NEO4J_PLUGINS='["graph-data-science"]' -d neo4j:5
# then in order: cypher/01_schema.cypher → 02_seed.cypher → 03_gds.cypher

python3 -m venv venv && source venv/bin/activate && pip install -r requirements.txt
uvicorn api.main:app --port 8010          # API at http://localhost:8010/docs
python scripts/graph_rag_demo.py "If Taiwan is disrupted, what's our fastest backup route to Thailand?"
```

*Every supplier name and country is real, copied verbatim from Apple's official FY2023
Supplier List PDF. Nothing in this graph is synthetic.*
