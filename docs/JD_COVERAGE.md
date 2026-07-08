# JD requirement → repo evidence

Line-by-line mapping from the [Lead Graph Engineer, Supply Chain Innovation](https://jobs.apple.com/en-us/details/200663815-1052/lead-graph-engineer?board_id=17682)
posting (role 200663815-1052, Hyderabad) to what actually exists in this repo, tested live.
No line is claimed without a file to back it.

## Minimum qualifications

| Requirement | Evidence |
|---|---|
| 3+ yrs Neo4j — graph models, Cypher, performance tuning | `cypher/01_schema.cypher` (uniqueness constraints), `cypher/02_seed.cypher`, `cypher/03_gds.cypher` — all parameterized, constraint-backed |
| Java, Python, or JavaScript | `api/main.py`, `scripts/graph_rag_demo.py` — real Python, not pseudocode; both run and were tested against the live graph |
| APIs, microservices, data integration | `api/main.py` — FastAPI service, 6 REST endpoints, each wrapping a parameterized Cypher/GDS query against a live Neo4j instance |
| Graph theory: nodes, relationships, traversals, centrality | Degree + betweenness centrality (`/concentration-risk`, `/bridge-suppliers`); Dijkstra traversal (`/resilience-route`) |
| Neo4j Bloom / GraphQL for Neo4j / GDS library | GDS: 5 algorithms live-tested (degree, betweenness, Louvain, node similarity, Dijkstra) — see results below |
| Cloud deployments (AWS/Azure/GCP) | Not deployed to cloud (no infra spend for a portfolio demo) — but the stack is cloud-portable as-is: same Cypher/GDS calls run unmodified against Neo4j AuraDS on any of the three; `api/main.py` reads connection config from env vars for exactly this reason |
| ETL pipelines, NoSQL/SQL | `data/Apple-Supplier-List-FY2023-full-text.txt` (extract) → `data/seed_real_suppliers.json` (transform, curated to Rule-of-32) → `cypher/02_seed.cypher` (load) — a real, traceable ETL chain from Apple's own PDF to the graph |

## Preferred qualifications

| Requirement | Evidence |
|---|---|
| Supply chain / product lifecycle / recommendation systems | Whole project is supply chain; `/similar-suppliers/{name}` is a real recommendation endpoint (node similarity — "if this supplier is disrupted, who else covers similar ground") |
| Graph analytics, ML integrations, knowledge graphs | 5 GDS algorithms across 3 categories (centrality, community detection, similarity); the graph itself is a small knowledge graph over Apple's disclosed supplier facts |
| Docker/Kubernetes, CI/CD, infra automation | `neo4j-apple` container; `.github/workflows/ci.yml` seeds the graph, asserts the 32/32 node count, and smoke-tests the API on every push |
| Data visualization | Chart.js dashboard built and shown during development (degree centrality bar chart, bridge supplier list, Louvain clusters) |
| LLMs, prompt engineering, RAG | `scripts/graph_rag_demo.py` — retrieval-augmented generation where the graph *is* the retrieval layer: a Cypher/GDS query grounds the LLM prompt in real facts before generation, never after |
| Supply chain domain application | Entire project models a real, documented Apple strategic problem (manufacturing concentration risk) using Apple's own disclosed data |

## What's honestly not covered

- No live cloud deployment (local Docker only — deliberate, not an oversight)
- No Kubernetes manifests (Docker Compose-level, not orchestrated)
- No Neo4j Bloom screenshots (Bloom is a separate licensed product; GDS + Cypher shown instead)
- Test coverage is a CI smoke test (node/edge count + 2 endpoint checks), not a full test suite

## Live-verified results (referenced above)

```
GET /concentration-risk        → China mainland: 19/32 edges (59%)
GET /bridge-suppliers          → Flex Limited, Delta Electronics: betweenness 58
GET /regional-clusters         → 5 Louvain communities, incl. Taiwan+Thailand, Vietnam+India+US
GET /resilience-route?source=Taiwan&target=Thailand
                                → Taiwan → Delta Electronics → Thailand, 2 hops
GET /similar-suppliers/delta   → Compal Electronics (Jaccard 0.5), 9 more at 0.33
```
