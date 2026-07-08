# Supply Chain Graph Intelligence — Real Data & Real Analysis

## Introduction

Global supply chain networks are complex and highly interconnected. Traditional tabular database schemas and spreadsheets struggle to visualize dependency paths, bottleneck nodes, and regional clustering behaviors. This project models corporate supply chain disclosures using a Graph Database to run Graph Data Science (GDS) algorithms, answering critical operational questions directly.

## B. The dataset — Apple's own disclosure, not invented

Apple publishes an official **Supplier List** every year (FY2023 edition used here),
covering the top suppliers representing **98% of Apple's direct spend** on materials,
manufacturing, and assembly worldwide.

- Official page: `supplychainreports.apple/Apple-Supplier-List`
- Resolves to Apple's own CDN: `s203.q4cdn.com/367071867/files/doc_downloads/2024/04/Apple-Supplier-List.pdf`
- Fetched and parsed directly (pages 2–8) on 2026-07-07

Every supplier name and every country in `data/seed_real_suppliers.json` is copied verbatim
from that PDF — nothing invented. Where a real supplier manufactures in more than 3
countries per Apple's own disclosure, the country list here is a real subset (not padded,
not fabricated) chosen to fit the Rule of 32 relationship cap.

## C. The real question this answers

Apple has publicly and repeatedly discussed reducing manufacturing concentration risk by
diversifying into India and Vietnam — this is a well-reported strategic priority, not
speculation. This graph makes that risk *measurable* from Apple's own disclosure instead of
anecdotal:

**Live result (verified 2026-07-07, local Neo4j 5 + GDS 2.13.11):**

| Country | Suppliers connected | Share of all 32 edges |
|---|---:|---:|
| **China mainland** | **19** | **59%** |
| Taiwan / South Korea / Vietnam / India / United States / Thailand | 2 each | 6% each |
| Japan | 1 | 3% |

Even in this curated 32-node sample, China mainland outweighs every other country by
roughly 10x — a concrete, data-backed picture of the exact concentration risk Apple's own
leadership has spoken about.

## D. Why Graph Data Science, specifically

- **Degree centrality** turns "which countries matter most" from a guess into a number.
- **Betweenness centrality** on suppliers finds which vendors *already* have multi-country
  footprints — the real answer to "who could absorb volume if one region is disrupted."
  Live result: **Flex Limited** and **Delta Electronics** score highest (58) — both are the
  suppliers with the widest real geographic spread in the sample.
- **Louvain** finds the network's natural regional clusters without being told any of them —
  live result cleanly separated **Taiwan+Thailand** (bridged by Delta Electronics) and
  **Vietnam+India+United States** (bridged by Flex Limited and Foxlink) as distinct
  communities, exactly matching how a supply-chain analyst would group these.
- **Shortest path (Dijkstra)** answers the operational question directly: *"If we need to
  shift volume away from Taiwan toward Thailand, which supplier already bridges both?"*
  Live result: **Taiwan → Delta Electronics → Thailand, 2 hops.**

A spreadsheet can list suppliers and countries. Only a graph can answer "which supplier
is the shortest bridge between two manufacturing bases" or "does this network actually
separate into regions" — which is precisely why graph databases and GDS are needed, not traditional SQL.
