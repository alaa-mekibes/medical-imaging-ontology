# Reasoning report - HermiT on the Medical Imaging Center ontology

This report documents the verification of the ontology with the **HermiT** reasoner, executed from the command line through the OWLAPI library bundled with Protégé 5.6.9. The commands are reproducible: `python scripts/validate_tbox.py`, then `python scripts/run_reasoner_tests.py`.

## 1. Method and prerequisites

- Loaded file: [`MedicalImagingCenter.rdf`](../ontologies/MedicalImagingCenter.rdf) (TBox + ABox, 62 named individuals).
- Prior structural validation: [`validate_tbox.py`](../scripts/validate_tbox.py). Before the fixes it failed on missing classes, properties, inverses and restrictions; after the fixes, **all checks pass**.
- Why a Java program instead of the "Start reasoner" button? The HermiT launcher bundled with Protégé fails here with `NoClassDefFoundError: gnu/getopt/Getopt`. `ReasonerCheck.java` calls the same `org.semanticweb.HermiT.Reasoner` class directly, so the reasoning engine is identical. Two dependencies missing from the installation (internal OWLAPI libraries and `dk.brics.automaton`) are extracted and compiled automatically into a temporary folder by `run_reasoner_tests.py`; this changes neither the ontology nor the logical results and stays reproducible on any machine with a JDK.
- Filtered raw output: [`screenshots/hermit_output.txt`](../screenshots/hermit_output.txt). One image per case: [`screenshots/hermit-1.png`](../screenshots/hermit-1.png) to [`screenshots/hermit-6.png`](../screenshots/hermit-6.png). These images are captures of the text result, not of the Protégé GUI; the procedure to redo the captures in the GUI is in [`screenshots/README.md`](../screenshots/README.md).

## 2. Expected / observed results (table 8 of the assignment)

| # | Test | Expected (table 8) | Observed | Evidence |
|---|------|--------------------|----------|----------|
| 1 | `MRI001` uses `MRIMachine001` (type `MRIMachine`) | `MRI001` is an `MRI` with an equipment link | `MRI001` keeps type `MRI`; `usesEquipment` → `MRIMachine001`, inverse `usedBy` inferred | `hermit-1.png` |
| 2 | `Patient001 booksAppointment Appointment001` | inverse `bookedBy` inferred | `Appointment001 bookedBy → Patient001` | `hermit-1.png` |
| 3 | `MRI001` typed as both `MRI` and `CTScan` | inconsistency (disjointness) | `coherent=false` | `hermit-2.png` |
| 4 | `Invoice001` with two `generatedBy` | inconsistency (functional through the inverse) | `coherent=false` | `hermit-3.png` |
| 5 | `Appointment001` with two `concernsExam` | inconsistency (exactly-1 cardinality) | `coherent=false` | `hermit-4.png` |
| 6 | `Payment001 paysInvoice Invoice001` | consistent, inverse `paysInvoice` inferred | `Invoice001 paidBy → Payment001`; `Invoice002 paidBy → Payment002` | `hermit-1.png` |

Additional cases from table 12:

| Test | Action | Expected | Observed | Evidence |
|------|--------|----------|----------|----------|
| T1 | `MRI001` also `CTScan` | inconsistent | `coherent=false` | `hermit-2.png` |
| T2 | two `generatedBy` on `Invoice001` | inconsistent | `coherent=false` | `hermit-3.png` |
| T3 | two `concernsExam` on `Appointment001` | inconsistent | `coherent=false` | `hermit-4.png` |
| T4 | `MRI001` without an explicit equipment assertion | - | consistent; the restriction `MRI ⊑ ∃usesEquipment.MRIMachine` still entails an anonymous equipment filler | `hermit-5.png` |
| T5 | `Patient001` also `Doctor` | inconsistent | `coherent=false` | `hermit-6.png` |

The final ontology is **consistent** (`coherent=true`). Test T4 is kept on purpose: it shows the difference between an explicit fact and a logical consequence - the reasoner does not need the `usesEquipment` assertion to conclude, because the TBox axiom guarantees the existence of an MRI machine.

## 3. What the reasoner does, in simple terms

An OWL reasoner is a **deduction** engine: it starts from the facts written in the ontology and from logical rules (classes, restrictions, disjointness, inverses, cardinality), then computes every consequence that is true in **all** possible models.

- **Forward chaining**: start from the facts (`MRI001` is an `MRI`, an `MRI` necessarily uses an `MRIMachine`) and move forward to the conclusion (`MRI001` uses some `MRIMachine`, so `MRIMachine001` is linked back through `usedBy`).
- **Backward chaining**: to answer "does `MRI001` use an `MRIMachine`?", the reasoner starts from the question and searches backwards for the axioms that could prove it.
- **Resolution and unification**: HermiT turns OWL axioms into normalized logical forms, then applies resolution rules; unification consists in finding the substitutions that make two expressions identical (for example matching `?x` with `MRI001`).
- **Contradiction detection**: if we state at the same time that `MRI001` is an `MRI` and a `CTScan`, while an `owl:AllDisjointClasses` group forbids that double membership, no model exists: the ontology becomes inconsistent. Likewise, two values for a functional property or for an "exactly 1" cardinality violate a constraint and make the model impossible.

The logic used here is a **description logic** (a subfamily of first-order logic): it is deliberately restricted so that reasoning stays decidable and terminates, unlike full first-order logic.

## 4. Links with the rest of the assignment

The inferences computed here are **symbolic**: they depend on no statistics and no training. The next section of the project adds two complements: SPARQL queries over the same data (explicit querying) and a local language model that translates a question into SPARQL. The reasoner keeps guaranteeing that any knowledge injected stays compatible with the axioms.

Analogical reasoning (table 9 of the assignment) is not executed by HermiT: HermiT only deduces what is formally entailed. However, the shared modeling (`MedicalExam`, `usesEquipment`, `performedBy`, `interpretedBy`) creates a common structure between MRI, CTScan, XRay and Ultrasound, that is, the ground on which case-based reasoning can later rely.

## 5. LLM → SPARQL complement (neuro-symbolic approach)

The [`llm_sparql_demo.py`](../scripts/llm_sparql_demo.py) script adds a **neural** layer in front of the **symbolic** graph:

1. `schema_text()` extracts the classes, properties, domains and ranges from the ontology, as well as the observed datatypes.
2. `build_prompt()` provides this schema to the local `qwen2.5-coder:7b` model with five question/query examples and explicit rules.
3. The model receives an English question and returns a JSON object containing a SPARQL query. It sees **no individual data**, only the schema: it therefore cannot invent individual names. The script then adds the missing `@prefix` declarations so that the query is portable to a standard SPARQL engine.
4. `validate_query()` acts as the symbolic guardrail: a single `SELECT` query, a `LIMIT`, no `UPDATE`/`DELETE`/`INSERT`/`CONSTRUCT`/`LOAD`/`OPTIONAL`, balanced braces and strictly declared vocabulary.
5. The validated query is executed on the same graph as the classic SPARQL queries, and the results are written to [`llm_results.md`](llm_results.md).

Observed outcome: **5 queries out of 5** were generated, validated and executed successfully (7 patients, 3 MRI exams, 5 exam types totaling 10 exams, 2 invoices with a payment - one paid and one pending -, 8 Wikidata alignments). The `--selftest` mode validates the guardrail on 4 cases (1 valid, 3 invalid) without any model call. The `--individuals` mode asks the model to propose 5 individuals: the proposals are checked (declared class, declared property, matching datatype, unused name) and then **never inserted** into the ontology files.

This coupling illustrates the neuro-symbolic principle: the neural network brings the flexibility of natural-language translation, while the symbolic side guarantees that the query stays inside a safe, interpretable logical space. An LLM alone could write a syntactically valid but semantically wrong query (for example requiring `?exam a :MedicalExam` while exams are typed `MRI`, `CTScan`, etc.): validation and a non-empty check detect and correct that case.

From the graph-model perspective, methods such as **TransE**, **RotatE** or **ComplEx** learn numerical embeddings of entities and relations in order to predict missing triples through geometric similarity. They are useful to complete a graph when logic is not enough, but they do not replace the reasoner: their predictions are probabilistic, whereas HermiT only concludes by deduction. Analogical reasoning / CBR (table 9) sits between the two: similar cases are found through a common structure (`MRI` ↔ `CTScan`, `MRIMachine` ↔ `CTScanner`), then knowledge is transferred and must subsequently be verified by the reasoner before being accepted as an axiom.
