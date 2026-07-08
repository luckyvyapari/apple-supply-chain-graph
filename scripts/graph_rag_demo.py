"""
GraphRAG demo: answer supply-chain questions grounded in the real Neo4j graph.

Pattern: retrieve real facts via Cypher first, then hand ONLY those facts to
the LLM as context. The model is not allowed to invent supplier names,
countries, or scores — every number in the final answer traces back to a
query result printed above it. This is the retrieval-augmented pattern
applied to a graph instead of a vector store: the "vector search" step is
replaced by a Cypher/GDS query against a knowledge graph.

Run:
    python scripts/graph_rag_demo.py "If Taiwan manufacturing is disrupted, what's our fastest backup?"

Requires ANTHROPIC_API_KEY in the environment to generate the final answer.
Without a key, the script still prints the retrieved grounding context, which
is the part that matters — the retrieval, not the generation.
"""
import os
import re
import sys

from neo4j import GraphDatabase

NEO4J_URI = os.environ.get("NEO4J_URI", "bolt://localhost:7687")
NEO4J_USER = os.environ.get("NEO4J_USER", "neo4j")
NEO4J_PASSWORD = os.environ.get("NEO4J_PASSWORD", "trustgraph123")
GRAPH_NAME = "apple-graph"

driver = GraphDatabase.driver(NEO4J_URI, auth=(NEO4J_USER, NEO4J_PASSWORD))


def retrieve_concentration_risk():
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
        return session.run(query, graph=GRAPH_NAME).data()


def retrieve_bridge_route(source, target):
    query = """
    MATCH (src:Country {name: $source}), (tgt:Country {name: $target})
    CALL gds.shortestPath.dijkstra.stream($graph, {sourceNode: src, targetNode: tgt})
    YIELD path, totalCost
    RETURN [n IN nodes(path) | coalesce(n.name)] AS bridge_route, totalCost AS hops
    """
    with driver.session() as session:
        return session.run(query, graph=GRAPH_NAME, source=source, target=target).data()


def retrieve_similar_suppliers(supplier_name):
    query = """
    MATCH (target:Supplier) WHERE toLower(target.name) CONTAINS toLower($supplier_name)
    CALL gds.nodeSimilarity.stream($graph)
    YIELD node1, node2, similarity
    WITH target, gds.util.asNode(node1) AS a, gds.util.asNode(node2) AS b, similarity
    WHERE a:Supplier AND b:Supplier AND (a = target OR b = target) AND a <> b
    WITH DISTINCT (CASE WHEN a = target THEN b.name ELSE a.name END) AS similar_supplier, similarity
    RETURN similar_supplier, round(similarity, 2) AS jaccard_similarity
    ORDER BY similarity DESC LIMIT 5
    """
    with driver.session() as session:
        return session.run(query, graph=GRAPH_NAME, supplier_name=supplier_name).data()


COUNTRY_NAMES = [
    "China mainland", "Taiwan", "Japan", "South Korea",
    "Vietnam", "India", "United States", "Thailand",
]


def route_question(question: str):
    """Deterministic intent routing — no LLM call needed to decide what to retrieve.
    This is the 'retrieval' half of RAG: pick the right grounded query for the question.
    """
    q = question.lower()
    found_countries = [c for c in COUNTRY_NAMES if c.lower() in q]

    if len(found_countries) >= 2:
        source, target = found_countries[0], found_countries[1]
        return "bridge_route", {"source": source, "target": target}, retrieve_bridge_route(source, target)

    supplier_match = re.search(
        r"\b(delta|flex|foxlink|compal|foxconn|hon hai)\b", q
    )
    if supplier_match:
        name = supplier_match.group(1)
        return "similar_suppliers", {"supplier": name}, retrieve_similar_suppliers(name)

    return "concentration_risk", {}, retrieve_concentration_risk()


def build_grounded_prompt(question: str, intent: str, params: dict, facts: list) -> str:
    return f"""You are answering a supply chain question using ONLY the graph facts below.
Do not invent any supplier, country, or number not present in these facts.
If the facts don't fully answer the question, say what's missing.

Question: {question}

Retrieved facts (Neo4j GDS query result, intent={intent}, params={params}):
{facts}

Answer in 2-3 sentences, citing specific numbers from the facts above."""


def main():
    question = " ".join(sys.argv[1:]) or "How concentrated is Apple's manufacturing risk by country?"
    print(f"Question: {question}\n")

    intent, params, facts = route_question(question)
    print(f"[retrieval] intent={intent} params={params}")
    print(f"[retrieval] grounded facts from apple-graph:")
    for f in facts:
        print(f"  {f}")
    print()

    prompt = build_grounded_prompt(question, intent, params, facts)

    api_key = os.environ.get("ANTHROPIC_API_KEY")
    if not api_key:
        print("[generation] ANTHROPIC_API_KEY not set — skipping LLM call.")
        print("[generation] This is the exact prompt that would be sent, grounded in the facts above:\n")
        print(prompt)
        return

    import anthropic
    client = anthropic.Anthropic(api_key=api_key)
    response = client.messages.create(
        model="claude-haiku-4-5-20251001",
        max_tokens=300,
        messages=[{"role": "user", "content": prompt}],
    )
    print("[generation] Answer:\n")
    print(response.content[0].text)


if __name__ == "__main__":
    main()
