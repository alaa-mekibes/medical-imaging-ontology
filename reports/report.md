# Final report - Automated reasoning, ontologies and knowledge graphs

Project: **Medical imaging center**. This report summarizes the four levels of the assignment and points to the result files for execution details.

## 1. Introduction - KR and statistical learning

**Automated reasoning** (AR, knowledge representation and reasoning) aims to produce conclusions guaranteed by a formal theory. It differs from **statistical learning**, which estimates regularities from examples and returns a probable answer.

| | Automated reasoning | Statistical learning |
|---|---|---|
| Input | Facts + logical axioms | Training dataset |
| Output | Consequence valid in every model | Prediction with a probability |
| Strength | Explainability, logical guarantee | Generalization from noisy data |
| Weakness | Does not guess what is not axiomatized | Can be wrong, depends on the distribution |

Both approaches complement each other in this project: an OWL ontology describes what is **true by definition**, while a local language model turns a question into a query. The logic used here is a **description logic**, descended from first-order logic (FOL) but deliberately restricted to stay decidable: the computation always terminates.

Three forms of inference are useful for the rest of the report:

- **Deduction**: true premises imply a true conclusion. "Every MRI uses an MRI machine; MRI001 is an MRI; therefore MRI001 uses an MRI machine."
- **Induction**: we generalize from observations. "The ten observed exams have a price; therefore every exam probably has a price." This is not a proof.
- **Abduction**: we look for the most plausible explanation. "The patient has a report; the probable explanation is that a radiologist produced it." Again, this is not a guarantee.

HermiT performs deduction. Statistical learning and uncertain reasoning (for example Bayesian networks or fuzzy logic) cover induction and abduction.

## 2. Ontology and the 60 individuals

The [`MedicalImagingCenter.rdf`](../ontologies/MedicalImagingCenter.rdf) file contains the full ontology in RDF/XML (an exchange format read by Protégé): **30 classes**, **26 object properties**, **16 data properties**, **15 restrictions** and **7 groups of disjoint classes**. The [`abox.ttl`](../ontologies/abox.ttl) file is the Turtle serialization of the ABox: the same 60 individuals with the same assertions, but without class or property declarations. Both describe exactly **60 named individuals**: 12 patients, 5 doctors, 4 radiologists, 4 technicians, 3 secretaries, 5 pieces of equipment, 10 exams, 7 appointments, 5 documents, 3 invoices and 2 payments.

The namespace is `http://www.semanticweb.org/alaa/ontologies/2026/10/untitled-ontology-5#`. The data uses only the declared datatypes: `xsd:dateTime` for dates, `xsd:double` for prices and amounts, `xsd:integer` for `examDuration`, `xsd:string` for everything else.

The formal mechanisms added at level 2 are:

- inversion (`owl:inverseOf`), for example `booksAppointment` and `bookedBy`;
- functionality (`owl:FunctionalProperty`) on six properties, including `concernsExam` and `paysInvoice`;
- "exactly 1" cardinality for mandatory relations;
- `someValuesFrom` restrictions, for example `MRI ⊑ ∃usesEquipment.MRIMachine`;
- the defined class `MRIExam ≡ MedicalExam ⊓ ∃usesEquipment.MRIMachine`;
- disjointness, which forbids being both `MRI` and `CTScan`, for example.

The [`validate_tbox.py`](../scripts/validate_tbox.py) script checks all these structural constraints and the consistency of the 60 individuals in both serializations. Run: `python scripts/validate_tbox.py` -> all checks pass.

The [`rdfkit.py`](../scripts/rdfkit.py) file is a small local RDF/SPARQL engine written for this project: it reads RDF/XML and Turtle and executes the `SELECT` queries used here. It was needed because installing `rdflib` was blocked by the network in the work environment. It depends only on `lxml`, which is already present.

## 3. OWL reasoner and inferences

The **HermiT** reasoner (bundled with Protégé 5.6.9) is called through [`ReasonerCheck.java`](../reasoning/ReasonerCheck.java). The six cases are driven by [`run_reasoner_tests.py`](../scripts/run_reasoner_tests.py). The expected and observed results are detailed in [`reasoner_report.md`](reasoner_report.md); the raw output is in [`screenshots/hermit_output.txt`](../screenshots/hermit_output.txt) and the captures in [`screenshots/hermit-1.png`](../screenshots/hermit-1.png) to [`screenshots/hermit-6.png`](../screenshots/hermit-6.png).

Key points:

- the ontology is **consistent**;
- `MRI001`, `MRI002` and `MRI003` are inferred as `MRIExam`, even though that type is not written explicitly;
- the inverses `Appointment001 bookedBy Patient001` and `Invoice001 paidBy Payment001` are inferred;
- adding a disjoint type, a second value for a functional property or a second value for an exactly-1 cardinality makes the ontology **inconsistent**.

On the theory side, HermiT turns axioms into normal forms and then applies **resolution** rules. **Unification** consists in finding the substitution that makes two terms identical (matching `?x` and `MRI001`). **Forward chaining** starts from facts and computes every consequence; **backward chaining** starts from the question and looks for the axioms that prove it. Contradiction detection comes from the absence of a model: if a class is declared disjoint from another, no individual can carry both types.

## 4. Wikidata / DBpedia integration and SPARQL

The [`alignments.ttl`](../ontologies/alignments.ttl) file links 8 local classes to Wikidata and DBpedia through `skos:exactMatch`, for 16 triples: `MRI` -> `Q161238` / `Magnetic_resonance_imaging`, `CTScan` -> `Q32566` / `Computed_tomography`, and so on for `XRay`, `Ultrasound`, `Mammography`, `Patient`, `Doctor` and `Radiologist`.

The five queries are defined in [`queries.sparql`](../sparql/queries.sparql) and executed offline by [`run_sparql.py`](../scripts/run_sparql.py). The commented results are in [`sparql_results.md`](sparql_results.md):

| Query | Result |
|---|---|
| `patients_appointments` | 7 patients with the appointment date |
| `exams_machines` | 10 exams with price and equipment |
| `exam_counts` | 5 types, 10 exams in total |
| `invoices_payments` | 2 invoices with status and amount |
| `wikidata_alignments` | 8 Wikidata targets |

This alignment shows how a local ontology can be connected to open **knowledge graphs**: external identifiers let us match our classes to shared resources without copying data from one system into the other. SPARQL is the query language: we describe the triple pattern we are looking for, and the engine returns the matching variable bindings.

## 5. LLM + knowledge graph

The [`llm_sparql_demo.py`](../scripts/llm_sparql_demo.py) script implements a **text -> SPARQL** chain with the local `qwen2.5-coder:7b` model, served by Ollama on `localhost:11434`. No API key and no external network call is used.

The model receives the schema (classes, properties, domains, ranges, datatypes) and a few examples, then produces a query. A symbolic guardrail checks it before execution: a single `SELECT`, a `LIMIT`, no update command, and declared vocabulary. If the query is invalid or returns nothing, the script asks for one correction. The five questions and their results are in [`llm_results.md`](llm_results.md); the observed outcome is **5/5 successes**. The `python scripts/llm_sparql_demo.py --selftest` self-test validates the guardrail without calling the model.

The `--individuals` mode asks the model to propose five new individuals. Every proposal is checked (declared class, declared property, matching datatype, unused name) and then **not inserted** into the ontology: it is a demonstration of neuro-symbolic coupling, not a data modification.

This architecture is called **neuro-symbolic**: the neural component brings the flexibility of natural language, the symbolic component guarantees that the query stays inside a safe, verifiable logical space.

## 6. Analogical and case-based reasoning

Table 9 of the assignment describes analogies: `MRI` and `CTScan`, `XRay` and `Ultrasound`, `Mammography` and `MRI`. In each pair, the cases share a superclass (`MedicalExam`), a dedicated piece of equipment and the same property chain `usesEquipment`, `performedBy`, `interpretedBy`, `hasResult`.

**Analogical reasoning** and **case-based reasoning** (CBR) consist in finding a similar case and then transferring knowledge: if the MRI produces a report and has a price, we can expect the CT scan to do the same. This transfer is a heuristic: it must then be validated by the reasoner if it becomes an axiom. HermiT does not perform analogy; it only deduces what is formally entailed.

**Uncertain reasoning** comes in when the premises are not certain: Bayesian networks, fuzzy logic, probabilities. **Graph embeddings** (`TransE`, `RotatE`, `ComplEx`) follow the same probabilistic idea: they represent entities and relations in a vector space and estimate the plausibility of a triple. `TransE` models a relation as a translation, `RotatE` as a rotation, `ComplEx` in a complex space for asymmetric relations. These methods can propose missing links, but they do not offer the deductive guarantee of an OWL reasoner: the best use is to combine them, with the model proposing and the reasoner checking.

## 7. Conclusion

The project covers all the required levels. The ontology is complete and structurally validated; HermiT demonstrates the inferences and the inconsistency detections; the classes are aligned with two open graphs and queried through SPARQL; finally a local LLM translates questions into SPARQL under symbolic control.

The main lesson is that reliability does not come from the engine alone: it comes from the **separation of roles**. The OWL schema fixes what is allowed, the reasoner checks consistency, SPARQL queries without modifying, and the LLM only proposes queries that pass the guardrail. This separation makes the system explainable: every result can be traced back to an axiom, a query or a precise validation rule.

Going further, one could add the SWRL rules from table 7 in a separate file (HermiT does not execute them alone), plug in a probabilistic engine for uncertain cases, or enrich the graph embeddings to propose new links for validation.

### Produced files

- Ontologies: [`MedicalImagingCenter.rdf`](../ontologies/MedicalImagingCenter.rdf), [`abox.ttl`](../ontologies/abox.ttl)
- Validation and local engine: [`validate_tbox.py`](../scripts/validate_tbox.py), [`rdfkit.py`](../scripts/rdfkit.py)
- Reasoner: [`ReasonerCheck.java`](../reasoning/ReasonerCheck.java), [`run_reasoner_tests.py`](../scripts/run_reasoner_tests.py), [`reasoner_report.md`](reasoner_report.md), [`screenshots/`](../screenshots/README.md)
- Alignment and SPARQL: [`alignments.ttl`](../ontologies/alignments.ttl), [`queries.sparql`](../sparql/queries.sparql), [`run_sparql.py`](../scripts/run_sparql.py), [`sparql_results.md`](sparql_results.md)
- LLM: [`llm_sparql_demo.py`](../scripts/llm_sparql_demo.py), [`llm_results.md`](llm_results.md)
- Organization: [`README.md`](../README.md), [`test_layout.py`](../scripts/test_layout.py), execution evidence in `reports/` and `screenshots/`
