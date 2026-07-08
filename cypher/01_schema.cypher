// Apple Supply Chain Concentration Risk Graph — schema constraints
CREATE CONSTRAINT supplier_id IF NOT EXISTS FOR (s:Supplier) REQUIRE s.id IS UNIQUE;
CREATE CONSTRAINT country_id  IF NOT EXISTS FOR (c:Country)  REQUIRE c.id IS UNIQUE;
