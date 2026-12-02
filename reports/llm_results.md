# LLM -> SPARQL demo results

Local model: `qwen2.5-coder:7b` queried on `localhost:11434` only.
The model receives the schema (classes, properties, domains, ranges), not the data.
Every query is checked before execution by `validate_query`.

## 1. Which patients have an appointment? Give their last name and first name.

**Generated query:**

```sparql
@prefix : <http://www.semanticweb.org/alaa/ontologies/2026/10/untitled-ontology-5#> .
@prefix rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
@prefix owl: <http://www.w3.org/2002/07/owl#> .
@prefix xsd: <http://www.w3.org/2001/XMLSchema#> .
@prefix skos: <http://www.w3.org/2004/02/skos/core#> .
@prefix wd: <http://www.wikidata.org/entity/> .
@prefix dbp: <http://dbpedia.org/resource/> .
SELECT ?lastName ?firstName WHERE { ?patient a :Patient . ?patient :lastName ?lastName . ?patient :firstName ?firstName . ?patient :booksAppointment ?appointment . } LIMIT 20
```

**success: yes** - 7 row(s).

| lastName | firstName |
|---|---|
| Benali | Amine |
| Khelifi | Sara |
| Haddad | Youssef |
| Bouchema | Inès |
| Brahimi | Karim |
| Chaïb | Nadia |
| Dahmani | Rachid |

## 2. Which exams use an MRI machine? Give the exam and the price.

**Generated query:**

```sparql
@prefix : <http://www.semanticweb.org/alaa/ontologies/2026/10/untitled-ontology-5#> .
@prefix rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
@prefix owl: <http://www.w3.org/2002/07/owl#> .
@prefix xsd: <http://www.w3.org/2001/XMLSchema#> .
@prefix skos: <http://www.w3.org/2004/02/skos/core#> .
@prefix wd: <http://www.wikidata.org/entity/> .
@prefix dbp: <http://dbpedia.org/resource/> .
SELECT ?exam ?price WHERE { ?exam :usesEquipment ?equipment . ?equipment a :MRIMachine . ?exam :examPrice ?price . } LIMIT 20
```

**success: yes** - 3 row(s).

| exam | price |
|---|---|
| MRI001 | 4500.00 |
| MRI002 | 4800.00 |
| MRI003 | 4600.00 |

## 3. How many exams are there per exam type?

**Generated query:**

```sparql
@prefix : <http://www.semanticweb.org/alaa/ontologies/2026/10/untitled-ontology-5#> .
@prefix rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
@prefix owl: <http://www.w3.org/2002/07/owl#> .
@prefix xsd: <http://www.w3.org/2001/XMLSchema#> .
@prefix skos: <http://www.w3.org/2004/02/skos/core#> .
@prefix wd: <http://www.wikidata.org/entity/> .
@prefix dbp: <http://dbpedia.org/resource/> .
SELECT ?type (COUNT(?exam) AS ?count) WHERE { ?exam a ?type . ?type rdfs:subClassOf :MedicalExam . } GROUP BY ?type LIMIT 20
```

**success: yes** - 5 row(s).

| type | count |
|---|---|
| CTScan | 2 |
| MRI | 3 |
| Mammography | 1 |
| Ultrasound | 2 |
| XRay | 2 |

## 4. Which invoices have a payment? Give the number, the status and the amount.

**Generated query:**

```sparql
@prefix : <http://www.semanticweb.org/alaa/ontologies/2026/10/untitled-ontology-5#> .
@prefix rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
@prefix owl: <http://www.w3.org/2002/07/owl#> .
@prefix xsd: <http://www.w3.org/2001/XMLSchema#> .
@prefix skos: <http://www.w3.org/2004/02/skos/core#> .
@prefix wd: <http://www.wikidata.org/entity/> .
@prefix dbp: <http://dbpedia.org/resource/> .
SELECT ?number ?status ?amount WHERE { ?invoice a :Invoice . ?invoice :invoiceNumber ?number . ?invoice :paymentStatus ?status . ?payment :paysInvoice ?invoice . ?payment :amount ?amount . } LIMIT 20
```

**success: yes** - 2 row(s).

| number | status | amount |
|---|---|---|
| FAC-2025-001 | Paid | 4500.00 |
| FAC-2025-002 | Pending | 4800.00 |

## 5. Which local classes are aligned with Wikidata? Give the class and the target.

**Generated query:**

```sparql
@prefix : <http://www.semanticweb.org/alaa/ontologies/2026/10/untitled-ontology-5#> .
@prefix rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
@prefix owl: <http://www.w3.org/2002/07/owl#> .
@prefix xsd: <http://www.w3.org/2001/XMLSchema#> .
@prefix skos: <http://www.w3.org/2004/02/skos/core#> .
@prefix wd: <http://www.wikidata.org/entity/> .
@prefix dbp: <http://dbpedia.org/resource/> .
SELECT ?class ?target WHERE { ?class skos:exactMatch ?target . FILTER (STRSTARTS(?target, "http://www.wikidata.org/entity/")) } LIMIT 20
```

**success: yes** - 8 row(s).

| class | target |
|---|---|
| CTScan | http://www.wikidata.org/entity/Q32566 |
| Doctor | http://www.wikidata.org/entity/Q39631 |
| MRI | http://www.wikidata.org/entity/Q161238 |
| Mammography | http://www.wikidata.org/entity/Q324634 |
| Patient | http://www.wikidata.org/entity/Q181600 |
| Radiologist | http://www.wikidata.org/entity/Q18245236 |
| Ultrasound | http://www.wikidata.org/entity/Q234904 |
| XRay | http://www.wikidata.org/entity/Q3610264 |

## Summary

Successes: **5/5**. Any failures are kept as they are: they show the role of the guardrail.

