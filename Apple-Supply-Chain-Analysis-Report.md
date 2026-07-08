# Apple Supply Chain Risk Analysis Report
*A live Graph Data Science (GDS) analysis of single-point dependencies and routing flexibility using Apple's official FY2023 Supplier List.*

---

## Executive Summary

This report uses Graph Data Science to evaluate Apple's supply chain concentration risks. By modeling **24 key suppliers** and **8 manufacturing countries** as a network graph (32 nodes, 32 connections), we run graph algorithms to answer critical business questions regarding resilience, single-point failures, and backup capacity.

### Key Insights
1. **Centralization Risk**: 59% of all manufacturing connections in this dataset flow through **China mainland**. Every other country has under 7% of connections, creating a heavy reliance on a single region.
2. **Key Bridge Suppliers**: **Flex Limited** and **Delta Electronics** sit at the center of the network, acting as critical connectors between multiple regions. They are the primary candidates for absorbing redirected volume during a regional crisis.
3. **Resilience Routing**: If Taiwan is cut off, we can route supply chains to Thailand in just **2 hops** using Delta Electronics, which is already established in both regions.
4. **Natural Regional Clusters**: Louvain community detection successfully identifies natural manufacturing hubs (e.g., Vietnam + India + US cluster and Taiwan + Thailand cluster) without manual labeling.

---

## Detailed Graph Analysis

### 1. Manufacturing Concentration Risk
* **The Risk (Problem)**: Where is Apple's manufacturing too grouped together? If one country shuts down, how many of our suppliers are affected?
* **How We Solve It**: Count the number of factories in each country. The countries with the most factories represent our biggest single-point dependencies.
* **Math / Algorithm**: **Degree Centrality** (`gds.degree.stream`)
* **Cypher Query**:
```cypher
CALL gds.degree.stream('apple-graph')
YIELD nodeId, score
WITH gds.util.asNode(nodeId) AS n, score
WHERE n:Country
RETURN n.name AS country, toInteger(score) AS supplier_connections,
       round(100.0 * score / 32) AS pct_of_all_edges
ORDER BY score DESC
```

---

### 2. Bridge Suppliers (Multi-Country Capacity)
* **The Risk (Problem)**: If a country goes offline, which suppliers are flexible enough to shift production because they already operate in multiple countries?
* **How We Solve It**: Identify "bridge" suppliers that connect different countries, showing who can absorb and redirect manufacturing volume.
* **Math / Algorithm**: **Betweenness Centrality** (`gds.betweenness.stream`)
* **Cypher Query**:
```cypher
CALL gds.betweenness.stream('apple-graph')
YIELD nodeId, score
WITH gds.util.asNode(nodeId) AS n, score
WHERE n:Supplier AND score > 0
RETURN n.name AS supplier, round(score) AS bridge_score
ORDER BY score DESC
```

---

### 3. Resilience Routing (Taiwan → Thailand)
* **The Risk (Problem)**: If manufacturing in Taiwan is cut off, how can we route supply chains to Thailand using suppliers present in both regions?
* **How We Solve It**: Trace the shortest path through the network to pivot production from Taiwan to Thailand with the fewest intermediary steps.
* **Math / Algorithm**: **Dijkstra's Shortest Path** (`gds.shortestPath.dijkstra.stream`)
* **Cypher Query**:
```cypher
MATCH (src:Country {name: 'Taiwan'}), (tgt:Country {name: 'Thailand'})
CALL gds.shortestPath.dijkstra.stream('apple-graph', {sourceNode: src, targetNode: tgt})
YIELD path, totalCost
RETURN [n IN nodes(path) | coalesce(n.name)] AS bridge_route, totalCost AS hops
```

---

### 4. Regional Manufacturing Clusters
* **The Risk (Problem)**: Is our supply chain overly dependent on a single country (like China), or has it separated into distinct independent regions?
* **How We Solve It**: Group suppliers and countries based on their actual connections to automatically find natural regional clusters.
* **Math / Algorithm**: **Louvain Community Detection** (`gds.louvain.stream`)
* **Cypher Query**:
```cypher
CALL gds.louvain.stream('apple-graph')
YIELD nodeId, communityId
WITH communityId, gds.util.asNode(nodeId) AS n
RETURN communityId,
       collect(CASE WHEN n:Country THEN n.name END) AS countries,
       count(CASE WHEN n:Supplier THEN 1 END) AS supplier_count
ORDER BY supplier_count DESC
```

---

### 5. Supplier Alternatives (Jaccard Similarity)
* **The Risk (Problem)**: If a critical supplier (like Delta Electronics) goes down, who operates in the exact same countries and can quickly replace them?
* **How We Solve It**: Compare the locations of all suppliers to calculate a similarity score. A high score means they make a great backup option.
* **Math / Algorithm**: **Node Similarity (Jaccard)** (`gds.nodeSimilarity.stream`)
* **Cypher Query**:
```cypher
CALL gds.nodeSimilarity.stream('apple-graph')
YIELD node1, node2, similarity
WITH gds.util.asNode(node1) AS a, gds.util.asNode(node2) AS b, similarity
WHERE a:Supplier AND b:Supplier AND a.id < b.id AND similarity < 1.0
RETURN a.name AS supplier_a, b.name AS supplier_b, round(similarity, 2) AS jaccard_similarity
ORDER BY similarity DESC LIMIT 15
```

---

## Data Sources

The underlying data is taken directly from:
* [Original Apple Supplier PDF (FY2023)](https://s203.q4cdn.com/367071867/files/doc_downloads/2024/04/Apple-Supplier-List.pdf)
* [Extracted Plain Text Version](data/Apple-Supplier-List-FY2023-full-text.txt)
* [Seeded Supplier JSON Document](data/seed_real_suppliers.json)
