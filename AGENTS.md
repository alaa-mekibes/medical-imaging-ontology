# AGENTS.md

## Scope
- Academic RCR project: medical imaging center ontology (OWL), HermiT reasoning, SPARQL over local RDF/alignments, and local LLM-to-SPARQL demo.
- Focus constraint to preserve: case study includes mini-ontology construction, OWL reasoner use (Protégé/Pellet/HermiT), knowledge-graph integration (Wikidata/DBpedia), and extension toward LLM + Knowledge Graph.

## Layout (project-root relative)
- `ontologies/`: `MedicalImagingCenter.rdf` (full TBox+ABox RDF/XML), `abox.ttl` (ABox Turtle, same 60 named individuals), `alignments.ttl` (`skos:exactMatch` to Wikidata/DBpedia).
- `scripts/`: Python entrypoints and local `rdfkit.py` RDF/SPARQL engine. Run scripts from repo root as `python scripts/<name>.py`.
- `reasoning/`: `ReasonerCheck.java/.class` for OWLAPI+HermiT checks; `scripts/run_reasoner_tests.py` drives cases.
- `sparql/queries.sparql`: named SPARQL queries (`# @name ...`).
- `reports/` and `screenshots/`: generated proofs/results; scripts overwrite specific files here.
- `Protege-5.6.9/`: bundled external tool; do not modify.
- `projectinfo.md`: assignment/spec tables; `catalog-v001.xml` points Protégé at `ontologies/MedicalImagingCenter.rdf`.

## Commands (from repo root)
- `python scripts/validate_tbox.py` — structure/consistency checks for ontology and both serializations.
- `python scripts/run_reasoner_tests.py` — HermiT consistency/inference/inconsistency cases; writes `screenshots/hermit_output.txt`, `reports/reasoner_final.txt`, `screenshots/hermit-*.png`.
- `python scripts/run_sparql.py` — runs `sparql/queries.sparql` over ontology+alignments; writes `reports/sparql_results.md`.
- `python scripts/llm_sparql_demo.py --selftest` — guardrail tests, no model.
- `python scripts/llm_sparql_demo.py` — 5 English questions via local Ollama; writes `reports/llm_results.md`.
- `python scripts/llm_sparql_demo.py --question "..."`: one custom English question; writes `reports/llm_question_results.md`.
- `python scripts/test_project.py` — small regression/unit tests.
- `python scripts/test_layout.py` — layout/link/catalog checks; also executes several scripts from root (can be slower).

## Environment / Gotchas
- Python 3 with `lxml` and `Pillow` required. No package manifest; deps are assumed present.
- `rdfkit.py` is a local dependency-free (beyond lxml) RDF/XML+Turtle+limited-SPARQL engine used because rdflib install was blocked; prefer extending it only for forms already used by this project.
- Reasoner tests require a JDK and `Protege-5.6.9/`. `run_reasoner_tests.py` auto-extracts missing OWLAPI jars and compiles automaton stubs/ReasonerCheck in a temp dir; avoid hardcoded machine paths.
- LLM demo uses Ollama at `localhost:11434` with model `qwen2.5-coder:7b`; no external API/network expected. Use `--selftest` when model unavailable.
- Script imports assume normal `python scripts/...` execution (script dir on `sys.path`), e.g. `from rdfkit import ...`, `from validate_tbox import ...`.
- `test_layout.py` enforces root cleanliness, expected deliverable locations, catalog target, markdown link resolution, and that key scripts run from project root. Update it when intentionally moving deliverables.
- Reports/screenshots contain execution evidence; regenerate via scripts rather than hand-editing generated outputs unless the task is documentation.
