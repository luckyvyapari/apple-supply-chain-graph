// Apple Supply Chain Concentration Risk Graph — GDS pipeline.
// Maps directly onto the Lead Graph Engineer JD (Supply Chain Innovation team):
// "graph theory concepts — nodes, relationships, traversals, and centrality algorithms",
// "GDS library", "exposure to supply chain, product lifecycle".

// ============================================================
// STEP 0 — project the graph (scoped to Supplier/Country labels only,
// so it coexists safely with any other graph in this same database)
// ============================================================
CALL gds.graph.drop('apple-graph', false) YIELD graphName;

CALL gds.graph.project(
  'apple-graph',
  ['Supplier', 'Country'],
  { MANUFACTURES_IN: { orientation: 'UNDIRECTED' } }
);

// ============================================================
// STEP 1 — Degree centrality on Country nodes
// Quantifies concentration risk directly from Apple's own disclosure:
// how many of our 24 sampled suppliers manufacture in each country?
// ============================================================
CALL gds.degree.stream('apple-graph')
YIELD nodeId, score
WITH gds.util.asNode(nodeId) AS n, score
WHERE n:Country
RETURN n.name AS country, toInteger(score) AS supplier_connections,
       round(100.0 * score / 32) AS pct_of_all_edges
ORDER BY score DESC;

// ============================================================
// STEP 2 — Betweenness centrality on Supplier nodes
// Which suppliers bridge multiple countries — i.e. already have the
// footprint to absorb volume if one country is disrupted?
// ============================================================
CALL gds.betweenness.stream('apple-graph')
YIELD nodeId, score
WITH gds.util.asNode(nodeId) AS n, score
WHERE n:Supplier AND score > 0
RETURN n.name AS supplier, round(score) AS bridge_score
ORDER BY score DESC;

// ============================================================
// STEP 3 — Louvain community detection
// Does the network separate into distinct regional manufacturing
// clusters, or is everything pulled into one China-centric community?
// ============================================================
CALL gds.louvain.stream('apple-graph')
YIELD nodeId, communityId
WITH communityId, gds.util.asNode(nodeId) AS n
RETURN communityId,
       collect(CASE WHEN n:Country THEN n.name END)  AS countries,
       count(CASE WHEN n:Supplier THEN 1 END)        AS supplier_count
ORDER BY supplier_count DESC;

// ============================================================
// STEP 4 — Shortest Path (BFS) — "Path Finding with GDS" course applied.
// Resilience routing: if we need to shift volume away from Taiwan,
// which supplier already bridges Taiwan and another manufacturing base?
// ============================================================
MATCH (src:Country {id: 'C_TW'}), (tgt:Country {id: 'C_TH'})
CALL gds.shortestPath.dijkstra.stream('apple-graph', {
  sourceNode: src,
  targetNode: tgt
})
YIELD path, totalCost
RETURN [n IN nodes(path) | coalesce(n.name)] AS bridge_route, totalCost AS hops;

// ============================================================
// STEP 5 — Node Similarity (Jaccard) — recommendation use case.
// If a supplier goes down, which other supplier has the most similar
// country footprint and could realistically absorb the volume?
// Note: trivial 1.0 ties exist between any two single-country suppliers
// in the same country (expected — their footprint sets are identical).
// The signal that matters is among the multi-country bridge suppliers.
// ============================================================
CALL gds.nodeSimilarity.stream('apple-graph')
YIELD node1, node2, similarity
WITH gds.util.asNode(node1) AS a, gds.util.asNode(node2) AS b, similarity
WHERE a:Supplier AND b:Supplier AND a.id < b.id AND similarity < 1.0
RETURN a.name AS supplier_a, b.name AS supplier_b, round(similarity, 2) AS jaccard_similarity
ORDER BY similarity DESC
LIMIT 15;
