# Medical Imaging Center Ontology

An OWL 2 ontology for a medical imaging center, with HermiT reasoning, SPARQL queries, and a local LLM-to-SPARQL demo. The case study models patients, staff, examinations, equipment, reports, appointments, and billing. **All patient data is synthetic.**

This is a university mini-project for **USTO-MB, Master AI** (Knowledge Representation and Reasoning). It is a learning example, not a production medical system.

This guide takes you from a fresh checkout to a full run. Run every command from the project root.

## Requirements

- **Python 3** with `lxml` and `Pillow`.
- **JDK** (Java 11 or newer) for the HermiT command-line checks.
- **Protégé 5.6.9** to inspect the ontology in the GUI. The `Protege-5.6.9/` folder is not committed: download Protégé 5.6.9 and place it at the project root.
- **Ollama** (optional) with `qwen2.5-coder:7b` for the local LLM demo.

## Ontology diagram

![OntoGraf diagram of the Medical Imaging Center ontology](diagrams/ontograph.svg)

The graph is also available as [`diagrams/ontograph.svg`](diagrams/ontograph.svg). It shows the class hierarchy and the main object-property links between the center, people, examinations, equipment, documents, and transactions.

## 1. Check dependencies

Goal: make sure Python can load the libraries used by the scripts.

Commands:

```bash
python -c "import lxml, PIL; print('ok')"
```

You get `ok`. If the import fails, install the missing packages:

```bash
python -m pip install lxml Pillow
```

## 2. Validate the ontology

Goal: confirm that the ontology has the expected structure and that the 62 individuals are consistent in both RDF files.

Command:

```bash
python scripts/validate_tbox.py
```

You get a list of checks in the terminal. The script ends with `All checks pass.` when everything is valid.

If a check fails, read the message. The expected class, property, and individual counts are defined in `scripts/validate_tbox.py`.

## 3. Open the ontology in Protégé

Goal: inspect the classes, properties, and individuals in the Protégé interface.

Windows:

```text
Protege-5.6.9\Protege.exe
```

Linux:

```bash
./Protege-5.6.9/Protege
```

macOS: open `Protégé.app` from the downloaded Protégé distribution.

Then open:

```text
ontologies/MedicalImagingCenter.rdf
```

Start the reasoner with `Reasoner > HermiT > Start reasoner`.

You get the class hierarchy, the properties and the individuals, with inverse properties and cardinality restrictions checked by HermiT.

If `Start reasoner` fails with `NoClassDefFoundError: gnu/getopt/Getopt`, use the command-line reasoner in step 4.

## 4. Run the HermiT tests

Goal: check that the ontology is coherent and that the inconsistency cases are detected.

Command:

```bash
python scripts/run_reasoner_tests.py
```

You get:

- `screenshots/hermit_output.txt`
- `screenshots/hermit-1.png` to `hermit-6.png`
- `reports/reasoner_final.txt`

The main ontology should be coherent. The test cases that add a disjoint type, a second functional value, or a second cardinality value should be reported as inconsistent.

This step needs a JDK and the `Protege-5.6.9` folder. The script prepares missing Java dependencies in a temporary folder. It can take a while.

## 5. Run the SPARQL queries

Goal: execute the five queries against the ontology and the Wikidata/DBpedia alignments.

Command:

```bash
python scripts/run_sparql.py
```

You get:

```text
reports/sparql_results.md
```

To add a query, edit `sparql/queries.sparql`, give it a name with `# @name`, then run the command again.

The local `rdfkit.py` engine covers only part of SPARQL: `SELECT`, `WHERE`, `FILTER`, `COUNT`, `GROUP BY`, and `LIMIT`. Do not rely on `OPTIONAL` or advanced functions.

## 6. Test the LLM guardrail

Goal: check the SPARQL validator without starting Ollama.

Command:

```bash
python scripts/llm_sparql_demo.py --selftest
```

You get four test results in the terminal. The script ends with a successful count if the guardrail accepts the valid query and rejects the invalid ones.

## 7. Run the LLM demo

Goal: send five English questions to the local model, validate the generated SPARQL, then execute it.

Commands:

```bash
ollama pull qwen2.5-coder:7b
ollama serve
python scripts/llm_sparql_demo.py
```

The model is already configured in `scripts/llm_sparql_demo.py`:

```python
MODEL = "qwen2.5-coder:7b"
```

If you pull a different Ollama tag, change that constant to the same name.

You get:

```text
reports/llm_results.md
```

The model receives the ontology schema, not the data. Send questions in English. The script only calls `localhost:11434`. It uses no API key and no external service.

Ask one custom question:

```bash
python scripts/llm_sparql_demo.py --question "Which doctors have written a prescription?"
```

You get:

```text
reports/llm_question_results.md
```

This leaves `reports/llm_results.md` unchanged. The question must be in English and must fit the ontology vocabulary. The model writes a query to fetch the data; it does not answer from memory.

Optional bonus:

```bash
python scripts/llm_sparql_demo.py --individuals
```

This asks the model for five new individuals. The script checks the class, property, datatype, and name, but never inserts the proposals into the ontology.

## 8. Run the regression and layout tests

Goal: catch broken files, broken links, and scripts that no longer run from the project root.

Commands:

```bash
python scripts/test_project.py
python scripts/test_layout.py
```

You get `OK` from both test suites. `test_layout.py` also checks the Protégé catalog and runs several project scripts from the root, so it can take a bit longer.

## 9. Full run

Goal: regenerate the main results in the intended order.

Commands:

```bash
python scripts/validate_tbox.py
python scripts/run_reasoner_tests.py
python scripts/run_sparql.py
python scripts/llm_sparql_demo.py --selftest
python scripts/test_project.py
python scripts/test_layout.py
```

If Ollama is available, add:

```bash
python scripts/llm_sparql_demo.py
```

## 10. Change the ontology safely

Goal: update the ontology without breaking validation or the generated results.

Steps:

1. Edit `ontologies/MedicalImagingCenter.rdf`.
2. Keep `ontologies/abox.ttl` in sync with it. Both files must describe the same 62 individuals.
3. If you add or remove classes, properties, or individuals, update the expected lists in `scripts/validate_tbox.py` and the related tests.
4. Rerun the validation, reasoner, SPARQL, and test commands.

Commands:

```bash
python scripts/validate_tbox.py
python scripts/run_reasoner_tests.py
python scripts/run_sparql.py
python scripts/test_project.py
python scripts/test_layout.py
```

Do not edit files in `reports/` or `screenshots/` by hand. Rerun the scripts to regenerate them.

## Project map

`projectinfo.md` holds the assignment and tables 1 to 12.

`ontologies/` holds the ontology files:

- `MedicalImagingCenter.rdf`: the full ontology, including the TBox and ABox.
- `abox.ttl`: the same ABox in Turtle, with the 62 individuals.
- `alignments.ttl`: `skos:exactMatch` links to Wikidata and DBpedia.

`scripts/` holds the local RDF/SPARQL engine, validators, test runners, and the LLM demo.

`reasoning/` holds `ReasonerCheck.java` and its compiled class. The program calls HermiT through OWLAPI.

`sparql/` holds `queries.sparql`. Each query has a name after `# @name`.

`reports/` holds generated reports and results.

`screenshots/` holds HermiT proof output. The images are generated from the text result, not from the Protégé interface.

`diagrams/` holds the OntoGraf diagram `ontograph.svg`.

`AGENTS.md` holds instructions for coding agents. You do not need it to run the project.

The final report is `reports/report.md`.

## License

MIT. See [`LICENSE`](LICENSE).
