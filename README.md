# Apple Supply Chain Concentration Risk Graph

> A Graph Data Science (GDS) analysis and a candidate Neo4j GraphAcademy Cup Round of 32 submission.
>
> 📄 **Source Document:** [Official Apple Supplier List (PDF)](https://s203.q4cdn.com/367071867/files/doc_downloads/2024/04/Apple-Supplier-List.pdf)
> 📊 **Analysis Report:** [Apple-Supply-Chain-GDS-Analysis.pdf](Apple-Supply-Chain-GDS-Analysis.pdf) | [Markdown Version](Apple-Supply-Chain-Analysis-Report.md)

Apple publishes its own official Supplier List every year — 98% of direct manufacturing
spend, real company names, real countries. This project models 24 of those real suppliers
and the 8 countries they manufacture in as a 32-node graph, then uses Graph Data Science to
answer the exact question Apple's own leadership has publicly discussed for years:
**how concentrated is our manufacturing risk, really?**

![Apple Supply Chain Neo4j Graph Dashboard](docs/dashboard.png)

### Verified results (live, 2026-07-07, Neo4j 5 + GDS 2.13.11)
- **Degree centrality:** China mainland = 59% of all manufacturing connections in the sample
  <br>![Concentration Risk](docs/01-concentration-risk.png)
- **Betweenness centrality:** Flex Limited and Delta Electronics are the real suppliers with
  the widest multi-country footprint — the actual answer to "who could absorb volume if one
  region is disrupted"
  <br>![Bridging Suppliers](docs/02-bridging-suppliers.png)
- **Dijkstra:** shortest real bridge from Taiwan to Thailand — one supplier, two hops
  <br>![Resilience Route](docs/03-resilience-route.png)
- **Louvain:** independently rediscovers regional clusters (Taiwan+Thailand,
  Vietnam+India+US) with zero manual labeling
  <br>![Regional Hubs](docs/04-regional-hubs.png)
- **Node Similarity (kNN):** fast discovery of interchangeable suppliers based on shared geographic footprint
  <br>![Similar Suppliers](docs/05-similar-suppliers.png)

### Start here
- **Full build guide:** [`docs/OUTLINE.md`](docs/OUTLINE.md)
- **The real data + real question:** [`docs/PROBLEM_EVIDENCE.md`](docs/PROBLEM_EVIDENCE.md)
- **Contest submission draft:** [`docs/SUBMISSION.md`](docs/SUBMISSION.md)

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
