"""
Apple Supply Chain Concentration Risk API — a thin FastAPI microservice over
the Neo4j GDS graph. Every endpoint runs a parameterized Cypher/GDS query
against the live graph; nothing here is hardcoded output.

Run:
    uvicorn api.main:app --reload --port 8010
"""
import os

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from neo4j import GraphDatabase

NEO4J_URI = os.environ.get("NEO4J_URI", "bolt://localhost:7687")
NEO4J_USER = os.environ.get("NEO4J_USER", "neo4j")
NEO4J_PASSWORD = os.environ.get("NEO4J_PASSWORD", "trustgraph123")
GRAPH_NAME = "apple-graph"

app = FastAPI(
    title="Apple Supply Chain Concentration Risk API",
    description="GDS-backed supply chain risk analytics over Apple's real FY2023 supplier disclosure.",
    version="1.0.0",
)

# Mount data folder to serve supplier files
data_path = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "data"))
app.mount("/data", StaticFiles(directory=data_path), name="data")

driver = GraphDatabase.driver(NEO4J_URI, auth=(NEO4J_USER, NEO4J_PASSWORD))


@app.on_event("shutdown")
def shutdown():
    driver.close()


@app.get("/health")
def health():
    with driver.session() as session:
        result = session.run(
            "MATCH (n) WHERE n:Supplier OR n:Country "
            "WITH count(n) AS nodes "
            "MATCH ()-[r:MANUFACTURES_IN]->() "
            "RETURN nodes, count(r) AS edges"
        )
        record = result.single()
        return {"status": "ok", "nodes": record["nodes"], "edges": record["edges"]}


@app.get("/concentration-risk")
def concentration_risk():
    """Degree centrality on Country nodes — how concentrated is manufacturing risk?"""
    query = """
    CALL gds.degree.stream($graph)
    YIELD nodeId, score
    WITH gds.util.asNode(nodeId) AS n, score
    WHERE n:Country
    RETURN n.name AS country, toInteger(score) AS supplier_connections,
           round(100.0 * score / 32) AS pct_of_all_edges
    ORDER BY score DESC
    """
    with driver.session() as session:
        rows = session.run(query, graph=GRAPH_NAME).data()
    return {"algorithm": "degree_centrality", "results": rows}


@app.get("/bridge-suppliers")
def bridge_suppliers():
    """Betweenness centrality on Supplier nodes — who already spans multiple regions?"""
    query = """
    CALL gds.betweenness.stream($graph)
    YIELD nodeId, score
    WITH gds.util.asNode(nodeId) AS n, score
    WHERE n:Supplier AND score > 0
    RETURN n.name AS supplier, round(score) AS bridge_score
    ORDER BY score DESC
    """
    with driver.session() as session:
        rows = session.run(query, graph=GRAPH_NAME).data()
    return {"algorithm": "betweenness_centrality", "results": rows}


@app.get("/regional-clusters")
def regional_clusters():
    """Louvain community detection — does the network separate into real regions?"""
    query = """
    CALL gds.louvain.stream($graph)
    YIELD nodeId, communityId
    WITH communityId, gds.util.asNode(nodeId) AS n
    RETURN communityId,
           collect(CASE WHEN n:Country THEN n.name END) AS countries,
           count(CASE WHEN n:Supplier THEN 1 END) AS supplier_count
    ORDER BY supplier_count DESC
    """
    with driver.session() as session:
        rows = session.run(query, graph=GRAPH_NAME).data()
    return {"algorithm": "louvain", "results": rows}


@app.get("/resilience-route")
def resilience_route(
    source: str = Query(..., description="Source country name, e.g. 'Taiwan'"),
    target: str = Query(..., description="Target country name, e.g. 'Thailand'"),
):
    """Dijkstra shortest path between two countries via a shared supplier."""
    query = """
    MATCH (src:Country {name: $source}), (tgt:Country {name: $target})
    CALL gds.shortestPath.dijkstra.stream($graph, {
      sourceNode: src,
      targetNode: tgt
    })
    YIELD path, totalCost
    RETURN [n IN nodes(path) | coalesce(n.name)] AS bridge_route, totalCost AS hops
    """
    with driver.session() as session:
        rows = session.run(query, graph=GRAPH_NAME, source=source, target=target).data()
    if not rows:
        raise HTTPException(
            status_code=404,
            detail=f"No path found between '{source}' and '{target}' — check country names match the graph exactly.",
        )
    return {"algorithm": "dijkstra_shortest_path", "source": source, "target": target, "results": rows}


@app.get("/similar-suppliers/{supplier_name}")
def similar_suppliers(supplier_name: str, min_similarity: float = 0.0, limit: int = 10):
    """Node similarity (Jaccard) — which suppliers have the most similar country footprint?
    Real recommendation use case: if `supplier_name` is disrupted, who else covers similar ground?
    """
    query = """
    MATCH (target:Supplier) WHERE toLower(target.name) CONTAINS toLower($supplier_name)
    CALL gds.nodeSimilarity.stream($graph)
    YIELD node1, node2, similarity
    WITH target, gds.util.asNode(node1) AS a, gds.util.asNode(node2) AS b, similarity
    WHERE a:Supplier AND b:Supplier AND (a = target OR b = target) AND a <> b
      AND similarity >= $min_similarity
    WITH DISTINCT (CASE WHEN a = target THEN b.name ELSE a.name END) AS similar_supplier,
         similarity
    RETURN similar_supplier, round(similarity, 2) AS jaccard_similarity
    ORDER BY similarity DESC
    LIMIT $limit
    """
    with driver.session() as session:
        rows = session.run(
            query, graph=GRAPH_NAME, supplier_name=supplier_name,
            min_similarity=min_similarity, limit=limit,
        ).data()
    if not rows:
        raise HTTPException(status_code=404, detail=f"No supplier matching '{supplier_name}' found.")
    return {"algorithm": "node_similarity", "query_supplier": supplier_name, "results": rows}


@app.get("/dashboard", response_class=HTMLResponse)
def dashboard():
    """Technical dashboard: problem → solution → cypher query → results for each section."""
    # Load from file instead of inline HTML
    import os
    dashboard_path = os.path.join(os.path.dirname(__file__), 'dashboard.html')
    with open(dashboard_path, 'r') as f:
        return f.read()

