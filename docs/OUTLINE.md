# Apple Supply Chain Concentration Risk Graph — Build Outline

> Dual-purpose project: (1) a Neo4j GraphAcademy Cup Round of 32 submission, and (2) a
> portfolio piece directly targeting [Lead Graph Engineer, Apple Supply Chain
> Innovation](https://jobs.apple.com/en-us/details/200663815-1052/lead-graph-engineer?board_id=17682).
> See `docs/PROBLEM_EVIDENCE.md` for the full "why."

## 0. One-line pitch

Apple's own published supplier data, modeled as a graph, shows China-mainland manufacturing
concentration is real and measurable (59% of connections in a 32-node sample) — and GDS
identifies exactly which suppliers already bridge alternate regions.

## 1. Prerequisites

Same as TrustGraph — Neo4j 5.x + GDS plugin. Reuses the `neo4j-trust` Docker container from
that project (different node labels — `Supplier`/`Country` vs `Employer`/`Phone`/`JobPost` —
so both graphs coexist safely in the same database). Standalone:

```bash
docker run --name neo4j-apple \
  -p 7474:7474 -p 7687:7687 \
  -e NEO4J_AUTH=neo4j/password \
  -e NEO4J_PLUGINS='["graph-data-science"]' \
  -d neo4j:5
```

## 2. Graph model (Rule of 32 — exact fit)

| Node label | Count |
|---|---:|
| `Country`  | 8  |
| `Supplier` | 24 |
| **Total**  | **32** |

| Relationship | Count |
|---|---:|
| `(:Supplier)-[:MANUFACTURES_IN]->(:Country)` | 32 |

Every name is real, copied from Apple's own FY2023 Supplier List PDF. See
`data/seed_real_suppliers.json` for the full list with per-supplier sourcing notes.

## 3. Build it

1. `cypher/01_schema.cypher`
2. `cypher/02_seed.cypher` — confirms `apple_nodes=32, apple_edges=32`
3. `cypher/03_gds.cypher` — projects the graph (scoped to `Supplier`/`Country` labels only)
   and runs all 4 algorithms below

## 4. Results — verified live, 2026-07-07, Neo4j 5 + GDS 2.13.11

| # | Algorithm | Verified result |
|---|---|---|
| 1 | Degree centrality (Country) | China mainland = 19/32 edges (59%); every other country = 1–2 |
| 2 | Betweenness centrality (Supplier) | Flex Limited = 58, Delta Electronics = 58, Foxlink = 23, Compal = 23 — the exact 4 real multi-country suppliers |
| 3 | Louvain | 5 communities: China mainland (15 suppliers) · Taiwan+Thailand (bridged by Delta) · Vietnam+India+US (bridged by Flex/Foxlink) · South Korea · Japan |
| 4 | Dijkstra shortest path | Taiwan → Delta Electronics → Thailand, 2 hops |

## 5. Definition of done

- [x] Seed confirms 32 nodes / 32 relationships (isolated from any other graph in the DB)
- [x] All 4 GDS algorithms run and match the results table above
- [ ] Screenshots (network view + each algorithm's result table) — take at
      `http://localhost:7474`, same login as TrustGraph
- [ ] If submitting to Round of 32: fill `docs/SUBMISSION.md` placeholders and post
- [ ] If using for the Apple application: link this repo directly in the application /
      cover note as a live demonstration of the exact JD requirements

## 6. Honesty notes for whoever reviews this

- Node/edge counts are real and verified live, not estimated.
- Supplier and country names are copied verbatim from Apple's own public PDF — zero invented data.
- Where a real supplier's full disclosed footprint exceeds 3 countries, this graph uses a
  real subset (never padded or fabricated) to fit the Rule of 32 — flagged per-supplier in
  the seed data's `truncated_from_full_list` field.
- This is a curated 32-node *sample* of Apple's full ~190-supplier disclosure, not the
  complete dataset — the 59% China-mainland figure describes this sample, not necessarily
  the exact percentage across all disclosed suppliers (though it is directionally consistent
  with widely reported figures on Apple's manufacturing footprint).
