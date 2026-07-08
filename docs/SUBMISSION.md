# Forum Submission — ready to paste (if used for Round of 32)

**Topic Title:** Round of 32: Apple Supply Chain Concentration Risk Graph – India 🇮🇳

**GraphAcademy Cup Team Profile Link:** https://cup.graphacademy.neo4j.com/teams/country-in

**GraphAcademy Public Profile Username:** _<your GraphAcademy username>_

**Country:** India

**Learning Path Completed:** Graph Data Science — *Get Started with GDS* + *Path Finding with GDS*

**Project Name:** Apple Supply Chain Concentration Risk Graph

---

### Project Description (32–320 words) — currently ~185 words

Apple publishes an official Supplier List every year covering 98% of its direct
manufacturing spend. I modeled 24 real suppliers and the 8 countries where they
manufacture — every name copied verbatim from Apple's own PDF — as a 32-node graph
(8 Country + 24 Supplier, 32 MANUFACTURES_IN relationships).

Apple has publicly discussed reducing China-manufacturing concentration risk for years.
This graph makes that risk measurable instead of anecdotal: degree centrality shows China
mainland holds 59% of all connections in the sample — the next closest country holds 6%.

Betweenness centrality surfaces exactly which suppliers already have multi-country
footprints (Flex Limited, Delta Electronics) — the real answer to "who could absorb volume
if one region is disrupted." Louvain independently rediscovers regional clusters — Taiwan
paired with Thailand, Vietnam paired with India and the US — bridged by those same
suppliers, with no region ever labeled by hand. Dijkstra answers the operational question
directly: the shortest real bridge from Taiwan to Thailand is one supplier, Delta
Electronics, two hops.

A spreadsheet lists suppliers. Only a graph answers "which supplier is the shortest bridge
between two manufacturing bases."

---

**Screenshots:** _(attach 1–3)_
1. Full 32-node network — China mainland's hub visibly dominant vs. every other country
2. Degree centrality result table
3. (optional) Louvain communities or Dijkstra path result

**GitHub / Demo URL:** _<link to this repo — lvbrothers>_

**Additional Notes:** Dataset is Apple's own public disclosure (FY2023 Supplier List, 98% of
direct spend), not synthetic. Node/edge counts and all four GDS results verified live against
a local Neo4j 5 + GDS 2.13.11 instance on 2026-07-07.

---

## Submission checklist
- [ ] Learning path completed and profile public
- [ ] Team Profile Link + username included
- [x] ≤32 nodes (32) and ≤32 relationships (32)
- [x] Description 32–320 words (~185)
- [ ] 1–3 screenshots attached
- [ ] GitHub link included

## Note on dual use
This project was built primarily to demonstrate real Neo4j GDS skill for a specific job
application ([Lead Graph Engineer, Apple Supply Chain Innovation](https://jobs.apple.com/en-us/details/200663815-1052/lead-graph-engineer?board_id=17682)),
using the exact skills that posting lists. Whether to also submit it to the Round of 32
contest — versus the separately-built TrustGraph fraud-detection project — is still an open
decision; see the project memory / OUTLINE for status.
