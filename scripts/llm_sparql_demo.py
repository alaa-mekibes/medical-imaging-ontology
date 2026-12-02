#!/usr/bin/env python3
"""Local demo: English question -> SPARQL -> answer, with Ollama.

The model (`qwen2.5-coder:7b`) runs on the machine and receives only the
ontology schema. It does not guess the data: it writes a query. A symbolic
guardrail validates the query before execution. No network call is made
outside localhost:11434.

Usage:
    python scripts/llm_sparql_demo.py --selftest     # tests without a model
    python scripts/llm_sparql_demo.py                # five questions
    python scripts/llm_sparql_demo.py --question "..."  # one question
    python scripts/llm_sparql_demo.py --individuals  # neuro-symbolic bonus
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path

from rdfkit import OWL, RDF, RDFS, Graph, execute_query, parse_query, short

ROOT = Path(__file__).resolve().parent.parent
OLLAMA_URL = "http://localhost:11434/api/chat"
MODEL = "qwen2.5-coder:7b"
OUTPUT = ROOT / "reports" / "llm_results.md"
QUESTION_OUTPUT = ROOT / "reports" / "llm_question_results.md"

QUESTIONS = [
    "Which patients have an appointment? Give their last name and first name.",
    "Which exams use an MRI machine? Give the exam and the price.",
    "How many exams are there per exam type?",
    "Which invoices have a payment? Give the number, the status and the amount.",
    "Which local classes are aligned with Wikidata? Give the class and the target.",
]

PREFIX_DECLARATIONS = """@prefix : <http://www.semanticweb.org/alaa/ontologies/2026/10/untitled-ontology-5#> .
@prefix rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
@prefix owl: <http://www.w3.org/2002/07/owl#> .
@prefix xsd: <http://www.w3.org/2001/XMLSchema#> .
@prefix skos: <http://www.w3.org/2004/02/skos/core#> .
@prefix wd: <http://www.wikidata.org/entity/> .
@prefix dbp: <http://dbpedia.org/resource/> ."""


def ensure_prefixes(query: str) -> str:
    """Make the query portable by adding the missing declarations."""
    if "@prefix" in query.lower() or re.search(r"^\s*PREFIX\b", query, re.MULTILINE | re.IGNORECASE):
        return query
    return PREFIX_DECLARATIONS + "\n" + query


def load_graph() -> Graph:
    graph = Graph()
    graph.parse(ROOT / "ontologies" / "MedicalImagingCenter.rdf")
    graph.parse(ROOT / "ontologies" / "alignments.ttl", "turtle")
    return graph


def _names(graph: Graph, type_uri: str) -> list[str]:
    return sorted(
        str(subject).rsplit("#", 1)[-1]
        for subject in graph.subjects("http://www.w3.org/1999/02/22-rdf-syntax-ns#type", type_uri)
        if isinstance(subject, str) and "#" in subject
    )


def schema_text(graph: Graph) -> str:
    """Extract the declared vocabulary: classes, properties, domains and types."""
    classes = _names(graph, OWL + "Class")
    objects = _names(graph, OWL + "ObjectProperty")
    datatypes = _names(graph, OWL + "DatatypeProperty")

    def describe(names: list[str]) -> str:
        lines = []
        for name in names:
            uri = "http://www.semanticweb.org/alaa/ontologies/2026/10/untitled-ontology-5#" + name
            domain = sorted(str(o).rsplit("#", 1)[-1] for o in graph.objects(uri, RDFS + "domain"))
            range_ = sorted(str(o).rsplit("#", 1)[-1] for o in graph.objects(uri, RDFS + "range"))
            detail = f" (domain: {', '.join(domain)}; range: {', '.join(range_)})" if domain or range_ else ""
            lines.append(f"- :{name}{detail}")
        return "\n".join(lines)

    observed: dict[str, set[str]] = {}
    from rdfkit import Literal
    for subject, predicate, obj in graph.triples():
        if isinstance(obj, Literal) and obj.datatype and "#" in str(predicate):
            observed.setdefault(str(predicate).rsplit("#", 1)[-1], set()).add(
                str(obj.datatype).rsplit("#", 1)[-1]
            )

    return (
        "CLASSES\n" + describe(classes)
        + "\n\nOBJECT PROPERTIES\n" + describe(objects)
        + "\n\nDATA PROPERTIES\n" + describe(datatypes)
        + "\n\nOBSERVED DATATYPES\n"
        + "\n".join(f"- :{name} -> {', '.join(sorted(types))}" for name, types in sorted(observed.items()))
    )


FEW_SHOT = [
    (
        "Which patients have an appointment? Give their last name and first name.",
        'SELECT ?lastName ?firstName WHERE { ?patient a :Patient . ?patient :lastName ?lastName . '
        '?patient :firstName ?firstName . ?patient :booksAppointment ?appointment . } LIMIT 20',
    ),
    (
        "Which invoices have a payment? Give the number, the status and the amount.",
        'SELECT ?number ?status ?amount WHERE { ?invoice a :Invoice . '
        '?invoice :invoiceNumber ?number . ?invoice :paymentStatus ?status . '
        '?payment :paysInvoice ?invoice . ?payment :amount ?amount . } LIMIT 20',
    ),
    (
        "Which exams use an MRI machine? Give the exam and the price.",
        'SELECT ?exam ?price WHERE { ?exam :usesEquipment ?equipment . '
        '?equipment a :MRIMachine . ?exam :examPrice ?price . } LIMIT 20',
    ),
    (
        "How many exams are there per exam type?",
        'SELECT ?type (COUNT(?exam) AS ?count) WHERE { ?exam a ?type . '
        '?type rdfs:subClassOf :MedicalExam . } GROUP BY ?type LIMIT 20',
    ),
    (
        "Which local classes are aligned with Wikidata? Give the class and the target.",
        'SELECT ?class ?target WHERE { ?class skos:exactMatch ?target . '
        'FILTER (STRSTARTS(?target, "http://www.wikidata.org/entity/")) } LIMIT 20',
    ),
]


def build_prompt(question: str, schema: str) -> str:
    examples = "\n\n".join(
        f"Question: {q}\nAnswer: {json.dumps({'sparql': s}, ensure_ascii=False)}"
        for q, s in FEW_SHOT
    )
    return (
        "You translate English questions into SPARQL queries for a medical imaging "
        "OWL ontology. Answer only with a JSON object of the form "
        '{"sparql": "..."}.\n\n'
        "Allowed vocabulary (use only these names):\n" + schema + "\n\n"
        "Strict rules:\n"
        "- A single SELECT ... WHERE { ... } LIMIT n query.\n"
        "- Use the ':' prefix for local entities and 'a' for rdf:type.\n"
        "- No PREFIX in your answer: the script adds the declarations afterwards.\n"
        "- No OPTIONAL, UPDATE, DELETE, INSERT, CONSTRUCT, LOAD or ASK.\n"
        "- One triple pattern per line, never a FILTER composed with &&.\n"
        '- For a prefix search: FILTER (STRSTARTS(?variable, "text")).\n'
        "- For alignments, use skos:exactMatch and filter with STRSTARTS on "
        "'http://www.wikidata.org/entity/' to keep only Wikidata.\n"
        "- Exams have a precise type (:MRI, :CTScan...), not directly :MedicalExam: "
        "never put '?exam a :MedicalExam' in a pattern.\n"
        "- To count by type, use '?exam a ?type . ?type rdfs:subClassOf :MedicalExam .' "
        "with COUNT(?exam) and GROUP BY ?type.\n\n"
        "Examples:\n" + examples + "\n\n"
        f"Question: {question}\nAnswer:"
    )


def ask_ollama(prompt: str, timeout: int = 240) -> str:
    payload = json.dumps({
        "model": MODEL,
        "messages": [{"role": "user", "content": prompt}],
        "stream": False,
        "format": "json",
        "options": {"temperature": 0.1},
    }).encode("utf-8")
    request = urllib.request.Request(
        OLLAMA_URL, data=payload, headers={"Content-Type": "application/json"}
    )
    with urllib.request.urlopen(request, timeout=timeout) as response:
        body = json.loads(response.read().decode("utf-8"))
    return body.get("message", {}).get("content", "")


def extract_sparql(response: str) -> str:
    try:
        decoded = json.loads(response)
        if isinstance(decoded, dict) and decoded.get("sparql"):
            return str(decoded["sparql"]).strip()
    except (ValueError, TypeError):
        pass
    fenced = re.search(r"```(?:sparql)?\s*(.*?)```", response, re.DOTALL | re.IGNORECASE)
    if fenced:
        return fenced.group(1).strip()
    match = re.search(r"\bSELECT\b.*?\bLIMIT\s+\d+", response, re.DOTALL | re.IGNORECASE)
    return match.group(0).strip() if match else ""


def vocabulary(graph: Graph) -> set[str]:
    return set(_names(graph, OWL + "Class") + _names(graph, OWL + "ObjectProperty")
               + _names(graph, OWL + "DatatypeProperty"))


def validate_query(query: str, graph: Graph | None = None) -> bool:
    """Symbolic guardrail: single SELECT, LIMIT, declared vocabulary."""
    upper = query.upper()
    forbidden = ("UPDATE", "DELETE", "INSERT", "CONSTRUCT", "LOAD", "CLEAR",
                 "DROP", "ASK", "DESCRIBE", "SERVICE", "OPTIONAL")
    if any(re.search(rf"\b{word}\b", upper) for word in forbidden):
        return False
    if len(re.findall(r"\bSELECT\b", upper)) != 1 or "WHERE" not in upper:
        return False
    if not re.search(r"\bLIMIT\s+\d+\b", upper, re.IGNORECASE):
        return False
    if upper.count("{") != 1 or upper.count("}") != 1:
        return False
    if query.count(";") > 1:
        return False
    if graph is not None:
        allowed = vocabulary(graph)
        for local in re.findall(r"(?<![\w:]):([A-Za-z_]\w*)", query):
            if local not in allowed:
                return False
    return True


def selftest() -> int:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    cases = [
        ("valid query", "SELECT ?x WHERE { ?x a :Patient . } LIMIT 10", True),
        ("UPDATE forbidden", "DELETE WHERE { ?x a :Patient . } LIMIT 1", False),
        ("missing LIMIT", "SELECT ?x WHERE { ?x a :Patient . }", False),
        ("two queries", "SELECT ?x WHERE { ?x a :Patient . } LIMIT 1 ; "
                        "SELECT ?y WHERE { ?y a :Doctor . } LIMIT 1", False),
    ]
    failures = 0
    for label, query, expected in cases:
        result = validate_query(query)
        status = "PASS" if result == expected else "FAIL"
        print(f"[{status}] {label}: expected {expected}, got {result}")
        failures += status == "FAIL"
    print(f"Self-test: {len(cases) - failures}/{len(cases)} passed")
    return 1 if failures else 0


def rows_to_table(rows: list[dict], columns: list[str]) -> list[str]:
    if not rows:
        return ["_(no result)_", ""]
    lines = ["| " + " | ".join(columns) + " |", "|" + "|".join("---" for _ in columns) + "|"]
    for row in rows:
        lines.append("| " + " | ".join(short(row.get(column)) for column in columns) + " |")
    return lines + [""]


def run_demo(graph: Graph, do_individuals: bool, questions: list[str] | None = None,
             output: Path = OUTPUT) -> int:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    questions = QUESTIONS if questions is None else questions
    schema = schema_text(graph)
    sections = [
        "# LLM -> SPARQL demo results",
        "",
        f"Local model: `{MODEL}` queried on `localhost:11434` only.",
        "The model receives the schema (classes, properties, domains, ranges), not the data.",
        "Every query is checked before execution by `validate_query`.",
        "",
    ]
    successes = 0

    for index, question in enumerate(questions, start=1):
        print(f"Question {index}/{len(questions)}: {question}")
        sections.extend([f"## {index}. {question}", ""])
        query = ""
        error = ""
        for attempt in range(2):
            try:
                prompt = build_prompt(question, schema)
                if attempt:
                    prompt += (f"\n\nThe previous query was invalid ({error}). "
                               "Fix it while respecting every rule.")
                response = ask_ollama(prompt)
                query = ensure_prefixes(extract_sparql(response))
                if not validate_query(query, graph):
                    raise ValueError("query rejected by the guardrail")
                parsed = parse_query(query)
                rows = execute_query(graph, parsed)
                if not rows:
                    raise ValueError("query executed but returned no result")
                if index == 5 and any(
                    not str(row.get("target", "")).startswith("http://www.wikidata.org/entity/")
                    for row in rows
                ):
                    raise ValueError("the answer also contains DBpedia targets")
                columns = parsed.variables + ([] if parsed.count_var is None else ["count"])
                sections.extend([
                    "**Generated query:**", "", "```sparql", query, "```", "",
                    f"**success: yes** - {len(rows)} row(s).", "",
                ])
                sections.extend(rows_to_table(rows, columns))
                successes += 1
                print(f"  success: {len(rows)} row(s)")
                break
            except (urllib.error.URLError, TimeoutError, OSError, ValueError) as exc:
                error = str(exc)
                query = query or "(no usable query)"
        else:
            sections.extend([
                "**Generated query:**", "", "```sparql", query, "```", "",
                f"**success: no** - {error}", "",
            ])
            print(f"  failure: {error}")

    sections.extend([
        "## Summary", "",
        f"Successes: **{successes}/{len(questions)}**. "
        "Any failures are kept as they are: they show the role of the guardrail.",
        "",
    ])

    if do_individuals:
        sections.extend(individuals_section(graph, schema))

    output.write_text("\n".join(sections) + "\n", encoding="utf-8")
    print(f"Wrote: {output.name} ({successes}/{len(questions)} successes)")
    return 0 if successes >= min(4, len(questions)) else 1


EXPECTED_TYPES = {
    "lastName": "xsd:string", "firstName": "xsd:string", "phone": "xsd:string",
    "address": "xsd:string", "staffNumber": "xsd:string", "specialty": "xsd:string",
    "invoiceNumber": "xsd:string", "paymentStatus": "xsd:string",
    "equipmentModel": "xsd:string", "birthDate": "xsd:dateTime",
    "appointmentDate": "xsd:dateTime", "issueDate": "xsd:dateTime",
    "maintenanceDate": "xsd:dateTime", "examPrice": "xsd:double",
    "amount": "xsd:double", "examDuration": "xsd:integer",
}
ALLOWED_TYPES = {"xsd:string", "xsd:dateTime", "xsd:double", "xsd:integer"}
def existing_individuals(graph: Graph) -> set[str]:
    return {
        str(subject).rsplit("#", 1)[-1]
        for subject in graph.subjects("http://www.w3.org/1999/02/22-rdf-syntax-ns#type",
                                      OWL + "NamedIndividual")
        if "#" in str(subject)
    }


def individuals_section(graph: Graph, schema: str) -> list[str]:
    """Bonus: the model proposes individuals, we validate them without inserting."""
    prompt = (
        "Propose exactly 5 new individuals for this ontology. Answer only "
        "with a JSON array of the form: "
        '[{"name":"Patient099","class":":Patient","properties":[{"property":":lastName",'
        '"value":"Test","datatype":"xsd:string"}]}]. '
        "Use only the classes and properties below, and the declared datatypes "
        "xsd:string, xsd:dateTime, xsd:double, xsd:integer. "
        "Do not reuse an existing individual name.\n\n" + schema
    )
    sections = ["## Bonus - proposed individuals (not inserted)", ""]
    try:
        raw = ask_ollama(prompt)
        decoded = json.loads(raw)
        if isinstance(decoded, dict):
            decoded = decoded.get("individuals", [])
    except (ValueError, OSError, urllib.error.URLError) as exc:
        sections.append(f"**Error**: {exc}")
        sections.append("")
        return sections

    allowed_classes = set(_names(graph, OWL + "Class"))
    allowed_props = set(_names(graph, OWL + "ObjectProperty") + _names(graph, OWL + "DatatypeProperty"))
    existing = existing_individuals(graph)
    sections.append(f"{len(decoded)} proposal(s) received.")
    sections.append("")
    sections.append("| Individual | Class | Verdict |")
    sections.append("|---|---|---|")
    for item in decoded[:5]:
        if not isinstance(item, dict):
            continue
        name = str(item.get("name", ""))
        classe = str(item.get("class", "")).lstrip(":")
        reasons = []
        if not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]*", name):
            reasons.append("invalid name")
        if name in existing:
            reasons.append("name already used")
        if classe not in allowed_classes:
            reasons.append("undeclared class")
        for assertion in item.get("properties", []):
            prop = str(assertion.get("property", "")).lstrip(":")
            datatype = str(assertion.get("datatype", ""))
            if prop not in allowed_props:
                reasons.append(f"property {prop} is not declared")
            elif prop in EXPECTED_TYPES and datatype != EXPECTED_TYPES[prop]:
                reasons.append(f"wrong datatype {datatype} for {prop}")
            elif prop not in EXPECTED_TYPES and datatype not in ALLOWED_TYPES:
                reasons.append(f"undeclared datatype {datatype}")
        verdict = "valid" if not reasons else "rejected: " + ", ".join(reasons)
        sections.append(f"| {name} | :{classe} | {verdict} |")
    sections.extend([
        "", "No proposal was added to the ontology files: this part only "
        "illustrates the LLM + symbolic validation coupling.", "",
    ])
    return sections


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--selftest", action="store_true", help="test the guardrail without a model")
    parser.add_argument("--question", metavar="TEXT",
                        help="process a single question instead of the five default questions")
    parser.add_argument("--individuals", action="store_true", help="enable the neuro-symbolic bonus")
    args = parser.parse_args()
    if args.selftest:
        return selftest()
    if args.question is not None:
        question = args.question.strip()
        if not question:
            parser.error("--question cannot be empty")
        return run_demo(load_graph(), args.individuals, [question], QUESTION_OUTPUT)
    return run_demo(load_graph(), args.individuals)


if __name__ == "__main__":
    raise SystemExit(main())
