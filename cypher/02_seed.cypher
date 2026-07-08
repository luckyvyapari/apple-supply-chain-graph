// Apple Supply Chain Concentration Risk Graph — seed the 32-node / 32-edge graph.
// Every supplier name and country here is REAL, taken verbatim from Apple's own
// official Supplier List (FY2023), pages 2-8. 8 Country + 24 Supplier = 32 nodes.
// One MANUFACTURES_IN edge per real (supplier, country) pair = 32 edges.

// ---- Country nodes ----
UNWIND [
  {id:'C_CN', name:'China mainland'},
  {id:'C_TW', name:'Taiwan'},
  {id:'C_JP', name:'Japan'},
  {id:'C_KR', name:'South Korea'},
  {id:'C_VN', name:'Vietnam'},
  {id:'C_IN', name:'India'},
  {id:'C_US', name:'United States'},
  {id:'C_TH', name:'Thailand'}
] AS c
MERGE (n:Country {id: c.id}) SET n.name = c.name;

// ---- Supplier nodes + MANUFACTURES_IN edges ----
UNWIND [
  {id:'S1',  name:'Cheng Uei Precision Industry Co., Ltd. (Foxlink)', countries:['C_CN','C_IN','C_VN']},
  {id:'S2',  name:'Flex Limited',                                     countries:['C_CN','C_IN','C_US']},
  {id:'S3',  name:'Delta Electronics Incorporated',                   countries:['C_CN','C_TW','C_TH']},
  {id:'S4',  name:'Compal Electronics Incorporated',                  countries:['C_CN','C_TH','C_VN']},
  {id:'S5',  name:'BOE Technology Group Company Limited',             countries:['C_CN']},
  {id:'S6',  name:'GigaDevice Semiconductor Incorporated',            countries:['C_CN']},
  {id:'S7',  name:'Cowell E Holdings Incorporated',                   countries:['C_CN']},
  {id:'S8',  name:'Baoji Titanium Industry Co., Ltd.',                countries:['C_CN']},
  {id:'S9',  name:'Beijing Zhong Ke San Huan High-Tech Co., Ltd.',    countries:['C_CN']},
  {id:'S10', name:'China Circuit Technology (Shantou) Corporation',   countries:['C_CN']},
  {id:'S11', name:'Chengdu Homin Technology Company Limited',         countries:['C_CN']},
  {id:'S12', name:'CN Innovations Holdings Limited',                  countries:['C_CN']},
  {id:'S13', name:'Boyd Corporation',                                 countries:['C_CN']},
  {id:'S14', name:'Bichamp Cutting Technology (Hunan) Co., Ltd',      countries:['C_CN']},
  {id:'S15', name:'Fujian Nanping Aluminium Company Limited',         countries:['C_CN']},
  {id:'S16', name:'Global Lighting Technologies',                     countries:['C_CN']},
  {id:'S17', name:'Hama Naka Shoukin Industry Company Limited',       countries:['C_CN']},
  {id:'S18', name:'Cathay Tat Ming (HK) Company Limited',             countries:['C_CN']},
  {id:'S19', name:'Crystal-Optech Co., Ltd.',                         countries:['C_CN']},
  {id:'S20', name:'Cirrus Logic Incorporated',                        countries:['C_TW']},
  {id:'S21', name:'Bumchun Precision Company Limited',                countries:['C_KR']},
  {id:'S22', name:'Derkwoo Electronics Company Limited',              countries:['C_KR']},
  {id:'S23', name:'Dexerials Corporation',                            countries:['C_JP']},
  {id:'S24', name:'Coherent Corporation',                             countries:['C_US']}
] AS s
MERGE (sup:Supplier {id: s.id}) SET sup.name = s.name
WITH sup, s
UNWIND s.countries AS cid
MATCH (co:Country {id: cid})
MERGE (sup)-[:MANUFACTURES_IN]->(co);

// ---- verify ----
MATCH (n) WITH count(n) AS nodes
MATCH ()-[r:MANUFACTURES_IN]->() RETURN nodes, count(r) AS relationships;
