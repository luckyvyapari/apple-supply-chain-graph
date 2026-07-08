import os
import sys
from datetime import datetime
from neo4j import GraphDatabase

try:
    from reportlab.lib.pagesizes import letter
    from reportlab.lib import colors
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak, KeepTogether
    from reportlab.pdfgen import canvas
except ImportError:
    print("Error: reportlab is not installed. Please run pip install reportlab first.")
    sys.exit(1)

NEO4J_URI = os.environ.get("NEO4J_URI", "bolt://localhost:7687")
NEO4J_USER = os.environ.get("NEO4J_USER", "neo4j")
NEO4J_PASSWORD = os.environ.get("NEO4J_PASSWORD", "trustgraph123")
GRAPH_NAME = "apple-graph"

# Real GDS query results fallbacks if DB is offline
FALLBACK_DATA = {
    "concentration": [
        {"country": "China mainland", "supplier_connections": 19, "pct_of_all_edges": 59},
        {"country": "India", "supplier_connections": 2, "pct_of_all_edges": 6},
        {"country": "Vietnam", "supplier_connections": 2, "pct_of_all_edges": 6},
        {"country": "Taiwan", "supplier_connections": 2, "pct_of_all_edges": 6},
        {"country": "Thailand", "supplier_connections": 2, "pct_of_all_edges": 6},
        {"country": "United States", "supplier_connections": 2, "pct_of_all_edges": 6},
        {"country": "South Korea", "supplier_connections": 2, "pct_of_all_edges": 6},
        {"country": "Japan", "supplier_connections": 1, "pct_of_all_edges": 3}
    ],
    "bridge": [
        {"supplier": "Flex Limited", "bridge_score": 10},
        {"supplier": "Delta Electronics Incorporated", "bridge_score": 10},
        {"supplier": "Compal Electronics Incorporated", "bridge_score": 6},
        {"supplier": "Cheng Uei Precision Industry Co., Ltd. (Foxlink)", "bridge_score": 6}
    ],
    "route": {
        "bridge_route": ["Taiwan", "Delta Electronics Incorporated", "Thailand"],
        "hops": 2
    },
    "clusters": [
        {"countries": ["Vietnam", "India", "United States"], "supplier_count": 5},
        {"countries": ["Taiwan", "Thailand"], "supplier_count": 2},
        {"countries": ["China mainland"], "supplier_count": 15},
        {"countries": ["South Korea"], "supplier_count": 2},
        {"countries": ["Japan"], "supplier_count": 1}
    ],
    "similarity": [
        {"similar_supplier": "Compal Electronics Incorporated", "jaccard_similarity": 0.5},
        {"similar_supplier": "Cheng Uei Precision Industry Co., Ltd. (Foxlink)", "jaccard_similarity": 0.5},
        {"similar_supplier": "Delta Electronics Incorporated", "jaccard_similarity": 0.2}
    ]
}

def query_db():
    print(f"Connecting to Neo4j database at {NEO4J_URI}...")
    data = {}
    try:
        driver = GraphDatabase.driver(NEO4J_URI, auth=(NEO4J_USER, NEO4J_PASSWORD))
        with driver.session() as session:
            # 1. Concentration
            res1 = session.run("""
                CALL gds.degree.stream($graph)
                YIELD nodeId, score
                WITH gds.util.asNode(nodeId) AS n, score
                WHERE n:Country
                RETURN n.name AS country, toInteger(score) AS supplier_connections,
                       round(100.0 * score / 32) AS pct_of_all_edges
                ORDER BY score DESC
            """, graph=GRAPH_NAME)
            data["concentration"] = [dict(r) for r in res1]

            # 2. Bridge
            res2 = session.run("""
                CALL gds.betweenness.stream($graph)
                YIELD nodeId, score
                WITH gds.util.asNode(nodeId) AS n, score
                WHERE n:Supplier AND score > 0
                RETURN n.name AS supplier, round(score) AS bridge_score
                ORDER BY score DESC
            """, graph=GRAPH_NAME)
            data["bridge"] = [dict(r) for r in res2]

            # 3. Route
            res3 = session.run("""
                MATCH (src:Country {name: 'Taiwan'}), (tgt:Country {name: 'Thailand'})
                CALL gds.shortestPath.dijkstra.stream($graph, {sourceNode: src, targetNode: tgt})
                YIELD path, totalCost
                RETURN [n IN nodes(path) | coalesce(n.name)] AS bridge_route, totalCost AS hops
            """, graph=GRAPH_NAME)
            data["route"] = dict(res3.single())

            # 4. Clusters
            res4 = session.run("""
                CALL gds.louvain.stream($graph)
                YIELD nodeId, communityId
                WITH communityId, gds.util.asNode(nodeId) AS n
                RETURN communityId,
                       collect(CASE WHEN n:Country THEN n.name END) AS countries,
                       count(CASE WHEN n:Supplier THEN 1 END) AS supplier_count
                ORDER BY supplier_count DESC
            """, graph=GRAPH_NAME)
            data["clusters"] = []
            for r in res4:
                item = dict(r)
                item["countries"] = [c for c in item["countries"] if c]
                data["clusters"].append(item)

            # 5. Similarity
            res5 = session.run("""
                MATCH (target:Supplier) WHERE toLower(target.name) CONTAINS 'delta'
                CALL gds.nodeSimilarity.stream($graph)
                YIELD node1, node2, similarity
                WITH target, gds.util.asNode(node1) AS a, gds.util.asNode(node2) AS b, similarity
                WHERE a:Supplier AND b:Supplier AND (a = target OR b = target) AND a <> b
                WITH DISTINCT (CASE WHEN a = target THEN b.name ELSE a.name END) AS similar_supplier, similarity
                RETURN similar_supplier, round(similarity, 2) AS jaccard_similarity
                ORDER BY similarity DESC LIMIT 3
            """, graph=GRAPH_NAME)
            data["similarity"] = [dict(r) for r in res5]

        driver.close()
        print("Successfully queried live Neo4j database.")
    except Exception as e:
        print(f"Warning: Could not query database ({e}). Using seeded fallback data.")
        data = FALLBACK_DATA
    return data

class NumberedCanvas(canvas.Canvas):
    """Canvas that performs two passes to add page numbering and remove Confidential labels."""
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._saved_page_states = []

    def showPage(self):
        self._saved_page_states.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        num_pages = len(self._saved_page_states)
        for state in self._saved_page_states:
            self.__dict__.update(state)
            self.draw_page_decorations(num_pages)
            canvas.Canvas.showPage(self)
        canvas.Canvas.save(self)

    def draw_page_decorations(self, page_count):
        self.saveState()
        self.setFont("Helvetica", 8)
        self.setFillColor(colors.HexColor("#86868B"))
        
        # Header (skip cover page)
        if self._pageNumber > 1:
            self.drawString(54, 750, "Apple Supply Chain GDS Risk Analysis Report")
            self.setStrokeColor(colors.HexColor("#E5E5E7"))
            self.setLineWidth(0.5)
            self.line(54, 742, letter[0]-54, 742)

            # Page Numbers in Footer
            page_text = f"Page {self._pageNumber} of {page_count}"
            self.drawRightString(letter[0] - 54, 36, page_text)
            self.drawString(54, 36, "Apple Supply Chain GDS Audit Report — Source: Public Disclosure Data")
        
        self.restoreState()

def build_pdf(filename, data):
    doc = SimpleDocTemplate(
        filename,
        pagesize=letter,
        leftMargin=54,
        rightMargin=54,
        topMargin=54,
        bottomMargin=54
    )

    styles = getSampleStyleSheet()
    
    # Custom Typography Styles
    cover_title_style = ParagraphStyle(
        'CoverTitle',
        parent=styles['Normal'],
        fontName='Helvetica-Bold',
        fontSize=28,
        leading=34,
        textColor=colors.HexColor("#1D1D1F"),
        alignment=1,
        spaceAfter=10
    )
    
    cover_subtitle_style = ParagraphStyle(
        'CoverSubtitle',
        parent=styles['Normal'],
        fontName='Helvetica',
        fontSize=13,
        leading=17,
        textColor=colors.HexColor("#86868B"),
        alignment=1,
        spaceAfter=30
    )

    title_style = ParagraphStyle(
        'DocTitle',
        parent=styles['Normal'],
        fontName='Helvetica-Bold',
        fontSize=22,
        leading=26,
        textColor=colors.HexColor("#1D1D1F"),
        spaceAfter=6
    )

    h1_style = ParagraphStyle(
        'Heading1_Custom',
        parent=styles['Normal'],
        fontName='Helvetica-Bold',
        fontSize=14,
        leading=18,
        textColor=colors.HexColor("#1D1D1F"),
        spaceBefore=14,
        spaceAfter=10,
        keepWithNext=True
    )

    body_style = ParagraphStyle(
        'Body_Custom',
        parent=styles['Normal'],
        fontName='Helvetica',
        fontSize=9.5,
        leading=14,
        textColor=colors.HexColor("#424245"),
        spaceAfter=8
    )

    meta_label_style = ParagraphStyle(
        'MetaLabel',
        parent=styles['Normal'],
        fontName='Helvetica-Bold',
        fontSize=9,
        leading=12,
        textColor=colors.HexColor("#1D1D1F")
    )

    meta_val_style = ParagraphStyle(
        'MetaValue',
        parent=styles['Normal'],
        fontName='Helvetica',
        fontSize=9,
        leading=12,
        textColor=colors.HexColor("#86868B")
    )

    code_style = ParagraphStyle(
        'CodeStyle',
        parent=styles['Normal'],
        fontName='Courier',
        fontSize=8,
        leading=11,
        textColor=colors.HexColor("#E4E4E7")
    )

    th_style = ParagraphStyle(
        'TableHeader',
        parent=styles['Normal'],
        fontName='Helvetica-Bold',
        fontSize=8.5,
        leading=10,
        textColor=colors.HexColor("#1D1D1F")
    )

    td_style = ParagraphStyle(
        'TableCell',
        parent=styles['Normal'],
        fontName='Helvetica',
        fontSize=8.5,
        leading=10,
        textColor=colors.HexColor("#1D1D1F")
    )

    story = []

    # ================= PAGE 1: COVER PAGE =================
    story.append(Spacer(1, 140))
    story.append(Paragraph("Apple Supply Chain Risk Analysis", cover_title_style))
    story.append(Paragraph("A Graph Data Science (GDS) Audit Report", cover_subtitle_style))
    story.append(Spacer(1, 15))
    
    # Accent color band
    divider = Table([[""]], colWidths=[letter[0]-108], rowHeights=[3])
    divider.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,-1), colors.HexColor("#0071E3")),
        ('BOTTOMPADDING', (0,0), (-1,-1), 0),
        ('TOPPADDING', (0,0), (-1,-1), 0),
    ]))
    story.append(divider)
    story.append(Spacer(1, 40))
    
    # Cover Metadata Block
    meta_info = Table([
        [Paragraph("Data Source:", meta_label_style), Paragraph("Apple Inc. Supplier List (PDF)", meta_val_style)],
        [Paragraph("Source URL:", meta_label_style), Paragraph("s203.q4cdn.com/367071867/files/doc_downloads/2024/04/Apple-Supplier-List.pdf", meta_val_style)],
        [Paragraph("Methodology:", meta_label_style), Paragraph("Neo4j Graph Database & Graph Data Science (GDS)", meta_val_style)],
        [Paragraph("Report Type:", meta_label_style), Paragraph("Public Supply Chain Centralization Audit", meta_val_style)],
        [Paragraph("Project URL:", meta_label_style), Paragraph("github.com/luckyvyapari/apple-supply-chain-graph", meta_val_style)],
    ], colWidths=[100, letter[0]-208])
    meta_info.setStyle(TableStyle([
        ('VALIGN', (0,0), (-1,-1), 'TOP'),
        ('BOTTOMPADDING', (0,0), (-1,-1), 6),
        ('TOPPADDING', (0,0), (-1,-1), 6),
    ]))
    story.append(meta_info)
    story.append(PageBreak())

    # ================= PAGE 2: EXECUTIVE SUMMARY & SEGMENT 1 =================
    story.append(Paragraph("Apple Supply Chain GDS Audit", title_style))
    story.append(Spacer(1, 8))

    story.append(Paragraph("Executive Summary", h1_style))
    summary_text = (
        "This audit report analyzes Apple's supply chain using Graph Data Science. By modeling "
        "24 verified suppliers and 8 manufacturing regions as nodes and relationships, centrality "
        "and pathfinding algorithms identify structural concentration dependencies and routing flexibilities. "
        "This provides concrete network insights for pivoting production during geopolitical disruptions."
    )
    story.append(Paragraph(summary_text, body_style))
    story.append(Spacer(1, 10))

    # 1. Concentration Risk
    sec1 = []
    sec1.append(Paragraph("1. Manufacturing Concentration Risk", h1_style))
    meta_table_1 = Table([
        [Paragraph("The Risk (Problem):", meta_label_style), Paragraph("Where is Apple's manufacturing too grouped together? If one country shuts down, how many of our suppliers are affected?", meta_val_style)],
        [Paragraph("How We Solve It:", meta_label_style), Paragraph("Count the number of factories in each country. The countries with the most factories represent our biggest single-point dependencies.", meta_val_style)],
        [Paragraph("Math / Algorithm:", meta_label_style), Paragraph("Degree Centrality (gds.degree.stream)", meta_val_style)]
    ], colWidths=[100, letter[0] - 208])
    meta_table_1.setStyle(TableStyle([
        ('VALIGN', (0,0), (-1,-1), 'TOP'),
        ('BOTTOMPADDING', (0,0), (-1,-1), 4),
        ('TOPPADDING', (0,0), (-1,-1), 4),
    ]))
    sec1.append(meta_table_1)
    sec1.append(Spacer(1, 8))

    # Cypher code block with highlighting
    code1_html = (
        "<font color=\"#FF7AB2\"><b>CALL</b></font> <font color=\"#66D9EF\">gds.degree.stream</font>(<font color=\"#FF8170\">'apple-graph'</font>)<br/>"
        "<font color=\"#FF7AB2\"><b>YIELD</b></font> nodeId, score<br/>"
        "<font color=\"#FF7AB2\"><b>WITH</b></font> <font color=\"#66D9EF\">gds.util.asNode</font>(nodeId) <font color=\"#FF7AB2\"><b>AS</b></font> n, score WHERE n<font color=\"#FFCC00\"><b>:Country</b></font><br/>"
        "<font color=\"#FF7AB2\"><b>RETURN</b></font> n.name <font color=\"#FF7AB2\"><b>AS</b></font> country, <font color=\"#66D9EF\">toInteger</font>(score) <font color=\"#FF7AB2\"><b>AS</b></font> supplier_connections,<br/>"
        "       <font color=\"#66D9EF\">round</font>(100.0 * score / 32) <font color=\"#FF7AB2\"><b>AS</b></font> pct_of_all_edges<br/>"
        "<font color=\"#FF7AB2\"><b>ORDER BY</b></font> score <font color=\"#FF7AB2\"><b>DESC</b></font>"
    )
    code_t1 = Table([[Paragraph(code1_html, code_style)]], colWidths=[letter[0] - 108])
    code_t1.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,-1), colors.HexColor("#151518")),
        ('LEFTPADDING', (0,0), (-1,-1), 10),
        ('RIGHTPADDING', (0,0), (-1,-1), 10),
        ('TOPPADDING', (0,0), (-1,-1), 8),
        ('BOTTOMPADDING', (0,0), (-1,-1), 8),
    ]))
    sec1.append(code_t1)
    sec1.append(Spacer(1, 8))

    # Results Table
    t1_data = [[Paragraph("Country", th_style), Paragraph("Supplier Connections", th_style), Paragraph("Exposure Percentage", th_style)]]
    for row in data["concentration"][:4]:
        t1_data.append([
            Paragraph(row["country"], td_style),
            Paragraph(str(row["supplier_connections"]), td_style),
            Paragraph(f"{row['pct_of_all_edges']}%", td_style)
        ])
    t1 = Table(t1_data, colWidths=[160, 160, 160])
    t1.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), colors.HexColor("#F5F5F7")),
        ('LINEBELOW', (0,0), (-1,0), 1.2, colors.HexColor("#E5E5E7")),
        ('LINEBELOW', (0,1), (-1,-1), 0.5, colors.HexColor("#E5E5E7")),
        ('BOTTOMPADDING', (0,0), (-1,-1), 6),
        ('TOPPADDING', (0,0), (-1,-1), 6),
        ('LEFTPADDING', (0,0), (-1,-1), 8),
        ('RIGHTPADDING', (0,0), (-1,-1), 8),
    ]))
    sec1.append(t1)
    story.append(KeepTogether(sec1))
    story.append(PageBreak())

    # ================= PAGE 3: SEGMENT 2 & SEGMENT 3 =================
    # 2. Bridge Suppliers
    sec2 = []
    sec2.append(Paragraph("2. Bridge Suppliers (Multi-Country Capacity)", h1_style))
    meta_table_2 = Table([
        [Paragraph("The Risk (Problem):", meta_label_style), Paragraph("If a country goes offline, which suppliers are flexible enough to shift production because they already operate in multiple countries?", meta_val_style)],
        [Paragraph("How We Solve It:", meta_label_style), Paragraph("Identify \"bridge\" suppliers that connect different countries, showing who can absorb and redirect manufacturing volume.", meta_val_style)],
        [Paragraph("Math / Algorithm:", meta_label_style), Paragraph("Betweenness Centrality (gds.betweenness.stream)", meta_val_style)]
    ], colWidths=[100, letter[0] - 208])
    meta_table_2.setStyle(TableStyle([
        ('VALIGN', (0,0), (-1,-1), 'TOP'),
        ('BOTTOMPADDING', (0,0), (-1,-1), 4),
        ('TOPPADDING', (0,0), (-1,-1), 4),
    ]))
    sec2.append(meta_table_2)
    sec2.append(Spacer(1, 8))

    code2_html = (
        "<font color=\"#FF7AB2\"><b>CALL</b></font> <font color=\"#66D9EF\">gds.betweenness.stream</font>(<font color=\"#FF8170\">'apple-graph'</font>)<br/>"
        "<font color=\"#FF7AB2\"><b>YIELD</b></font> nodeId, score<br/>"
        "<font color=\"#FF7AB2\"><b>WITH</b></font> <font color=\"#66D9EF\">gds.util.asNode</font>(nodeId) <font color=\"#FF7AB2\"><b>AS</b></font> n, score WHERE n<font color=\"#FFCC00\"><b>:Supplier</b></font> <font color=\"#FF7AB2\"><b>AND</b></font> score &gt; 0<br/>"
        "<font color=\"#FF7AB2\"><b>RETURN</b></font> n.name <font color=\"#FF7AB2\"><b>AS</b></font> supplier, <font color=\"#66D9EF\">round</font>(score) <font color=\"#FF7AB2\"><b>AS</b></font> bridge_score<br/>"
        "<font color=\"#FF7AB2\"><b>ORDER BY</b></font> score <font color=\"#FF7AB2\"><b>DESC</b></font>"
    )
    code_t2 = Table([[Paragraph(code2_html, code_style)]], colWidths=[letter[0] - 108])
    code_t2.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,-1), colors.HexColor("#151518")),
        ('LEFTPADDING', (0,0), (-1,-1), 10),
        ('RIGHTPADDING', (0,0), (-1,-1), 10),
        ('TOPPADDING', (0,0), (-1,-1), 8),
        ('BOTTOMPADDING', (0,0), (-1,-1), 8),
    ]))
    sec2.append(code_t2)
    sec2.append(Spacer(1, 8))

    t2_data = [[Paragraph("Supplier", th_style), Paragraph("Bridge Score", th_style)]]
    for row in data["bridge"][:3]:
        t2_data.append([
            Paragraph(row["supplier"], td_style),
            Paragraph(str(row["bridge_score"]), td_style)
        ])
    t2 = Table(t2_data, colWidths=[320, 160])
    t2.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), colors.HexColor("#F5F5F7")),
        ('LINEBELOW', (0,0), (-1,0), 1.2, colors.HexColor("#E5E5E7")),
        ('LINEBELOW', (0,1), (-1,-1), 0.5, colors.HexColor("#E5E5E7")),
        ('BOTTOMPADDING', (0,0), (-1,-1), 6),
        ('TOPPADDING', (0,0), (-1,-1), 6),
        ('LEFTPADDING', (0,0), (-1,-1), 8),
        ('RIGHTPADDING', (0,0), (-1,-1), 8),
    ]))
    sec2.append(t2)
    story.append(KeepTogether(sec2))
    story.append(Spacer(1, 14))

    # 3. Shortest Path Routing
    sec3 = []
    sec3.append(Paragraph("3. Resilience Routing (Taiwan to Thailand)", h1_style))
    meta_table_3 = Table([
        [Paragraph("The Risk (Problem):", meta_label_style), Paragraph("If manufacturing in Taiwan is cut off, how can we route supply chains to Thailand using suppliers present in both regions?", meta_val_style)],
        [Paragraph("How We Solve It:", meta_label_style), Paragraph("Trace the shortest path through the network to pivot production from Taiwan to Thailand with the fewest intermediary steps.", meta_val_style)],
        [Paragraph("Math / Algorithm:", meta_label_style), Paragraph("Dijkstra's Shortest Path (gds.shortestPath.dijkstra.stream)", meta_val_style)]
    ], colWidths=[100, letter[0] - 208])
    meta_table_3.setStyle(TableStyle([
        ('VALIGN', (0,0), (-1,-1), 'TOP'),
        ('BOTTOMPADDING', (0,0), (-1,-1), 4),
        ('TOPPADDING', (0,0), (-1,-1), 4),
    ]))
    sec3.append(meta_table_3)
    sec3.append(Spacer(1, 8))

    code3_html = (
        "<font color=\"#FF7AB2\"><b>MATCH</b></font> (src<font color=\"#FFCC00\"><b>:Country</b></font> {name: <font color=\"#FF8170\">'Taiwan'</font>}), (tgt<font color=\"#FFCC00\"><b>:Country</b></font> {name: <font color=\"#FF8170\">'Thailand'</font>})<br/>"
        "<font color=\"#FF7AB2\"><b>CALL</b></font> <font color=\"#66D9EF\">gds.shortestPath.dijkstra.stream</font>(<font color=\"#FF8170\">'apple-graph'</font>, {sourceNode: src, targetNode: tgt})<br/>"
        "<font color=\"#FF7AB2\"><b>YIELD</b></font> path, totalCost<br/>"
        "<font color=\"#FF7AB2\"><b>RETURN</b></font> [n <font color=\"#FF7AB2\"><b>IN</b></font> <font color=\"#66D9EF\">nodes</font>(path) | <font color=\"#66D9EF\">coalesce</font>(n.name)] <font color=\"#FF7AB2\"><b>AS</b></font> bridge_route, totalCost <font color=\"#FF7AB2\"><b>AS</b></font> hops"
    )
    code_t3 = Table([[Paragraph(code3_html, code_style)]], colWidths=[letter[0] - 108])
    code_t3.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,-1), colors.HexColor("#151518")),
        ('LEFTPADDING', (0,0), (-1,-1), 10),
        ('RIGHTPADDING', (0,0), (-1,-1), 10),
        ('TOPPADDING', (0,0), (-1,-1), 8),
        ('BOTTOMPADDING', (0,0), (-1,-1), 8),
    ]))
    sec3.append(code_t3)
    sec3.append(Spacer(1, 8))

    route_str = " → ".join(data["route"]["bridge_route"])
    hops = data["route"]["hops"]
    sec3.append(Paragraph(f"<b>Optimal Backup Route:</b> <font color=\"#0071E3\"><b>{route_str}</b></font> ({hops} hops)", body_style))
    story.append(KeepTogether(sec3))
    story.append(PageBreak())

    # ================= PAGE 4: SEGMENT 4 & SEGMENT 5 =================
    # 4. Louvain Community Detection
    sec4 = []
    sec4.append(Paragraph("4. Regional Manufacturing Clusters", h1_style))
    meta_table_4 = Table([
        [Paragraph("The Risk (Problem):", meta_label_style), Paragraph("Is our supply chain overly dependent on a single country (like China), or has it separated into distinct independent regions?", meta_val_style)],
        [Paragraph("How We Solve It:", meta_label_style), Paragraph("Group suppliers and countries based on their actual connections to automatically find natural regional clusters.", meta_val_style)],
        [Paragraph("Math / Algorithm:", meta_label_style), Paragraph("Louvain Community Detection (gds.louvain.stream)", meta_val_style)]
    ], colWidths=[100, letter[0] - 208])
    meta_table_4.setStyle(TableStyle([
        ('VALIGN', (0,0), (-1,-1), 'TOP'),
        ('BOTTOMPADDING', (0,0), (-1,-1), 4),
        ('TOPPADDING', (0,0), (-1,-1), 4),
    ]))
    sec4.append(meta_table_4)
    sec4.append(Spacer(1, 8))

    code4_html = (
        "<font color=\"#FF7AB2\"><b>CALL</b></font> <font color=\"#66D9EF\">gds.louvain.stream</font>(<font color=\"#FF8170\">'apple-graph'</font>)<br/>"
        "<font color=\"#FF7AB2\"><b>YIELD</b></font> nodeId, communityId<br/>"
        "<font color=\"#FF7AB2\"><b>WITH</b></font> communityId, <font color=\"#66D9EF\">gds.util.asNode</font>(nodeId) <font color=\"#FF7AB2\"><b>AS</b></font> n<br/>"
        "<font color=\"#FF7AB2\"><b>RETURN</b></font> communityId,<br/>"
        "       <font color=\"#66D9EF\">collect</font>(<font color=\"#FF7AB2\"><b>CASE WHEN</b></font> n<font color=\"#FFCC00\"><b>:Country</b></font> <font color=\"#FF7AB2\"><b>THEN</b></font> n.name <font color=\"#FF7AB2\"><b>END</b></font>) <font color=\"#FF7AB2\"><b>AS</b></font> countries,<br/>"
        "       <font color=\"#66D9EF\">count</font>(<font color=\"#FF7AB2\"><b>CASE WHEN</b></font> n<font color=\"#FFCC00\"><b>:Supplier</b></font> <font color=\"#FF7AB2\"><b>THEN</b></font> 1 <font color=\"#FF7AB2\"><b>END</b></font>) <font color=\"#FF7AB2\"><b>AS</b></font> supplier_count<br/>"
        "<font color=\"#FF7AB2\"><b>ORDER BY</b></font> supplier_count <font color=\"#FF7AB2\"><b>DESC</b></font>"
    )
    code_t4 = Table([[Paragraph(code4_html, code_style)]], colWidths=[letter[0] - 108])
    code_t4.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,-1), colors.HexColor("#151518")),
        ('LEFTPADDING', (0,0), (-1,-1), 10),
        ('RIGHTPADDING', (0,0), (-1,-1), 10),
        ('TOPPADDING', (0,0), (-1,-1), 8),
        ('BOTTOMPADDING', (0,0), (-1,-1), 8),
    ]))
    sec4.append(code_t4)
    sec4.append(Spacer(1, 8))

    t4_data = [[Paragraph("Identified Regional Hub Countries", th_style), Paragraph("Supplier Count", th_style)]]
    for row in data["clusters"]:
        country_list = ", ".join(row["countries"])
        if not country_list:
            country_list = "Single / Local Suppliers"
        t4_data.append([
            Paragraph(country_list, td_style),
            Paragraph(str(row["supplier_count"]), td_style)
        ])
    t4 = Table(t4_data, colWidths=[360, 120])
    t4.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), colors.HexColor("#F5F5F7")),
        ('LINEBELOW', (0,0), (-1,0), 1.2, colors.HexColor("#E5E5E7")),
        ('LINEBELOW', (0,1), (-1,-1), 0.5, colors.HexColor("#E5E5E7")),
        ('BOTTOMPADDING', (0,0), (-1,-1), 6),
        ('TOPPADDING', (0,0), (-1,-1), 6),
        ('LEFTPADDING', (0,0), (-1,-1), 8),
        ('RIGHTPADDING', (0,0), (-1,-1), 8),
    ]))
    sec4.append(t4)
    story.append(KeepTogether(sec4))
    story.append(Spacer(1, 14))

    # 5. Jaccard Node Similarity
    sec5 = []
    sec5.append(Paragraph("5. Supplier Alternatives (Jaccard)", h1_style))
    meta_table_5 = Table([
        [Paragraph("The Risk (Problem):", meta_label_style), Paragraph("If a critical supplier (like Delta Electronics) goes down, who operates in the exact same countries and can quickly replace them?", meta_val_style)],
        [Paragraph("How We Solve It:", meta_label_style), Paragraph("Compare the locations of all suppliers to calculate a similarity score. A high score means they make a great backup option.", meta_val_style)],
        [Paragraph("Math / Algorithm:", meta_label_style), Paragraph("Node Similarity Jaccard (gds.nodeSimilarity.stream)", meta_val_style)]
    ], colWidths=[100, letter[0] - 208])
    meta_table_5.setStyle(TableStyle([
        ('VALIGN', (0,0), (-1,-1), 'TOP'),
        ('BOTTOMPADDING', (0,0), (-1,-1), 4),
        ('TOPPADDING', (0,0), (-1,-1), 4),
    ]))
    sec5.append(meta_table_5)
    sec5.append(Spacer(1, 8))

    code5_html = (
        "<font color=\"#FF7AB2\"><b>CALL</b></font> <font color=\"#66D9EF\">gds.nodeSimilarity.stream</font>(<font color=\"#FF8170\">'apple-graph'</font>)<br/>"
        "<font color=\"#FF7AB2\"><b>YIELD</b></font> node1, node2, similarity<br/>"
        "<font color=\"#FF7AB2\"><b>WITH</b></font> <font color=\"#66D9EF\">gds.util.asNode</font>(node1) <font color=\"#FF7AB2\"><b>AS</b></font> a, <font color=\"#66D9EF\">gds.util.asNode</font>(node2) <font color=\"#FF7AB2\"><b>AS</b></font> b, similarity<br/>"
        "<font color=\"#FF7AB2\"><b>WHERE</b></font> a<font color=\"#FFCC00\"><b>:Supplier</b></font> <font color=\"#FF7AB2\"><b>AND</b></font> b<font color=\"#FFCC00\"><b>:Supplier</b></font> <font color=\"#FF7AB2\"><b>AND</b></font> a.id &lt; b.id <font color=\"#FF7AB2\"><b>AND</b></font> similarity &lt; 1.0<br/>"
        "<font color=\"#FF7AB2\"><b>RETURN</b></font> a.name <font color=\"#FF7AB2\"><b>AS</b></font> supplier_a, b.name <font color=\"#FF7AB2\"><b>AS</b></font> supplier_b, <font color=\"#66D9EF\">round</font>(similarity, 2) <font color=\"#FF7AB2\"><b>AS</b></font> jaccard_similarity<br/>"
        "<font color=\"#FF7AB2\"><b>ORDER BY</b></font> similarity <font color=\"#FF7AB2\"><b>DESC</b></font> <font color=\"#FF7AB2\"><b>LIMIT</b></font> 15"
    )
    code_t5 = Table([[Paragraph(code5_html, code_style)]], colWidths=[letter[0] - 108])
    code_t5.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,-1), colors.HexColor("#151518")),
        ('LEFTPADDING', (0,0), (-1,-1), 10),
        ('RIGHTPADDING', (0,0), (-1,-1), 10),
        ('TOPPADDING', (0,0), (-1,-1), 8),
        ('BOTTOMPADDING', (0,0), (-1,-1), 8),
    ]))
    sec5.append(code_t5)
    sec5.append(Spacer(1, 8))

    t5_data = [[Paragraph("Alternative Backup Supplier", th_style), Paragraph("Footprint Jaccard Similarity Score", th_style)]]
    for row in data["similarity"]:
        t5_data.append([
            Paragraph(row["similar_supplier"], td_style),
            Paragraph(str(row["jaccard_similarity"]), td_style)
        ])
    t5 = Table(t5_data, colWidths=[340, 140])
    t5.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), colors.HexColor("#F5F5F7")),
        ('LINEBELOW', (0,0), (-1,0), 1.2, colors.HexColor("#E5E5E7")),
        ('LINEBELOW', (0,1), (-1,-1), 0.5, colors.HexColor("#E5E5E7")),
        ('BOTTOMPADDING', (0,0), (-1,-1), 6),
        ('TOPPADDING', (0,0), (-1,-1), 6),
        ('LEFTPADDING', (0,0), (-1,-1), 8),
        ('RIGHTPADDING', (0,0), (-1,-1), 8),
    ]))
    sec5.append(t5)
    story.append(KeepTogether(sec5))

    doc.build(story, canvasmaker=NumberedCanvas)
    print(f"Successfully generated PDF report at {filename}")

if __name__ == "__main__":
    out_file = "Apple-Supply-Chain-GDS-Analysis.pdf"
    if len(sys.argv) > 1:
        out_file = sys.argv[1]
    
    db_data = query_db()
    build_pdf(out_file, db_data)
