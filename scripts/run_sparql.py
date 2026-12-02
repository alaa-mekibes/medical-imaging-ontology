#!/usr/bin/env python3
"""Run the five project SPARQL queries and write sparql_results.md.

The local `rdfkit` engine replaces rdflib, whose installation is blocked by
the network in this environment. No network call is made.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

from rdfkit import Graph, execute_query, parse_query, short

ROOT = Path(__file__).resolve().parent.parent
ALIGNMENTS = ROOT / "ontologies" / "alignments.ttl"
QUERIES = ROOT / "sparql" / "queries.sparql"
OUTPUT = ROOT / "reports" / "sparql_results.md"

NAME_RE = re.compile(r"^# @name\s+(\S+)\s*$", re.MULTILINE)


def load_graph() -> Graph:
    graph = Graph()
    graph.parse(ROOT / "ontologies" / "MedicalImagingCenter.rdf")
    graph.parse(ALIGNMENTS, "turtle")
    return graph


def split_queries(text: str) -> list[tuple[str, str]]:
    matches = list(NAME_RE.finditer(text))
    return [
        (match.group(1), text[match.end():matches[index + 1].start()].strip())
        for index, match in enumerate(matches)
        if index + 1 < len(matches)
    ] + [
        (matches[-1].group(1), text[matches[-1].end():].strip())
    ] if matches else []


def markdown_table(columns: list[str], rows: list[dict]) -> list[str]:
    if not rows:
        return ["_(no result)_", ""]
    lines = [
        "| " + " | ".join(columns) + " |",
        "|" + "|".join("---" for _ in columns) + "|",
    ]
    for row in rows:
        lines.append("| " + " | ".join(short(row.get(column)) for column in columns) + " |")
    lines.append("")
    return lines


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    graph = load_graph()
    print(f"Graph loaded: {len(graph.store)} triples")

    sections = [
        "# SPARQL query results",
        "",
        "These results are produced offline with `python scripts/run_sparql.py`. The graph combines",
        "[`MedicalImagingCenter.rdf`](../ontologies/MedicalImagingCenter.rdf) and",
        "[`alignments.ttl`](../ontologies/alignments.ttl). The queries are defined in",
        "[`queries.sparql`](../sparql/queries.sparql).",
        "",
    ]
    failures: list[str] = []
    for name, source in split_queries(QUERIES.read_text(encoding="utf-8")):
        sections.extend([f"## {name}", ""])
        try:
            query = parse_query(source)
            rows = execute_query(graph, query)
            columns = query.variables + ([] if query.count_var is None else ["count"])
            sections.append(f"{len(rows)} row(s) returned.")
            if name == "exam_counts":
                total = sum(row.get("count", 0) for row in rows)
                sections.append(f"Total exams counted: **{total}**.")
            sections.append("")
            sections.extend(markdown_table(columns, rows))
            print(f"{name}: {len(rows)} row(s)")
        except Exception as error:  # an invalid query must not stop the others
            detail = f"{name}: {type(error).__name__} - {error}"
            failures.append(detail)
            sections.append(f"**Error**: {detail}")
            sections.append("")
            print("FAIL " + detail)

    OUTPUT.write_text("\n".join(sections) + "\n", encoding="utf-8")
    print(f"Wrote: {OUTPUT.name}")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
