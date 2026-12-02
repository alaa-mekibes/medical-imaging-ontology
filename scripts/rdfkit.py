#!/usr/bin/env python3
"""Small local RDF/SPARQL engine with no network dependency.

It covers exactly the RDF/XML, Turtle and SPARQL forms used by this project:
triples, resources, typed literals, OWL restrictions, RDF collections,
SELECT/WHERE/FILTER/COUNT/GROUP BY/LIMIT.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Iterator

from lxml import etree

RDF = "http://www.w3.org/1999/02/22-rdf-syntax-ns#"
RDFS = "http://www.w3.org/2000/01/rdf-schema#"
OWL = "http://www.w3.org/2002/07/owl#"
XSD = "http://www.w3.org/2001/XMLSchema#"
SKOS = "http://www.w3.org/2004/02/skos/core#"
SWRL = "http://www.w3.org/2003/11/swrl#"
BASE_HASH = "http://www.semanticweb.org/alaa/ontologies/2026/10/untitled-ontology-5#"
BASE_SLASH = "http://www.semanticweb.org/alaa/ontologies/2026/10/untitled-ontology-5/"

NS = {
    "": BASE_HASH,
    "rdf": RDF,
    "rdfs": RDFS,
    "owl": OWL,
    "xsd": XSD,
    "skos": SKOS,
    "swrl": SWRL,
}

XML_NS = {
    "rdf": RDF,
    "rdfs": RDFS,
    "owl": OWL,
    "xsd": XSD,
    "skos": SKOS,
    "swrl": SWRL,
    "ns0": BASE_HASH,
}


class URIRef(str):
    """An RDF resource identified by an IRI."""

    def __new__(cls, value: object) -> "URIRef":
        return super().__new__(cls, str(value))


class BNode(str):
    """An anonymous RDF node."""

    def __new__(cls, value: object) -> "BNode":
        return super().__new__(cls, str(value))


class Variable(str):
    """A SPARQL variable (?x)."""

    def __new__(cls, value: object) -> "Variable":
        return super().__new__(cls, str(value))


@dataclass(frozen=True)
class Literal:
    value: str
    datatype: str | None = None
    lang: str | None = None

    def __str__(self) -> str:
        return self.value


Term = URIRef | BNode | Literal
PatternTerm = Term | Variable
Triple = tuple[Term, URIRef, Term]


def qname(uri: str) -> str:
    """Return the prefixed form of a known IRI, otherwise <IRI>."""
    for prefix, namespace in NS.items():
        if uri.startswith(namespace) and (prefix or uri.startswith(BASE_HASH)):
            local = uri[len(namespace):]
            if local:
                return f"{prefix}:{local}"
    return f"<{uri}>"


def xml_qname(uri: str) -> str:
    """Return the qualified XML element name for a predicate IRI."""
    for prefix, namespace in XML_NS.items():
        if uri.startswith(namespace):
            local = uri[len(namespace):]
            if local and re.fullmatch(r"[A-Za-z_][\w.-]*", local):
                return f"{prefix}:{local}"
    raise ValueError(f"predicate IRI cannot be serialized to RDF/XML: {uri}")


def escape_xml(value: str) -> str:
    return (value.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"))


def escape_turtle(value: str) -> str:
    return value.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n")


def split_outside(text: str, separator: str) -> list[str]:
    """Split while ignoring separators inside strings and IRIs."""
    parts: list[str] = []
    buffer: list[str] = []
    in_string = False
    in_iri = False
    escaped = False
    for char in text:
        if in_string:
            buffer.append(char)
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == '"':
                in_string = False
            continue
        if in_iri:
            buffer.append(char)
            if char == ">":
                in_iri = False
            continue
        if char == '"':
            in_string = True
            buffer.append(char)
            continue
        if char == "<":
            in_iri = True
            buffer.append(char)
            continue
        if char == separator:
            parts.append("".join(buffer))
            buffer = []
            continue
        buffer.append(char)
    parts.append("".join(buffer))
    return parts


def split_first_space(text: str) -> tuple[str, str]:
    parts = re.split(r"\s+", text.strip(), maxsplit=1)
    if not parts:
        return "", ""
    return parts[0], parts[1] if len(parts) > 1 else ""


class Graph:
    """A set of triples with RDF/XML and Turtle parsing and serialization."""

    def __init__(self) -> None:
        self.store: set[Triple] = set()
        self._bnode_counter = 0

    def add(self, subject: Term, predicate: URIRef, obj: Term) -> None:
        self.store.add((subject, URIRef(predicate), obj))

    def triples(self, subject: Term | None = None, predicate: URIRef | None = None,
                obj: Term | None = None) -> Iterator[Triple]:
        for s, p, o in sorted(self.store, key=lambda t: (str(t[0]), str(t[1]), str(t[2]))):
            if subject is not None and s != subject:
                continue
            if predicate is not None and p != predicate:
                continue
            if obj is not None and o != obj:
                continue
            yield s, p, o

    def subjects(self, predicate: URIRef | None = None, obj: Term | None = None) -> set[Term]:
        return {s for s, _, _ in self.triples(predicate=predicate, obj=obj)}

    def objects(self, subject: Term | None = None, predicate: URIRef | None = None) -> set[Term]:
        return {o for _, _, o in self.triples(subject=subject, predicate=predicate)}

    def subject_objects(self, predicate: URIRef | None = None) -> set[tuple[Term, Term]]:
        return {(s, o) for s, _, o in self.triples(predicate=predicate)}

    def new_bnode(self, hint: str = "b") -> BNode:
        self._bnode_counter += 1
        return BNode(f"_:n{self._bnode_counter}{hint}")

    def parse(self, path: Path | str, fmt: str | None = None) -> None:
        path = Path(path)
        if fmt == "turtle" or path.suffix.lower() == ".ttl":
            self.parse_turtle(path)
        else:
            self.parse_rdfxml(path)

    def parse_rdfxml(self, path: Path | str) -> None:
        tree = etree.parse(str(path))
        root = tree.getroot()
        rdf_type = URIRef(RDF + "type")
        rdf_resource = f"{{{RDF}}}resource"
        rdf_nodeid = f"{{{RDF}}}nodeID"
        rdf_about = f"{{{RDF}}}about"
        rdf_datatype = f"{{{RDF}}}datatype"
        rdf_parsetype = f"{{{RDF}}}parseType"
        rdf_first = URIRef(RDF + "first")
        rdf_rest = URIRef(RDF + "rest")
        rdf_nil = URIRef(RDF + "nil")

        def tag_uri(tag: str) -> URIRef:
            if tag.startswith("{"):
                ns, local = tag[1:].split("}", 1)
                uri = ns + local
            else:
                uri = tag
            if uri.startswith(BASE_SLASH):
                uri = BASE_HASH + uri[len(BASE_SLASH):]
            return URIRef(uri)

        def literal_of(element: etree._Element, text: str | None) -> Literal:
            datatype = element.get(rdf_datatype)
            lang = element.get("{http://www.w3.org/XML/1998/namespace}lang")
            return Literal(text or "", URIRef(datatype) if datatype else None, lang)

        def object_of(element: etree._Element) -> Term:
            resource = element.get(rdf_resource)
            if resource:
                return URIRef(resource)
            nodeid = element.get(rdf_nodeid)
            if nodeid:
                return BNode("_" + nodeid)
            return literal_of(element, element.text)

        def parse_collection(element: etree._Element, predicate: URIRef) -> None:
            items = [child for child in element if isinstance(child.tag, str)]
            head: Term = rdf_nil
            for item in reversed(items):
                node = self.new_bnode("list")
                item_subject = self._subject_of(item, node)
                self._describe(item, item_subject, node)
                self.add(node, rdf_first, item_subject)
                self.add(node, rdf_rest, head)
                head = node
            self.add(self._current_subject, predicate, head)

        self._current_subject: Term = BNode("_:root")

        def parse_child(element: etree._Element, subject: Term) -> None:
            predicate = tag_uri(element.tag)
            parsetype = element.get(rdf_parsetype)
            if parsetype == "Collection":
                self._current_subject = subject
                parse_collection(element, predicate)
                return
            if predicate == rdf_type:
                obj = object_of(element)
                self.add(subject, rdf_type, obj)
                return
            children = [child for child in element if isinstance(child.tag, str)]
            if children or (element.get(rdf_resource) is None and element.get(rdf_nodeid) is None
                            and len(element) == 0 and not (element.text or "").strip()):
                nested = BNode("_" + element.get(rdf_nodeid)) if element.get(rdf_nodeid) else self.new_bnode("res")
                self._describe(element, nested, nested)
                self.add(subject, predicate, nested)
            else:
                self.add(subject, predicate, object_of(element))

        def describe(element: etree._Element, subject: Term, fallback: Term) -> None:
            tag = element.tag
            if isinstance(tag, str) and tag != str(rdf_type) and subject in {fallback}:
                pass
            if isinstance(tag, str) and tag.startswith("{") and tag_uri(tag) != rdf_type:
                self.add(subject, rdf_type, tag_uri(tag))
            for attr_name, attr_value in element.attrib.items():
                if attr_name in (rdf_about, rdf_nodeid, rdf_datatype, rdf_resource, rdf_parsetype):
                    continue
                self.add(subject, tag_uri(attr_name), Literal(attr_value))
            for child in element:
                if isinstance(child.tag, str):
                    parse_child(child, subject)

        self._describe = describe
        self._subject_of = lambda element, fallback: (
            URIRef(element.get(rdf_about)) if element.get(rdf_about)
            else BNode("_" + element.get(rdf_nodeid)) if element.get(rdf_nodeid)
            else fallback
        )

        for element in root:
            if not isinstance(element.tag, str):
                continue
            subject = self._subject_of(element, self.new_bnode("top"))
            describe(element, subject, subject)

    def parse_turtle(self, path: Path | str) -> None:
        text = Path(path).read_text(encoding="utf-8")
        prefixes = dict(NS)
        prefix_pattern = re.compile(r"(?:@prefix|PREFIX)\s+([^\s:]*):\s*<([^>]+)>\s*\.", re.IGNORECASE)
        for match in prefix_pattern.finditer(text):
            prefixes[match.group(1)] = match.group(2)
        text = prefix_pattern.sub(" ", text)
        text = self._strip_comments(text)
        for statement in split_outside(text, "."):
            statement = statement.strip()
            if not statement:
                continue
            chunks = [chunk.strip() for chunk in split_outside(statement, ";") if chunk.strip()]
            if not chunks:
                continue
            subject_token, first_remainder = split_first_space(chunks[0])
            subject = self._term(subject_token, prefixes)
            if subject is None:
                continue
            pairs = [first_remainder] + chunks[1:]
            for pair in pairs:
                predicate_token, objects_text = split_first_space(pair)
                predicate = self._term(predicate_token, prefixes)
                if predicate is None:
                    continue
                for object_text in split_outside(objects_text, ","):
                    obj = self._term(object_text.strip(), prefixes)
                    if obj is not None:
                        self.add(subject, URIRef(predicate), obj)

    @staticmethod
    def _strip_comments(text: str) -> str:
        result: list[str] = []
        in_string = False
        in_iri = False
        escaped = False
        skip_to_eol = False
        for char in text:
            if skip_to_eol:
                if char in "\r\n":
                    skip_to_eol = False
                    result.append(char)
                continue
            if in_string:
                result.append(char)
                if escaped:
                    escaped = False
                elif char == "\\":
                    escaped = True
                elif char == '"':
                    in_string = False
                continue
            if in_iri:
                result.append(char)
                if char == ">":
                    in_iri = False
                continue
            if char == '"':
                in_string = True
                result.append(char)
                continue
            if char == "<":
                in_iri = True
                result.append(char)
                continue
            if char == "#":
                while result and result[-1] not in "\r\n":
                    result.pop()
                skip_to_eol = True
                continue
            result.append(char)
        return "".join(result)

    @classmethod
    def _term(cls, token: str, prefixes: dict[str, str]) -> Term | None:
        token = token.strip()
        if not token:
            return None
        if token == "a":
            return URIRef(RDF + "type")
        if token.startswith("<") and token.endswith(">"):
            return URIRef(token[1:-1])
        if token.startswith("_:"):
            return BNode(token)
        if token.startswith('"'):
            match = re.match(r'^"((?:\\.|[^"\\])*)"(?:\^\^(\S+)|@([A-Za-z-]+))?$', token)
            if not match:
                return None
            value = match.group(1).replace('\\"', '"').replace("\\\\", "\\").replace("\\n", "\n")
            datatype = cls._term(match.group(2), prefixes) if match.group(2) else None
            return Literal(value, URIRef(datatype) if datatype else None, match.group(3))
        if token in ("true", "false"):
            return Literal(token, URIRef(XSD + "boolean"))
        if re.fullmatch(r"[+-]?\d+", token):
            return Literal(token, URIRef(XSD + "integer"))
        if re.fullmatch(r"[+-]?\d+\.\d+", token):
            return Literal(token, URIRef(XSD + "decimal"))
        if ":" in token:
            prefix, local = token.split(":", 1)
            if prefix in prefixes:
                return URIRef(prefixes[prefix] + local)
        return URIRef(token)

    def serialize_turtle(self, path: Path | str) -> None:
        lines = ["@prefix :        <" + BASE_HASH + "> ."]
        for prefix in ("rdf", "rdfs", "owl", "xsd", "skos", "swrl"):
            lines.append(f"@prefix {prefix + ':':<8} <{NS[prefix]}> .")
        lines.append("")
        grouped: dict[Term, list[tuple[URIRef, Term]]] = {}
        for s, p, o in self.triples():
            grouped.setdefault(s, []).append((p, o))
        for subject in sorted(grouped, key=str):
            predicates: dict[URIRef, list[Term]] = {}
            for predicate, obj in grouped[subject]:
                predicates.setdefault(predicate, []).append(obj)
            chunks: list[str] = []
            for predicate, objects in predicates.items():
                values = ", ".join(self._turtle_term(obj) for obj in sorted(objects, key=str))
                chunks.append(f"    {qname(predicate)} {values}")
            lines.append(f"{self._turtle_term(subject)} " + " ;\n".join(chunks) + " .")
            lines.append("")
        Path(path).write_text("\n".join(lines), encoding="utf-8")

    def _turtle_term(self, term: Term) -> str:
        if isinstance(term, Literal):
            suffix = f"^^{qname(term.datatype)}" if term.datatype else (f"@{term.lang}" if term.lang else "")
            return f'"{escape_turtle(term.value)}"{suffix}'
        if isinstance(term, BNode):
            return term
        return qname(term)

    def serialize_rdfxml(self, path: Path | str) -> None:
        declarations = "\n".join(
            f'     xmlns:{prefix}="{uri}"' for prefix, uri in XML_NS.items() if prefix != "ns0"
        )
        lines = [
            '<?xml version="1.0"?>',
            f'<rdf:RDF xmlns="{BASE_HASH}"',
            f'     xml:base="{BASE_SLASH}"',
            '     xmlns:owl="http://www.w3.org/2002/07/owl#"',
            '     xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#"',
            '     xmlns:rdfs="http://www.w3.org/2000/01/rdf-schema#"',
            '     xmlns:xsd="http://www.w3.org/2001/XMLSchema#"',
            '     xmlns:skos="http://www.w3.org/2004/02/skos/core#"',
            '     xmlns:swrl="http://www.w3.org/2003/11/swrl#"',
            '     xmlns:ns0="http://www.semanticweb.org/alaa/ontologies/2026/10/untitled-ontology-5#">',
        ]
        grouped: dict[Term, list[tuple[URIRef, Term]]] = {}
        for s, p, o in self.triples():
            grouped.setdefault(s, []).append((p, o))
        for subject in sorted(grouped, key=str):
            attributes = (
                f'rdf:about="{escape_xml(str(subject))}"' if isinstance(subject, URIRef)
                else f'rdf:nodeID="{escape_xml(str(subject)[1:])}"'
            )
            lines.append(f"    <rdf:Description {attributes}>")
            for predicate, obj in grouped[subject]:
                element = xml_qname(predicate)
                if isinstance(obj, URIRef):
                    lines.append(f'        <{element} rdf:resource="{escape_xml(str(obj))}"/>')
                elif isinstance(obj, BNode):
                    lines.append(f'        <{element} rdf:nodeID="{escape_xml(str(obj)[1:])}"/>')
                else:
                    datatype = f' rdf:datatype="{escape_xml(str(obj.datatype))}"' if obj.datatype else ""
                    lines.append(f"        <{element}{datatype}>{escape_xml(obj.value)}</{element}>")
            lines.append("    </rdf:Description>")
        lines.append("</rdf:RDF>")
        Path(path).write_text("\n".join(lines) + "\n", encoding="utf-8")


@dataclass
class Query:
    variables: list[str]
    count_var: str | None
    distinct: bool
    patterns: list[tuple[PatternTerm, PatternTerm, PatternTerm]]
    filters: list[str]
    group_by: list[str]
    limit: int | None


def parse_query(text: str, prefixes: dict[str, str] | None = None) -> Query:
    prefixes = dict(NS if prefixes is None else prefixes)
    for match in re.finditer(r"(?:PREFIX|@prefix)\s+([^\s:]*):\s*<([^>]+)>\s*\.?", text, re.IGNORECASE):
        prefixes[match.group(1)] = match.group(2)
    cleaned = re.sub(r"^[ \t]*#.*$", "", text, flags=re.MULTILINE)
    cleaned = re.sub(r"(?:PREFIX|@prefix)\s+[^\s:]*:\s*<[^>]+>\s*\.?", " ", cleaned, flags=re.IGNORECASE)
    select_match = re.search(r"\bSELECT\b(.*?)\bWHERE\b", cleaned, re.IGNORECASE | re.DOTALL)
    if not select_match:
        raise ValueError("SELECT/WHERE introuvable")
    select_raw = select_match.group(1).strip()
    distinct = bool(re.match(r"DISTINCT\b", select_raw, re.IGNORECASE))
    select_raw = re.sub(r"^DISTINCT\s+", "", select_raw, flags=re.IGNORECASE)
    count_match = re.search(r"COUNT\s*\(\s*(?:DISTINCT\s+)?\?(\w+)\s*\)", select_raw, re.IGNORECASE)
    count_var = count_match.group(1) if count_match else None
    without_count = select_raw.replace(count_match.group(0), "") if count_match else select_raw
    without_count = re.sub(r"\bAS\s+\?\w+", "", without_count, flags=re.IGNORECASE)
    variables = re.findall(r"\?(\w+)", without_count)
    after_where = cleaned[select_match.end():]
    start = after_where.find("{")
    if start < 0:
        raise ValueError("Accolade WHERE manquante")
    depth = 0
    end = -1
    for index in range(start, len(after_where)):
        if after_where[index] == "{":
            depth += 1
        elif after_where[index] == "}":
            depth -= 1
            if depth == 0:
                end = index
                break
    if end < 0:
        raise ValueError("unclosed WHERE brace")
    body = after_where[start + 1:end]
    tail = after_where[end + 1:]
    limit_match = re.search(r"\bLIMIT\s+(\d+)", tail, re.IGNORECASE)
    limit = int(limit_match.group(1)) if limit_match else None
    group_match = re.search(r"\bGROUP\s+BY\s+([^LIMIT]+)", tail, re.IGNORECASE)
    group_by = re.findall(r"\?(\w+)", group_match.group(1)) if group_match else []

    patterns: list[tuple[PatternTerm, PatternTerm, PatternTerm]] = []
    filters: list[str] = []
    for clause in split_outside(body, "."):
        clause = clause.strip()
        if not clause:
            continue
        filter_match = re.match(r"FILTER\s*\((.*)\)", clause, re.IGNORECASE | re.DOTALL)
        if filter_match:
            filters.append(filter_match.group(1).strip())
            continue
        if re.match(r"OPTIONAL\b", clause, re.IGNORECASE):
            continue
        tokens = [token.strip() for token in re.split(r"\s+", clause) if token.strip()]
        if len(tokens) < 3:
            continue
        converted = [_query_term(token, prefixes) for token in tokens[:3]]
        if all(item is not None for item in converted):
            patterns.append((converted[0], converted[1], converted[2]))
    if not patterns:
        raise ValueError("no triple pattern found")
    return Query(variables, count_var, distinct, patterns, filters, group_by, limit)


def _query_term(token: str, prefixes: dict[str, str]) -> PatternTerm | None:
    token = token.strip()
    if token.startswith("?"):
        return Variable(token[1:])
    if token == "a":
        return URIRef(RDF + "type")
    if token.startswith("<") and token.endswith(">"):
        return URIRef(token[1:-1])
    if token.startswith('"'):
        match = re.match(r'^"((?:\\.|[^"\\])*)"(?:\^\^(\S+))?$', token)
        if match:
            datatype = _query_term(match.group(2), prefixes) if match.group(2) else None
            return Literal(match.group(1), URIRef(datatype) if datatype else None)
    if ":" in token:
        prefix, local = token.split(":", 1)
        if prefix in prefixes:
            return URIRef(prefixes[prefix] + local)
    return None


def _match(pattern: PatternTerm, value: Term, solution: dict[str, Term]) -> bool:
    if isinstance(pattern, Variable):
        previous = solution.get(pattern)
        if previous is not None:
            return previous == value
        solution[pattern] = value
        return True
    return pattern == value


def _eval_filter(expression: str, solution: dict[str, Term]) -> bool:
    expression = expression.strip()
    regex_match = re.match(r'regex\s*\(\s*\?(\w+)\s*,\s*"((?:\\.|[^"\\])*)"\s*(?:,\s*"([^"]*)")?\s*\)', expression, re.IGNORECASE)
    if regex_match:
        value = str(solution.get(Variable(regex_match.group(1)), ""))
        flags = re.IGNORECASE if "i" in (regex_match.group(3) or "") else 0
        return re.search(regex_match.group(2), value, flags) is not None
    starts_match = re.match(r'STRSTARTS\s*\(\s*\?(\w+)\s*,\s*"([^"]*)"\s*\)', expression, re.IGNORECASE)
    if starts_match:
        return str(solution.get(Variable(starts_match.group(1)), "")).startswith(starts_match.group(2))
    bound_match = re.match(r"BOUND\s*\(\s*\?(\w+)\s*\)", expression, re.IGNORECASE)
    if bound_match:
        return Variable(bound_match.group(1)) in solution
    comparison = re.match(r'\?(\w+)\s*(>=|<=|!=|=|>|<)\s*(.+)', expression)
    if comparison:
        left = solution.get(Variable(comparison.group(1)))
        if left is None:
            return False
        right_term = _query_term(comparison.group(3).strip(), NS)
        right = right_term.value if isinstance(right_term, Literal) else str(right_term or "")
        left_value = str(left)
        operator = comparison.group(2)
        if operator == "=":
            return left_value == right
        if operator == "!=":
            return left_value != right
        if operator == ">":
            return left_value > right
        if operator == "<":
            return left_value < right
        if operator == ">=":
            return left_value >= right
        return left_value <= right
    return True


def execute_query(graph: Graph, query: Query) -> list[dict[str, Term | int]]:
    solutions: list[dict[str, Term]] = [{}]
    for subject_pattern, predicate_pattern, object_pattern in query.patterns:
        next_solutions: list[dict[str, Term]] = []
        for solution in solutions:
            for subject, predicate, obj in graph.triples():
                candidate = dict(solution)
                if (_match(subject_pattern, subject, candidate)
                        and _match(predicate_pattern, predicate, candidate)
                        and _match(object_pattern, obj, candidate)):
                    next_solutions.append(candidate)
        solutions = next_solutions
    for expression in query.filters:
        solutions = [solution for solution in solutions if _eval_filter(expression, solution)]

    if query.count_var is not None:
        group_vars = query.group_by or query.variables
        groups: dict[tuple, list[dict[str, Term]]] = {}
        for solution in solutions:
            key = tuple(str(solution.get(Variable(name), "")) for name in group_vars)
            groups.setdefault(key, []).append(solution)
        rows: list[dict[str, Term | int]] = []
        for key, members in groups.items():
            row: dict[str, Term | int] = {name: value for name, value in zip(group_vars, key) if value}
            counted = [solution.get(Variable(query.count_var)) for solution in members]
            row["count"] = len({str(item) for item in counted if item is not None})
            rows.append(row)
    else:
        rows = []
        seen: set[tuple] = set()
        for solution in solutions:
            row = {name: solution[Variable(name)] for name in query.variables if Variable(name) in solution}
            if query.distinct:
                key = tuple(str(value) for value in row.values())
                if key in seen:
                    continue
                seen.add(key)
            rows.append(row)
    if query.limit is not None:
        rows = rows[:query.limit]
    return rows


def short(term: Term | int | None) -> str:
    if term is None:
        return ""
    if isinstance(term, int):
        return str(term)
    if isinstance(term, Literal):
        return term.value
    text = str(term)
    for prefix, namespace in NS.items():
        if text.startswith(namespace):
            return text[len(namespace):]
    return text
