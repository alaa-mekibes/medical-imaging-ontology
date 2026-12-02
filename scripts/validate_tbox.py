#!/usr/bin/env python3
"""Check the ontology structure and the consistency of the 60 individuals."""

from __future__ import annotations

from pathlib import Path
import sys

from rdfkit import BASE_HASH, OWL, RDF, Graph, BNode, URIRef

RDF_TYPE = URIRef(RDF + "type")
NS_PREFIX = BASE_HASH
ROOT = Path(__file__).resolve().parent.parent
RDF_FILE = ROOT / "ontologies" / "MedicalImagingCenter.rdf"
TTL_FILE = ROOT / "ontologies" / "abox.ttl"

EXPECTED_CLASSES = {
    "MedicalImagingCenter", "Person", "Patient", "Doctor", "Radiologist",
    "RadiologyTechnician", "Secretary", "MedicalExam", "MRI", "CTScan",
    "XRay", "Ultrasound", "Mammography", "Appointment",
    "ConfirmedAppointment", "CancelledAppointment", "PendingAppointment",
    "MedicalEquipment", "MRIMachine", "CTScanner",
    "XRayMachine", "UltrasoundMachine", "MedicalDocument",
    "MedicalReport", "Prescription", "ExamResult", "Transaction", "Invoice",
    "Payment", "MRIExam",
}

EXPECTED_OBJECT_PROPERTIES = {
    "booksAppointment", "bookedBy", "concernsExam", "concernedBy",
    "performsExam", "performedBy", "usesEquipment", "usedBy",
    "interpretsExam", "interpretedBy", "producesReport",
    "producedBy", "hasReport", "belongsTo", "generatesInvoice",
    "generatedBy", "makesPayment", "madeBy", "worksIn",
    "employs", "prescribes", "prescribedBy", "correspondsTo",
    "hasResult", "paysInvoice", "paidBy",
}

EXPECTED_DATA_PROPERTIES = {
    "lastName", "firstName", "birthDate", "phone", "address",
    "appointmentDate", "examPrice", "invoiceNumber", "amount",
    "specialty", "staffNumber", "issueDate", "paymentStatus",
    "examDuration", "equipmentModel", "maintenanceDate",
}

INVERSE_PAIRS = {
    frozenset({NS_PREFIX + n for n in pair})
    for pair in (
        ("booksAppointment", "bookedBy"),
        ("concernsExam", "concernedBy"),
        ("performsExam", "performedBy"),
        ("usesEquipment", "usedBy"),
        ("interpretsExam", "interpretedBy"),
        ("producesReport", "producedBy"),
        ("hasReport", "belongsTo"),
        ("generatesInvoice", "generatedBy"),
        ("makesPayment", "madeBy"),
        ("worksIn", "employs"),
        ("prescribes", "prescribedBy"),
        ("correspondsTo", "hasResult"),
        ("paysInvoice", "paidBy"),
    )
}

INVERSE_OF = {
    uri: counterpart
    for pair in INVERSE_PAIRS
    for uri, counterpart in (tuple(pair), tuple(reversed(tuple(pair))))
}

EXPECTED_FUNCTIONAL = {NS_PREFIX + name for name in (
    "booksAppointment", "concernsExam", "producesReport",
    "generatesInvoice", "correspondsTo", "paysInvoice",
)}

DISJOINT_GROUPS = [
    {"MRI", "CTScan", "XRay", "Ultrasound", "Mammography"},
    {"ConfirmedAppointment", "CancelledAppointment", "PendingAppointment"},
    {"MRIMachine", "CTScanner", "XRayMachine", "UltrasoundMachine"},
    {"MedicalReport", "Prescription", "ExamResult"},
    {"Invoice", "Payment"},
    {"Patient", "Doctor", "RadiologyTechnician", "Secretary"},
    {"Person", "MedicalExam", "Appointment", "MedicalEquipment", "MedicalDocument", "Transaction"},
]


def load_graph(path: Path, fmt: str | None = None) -> Graph:
    graph = Graph()
    graph.parse(path, fmt)
    return graph


def names(nodes: set[URIRef]) -> set[str]:
    return {str(node).removeprefix(NS_PREFIX) for node in nodes if str(node).startswith(NS_PREFIX)}


def individuals_of(graph: Graph) -> set[URIRef]:
    return {s for s in graph.subjects(RDF_TYPE, URIRef(OWL + "NamedIndividual")) if isinstance(s, URIRef)}


def uri(name: str) -> URIRef:
    return URIRef(NS_PREFIX + name)


def related(graph: Graph, subject: URIRef, prop: URIRef) -> set[URIRef]:
    """Direct values or values of the equivalent inverse property."""
    values = {o for o in graph.objects(subject, prop) if isinstance(o, URIRef)}
    inverse = INVERSE_OF.get(prop)
    if inverse is not None:
        values |= {s for s in graph.subjects(inverse, subject) if isinstance(s, URIRef)}
    return values


def local_types(graph: Graph, individual: URIRef) -> set[str]:
    return names({t for t in graph.objects(individual, RDF_TYPE) if isinstance(t, URIRef)})


def functional_counts(graph: Graph, predicate: URIRef) -> dict[str, int]:
    """Count distinct values in both directions of a functional property.

    The inverse of a functional property is also functional in OWL. We check
    both `s p o` (values for s) and `o inverse s` (values for o). A direct
    assertion and its inverse describe the same fact, so the value sets
    deduplicate that case naturally.
    """
    forward: dict[str, set[str]] = {}
    backward: dict[str, set[str]] = {}
    inverse = INVERSE_OF.get(predicate)
    has_inverse = inverse is not None

    def record(subject: str, obj: str) -> None:
        forward.setdefault(subject, set()).add(obj)
        if has_inverse:
            backward.setdefault(obj, set()).add(subject)

    for subject, obj in graph.subject_objects(predicate):
        if isinstance(subject, URIRef) and not isinstance(obj, BNode):
            record(str(subject), str(obj))
    if inverse is not None:
        for subject, obj in graph.subject_objects(inverse):
            if isinstance(subject, URIRef) and isinstance(obj, URIRef):
                record(str(obj), str(subject))

    counts = {key: len(values) for key, values in forward.items()}
    if has_inverse:
        counts.update({key: len(values) for key, values in backward.items()})
    return counts


def check(condition: bool, label: str, errors: list[str], detail: str = "") -> None:
    if condition:
        print(f"[OK]   {label}")
    else:
        message = f"[FAIL] {label}" + (f": {detail}" if detail else "")
        print(message)
        errors.append(message)


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    errors: list[str] = []
    tbox = load_graph(RDF_FILE)
    abox = load_graph(TTL_FILE, "turtle")

    classes = {s for s in tbox.subjects(RDF_TYPE, URIRef(OWL + "Class")) if isinstance(s, URIRef)}
    object_properties = {s for s in tbox.subjects(RDF_TYPE, URIRef(OWL + "ObjectProperty")) if isinstance(s, URIRef)}
    data_properties = {s for s in tbox.subjects(RDF_TYPE, URIRef(OWL + "DatatypeProperty")) if isinstance(s, URIRef)}

    check(names(classes) == EXPECTED_CLASSES, "30 OWL classes", errors,
          f"expected {len(EXPECTED_CLASSES)}, found {len(classes)}")
    check(names(object_properties) == EXPECTED_OBJECT_PROPERTIES, "26 object properties", errors,
          f"expected {len(EXPECTED_OBJECT_PROPERTIES)}, found {len(object_properties)}")
    check(names(data_properties) == EXPECTED_DATA_PROPERTIES, "16 data properties", errors,
          f"expected {len(EXPECTED_DATA_PROPERTIES)}, found {len(data_properties)}")

    inverse_pairs = {frozenset({s, o}) for s, o in tbox.subject_objects(URIRef(OWL + "inverseOf"))}
    check(inverse_pairs == INVERSE_PAIRS, "13 owl:inverseOf declarations", errors,
          f"expected {len(INVERSE_PAIRS)}, found {len(inverse_pairs)}")

    functional = {s for s in tbox.subjects(RDF_TYPE, URIRef(OWL + "FunctionalProperty")) if isinstance(s, URIRef)}
    check(EXPECTED_FUNCTIONAL <= functional, "6 functional object properties", errors,
          f"missing {sorted(names(EXPECTED_FUNCTIONAL - functional))}")

    restrictions = set(tbox.subjects(RDF_TYPE, URIRef(OWL + "Restriction")))
    check(len(restrictions) == 15, "15 OWL restrictions", errors, f"found {len(restrictions)}")

    equivalent = set(tbox.subject_objects(URIRef(OWL + "equivalentClass")))
    check(len(equivalent) == 1 and uri("MRIExam") in {s for s, _ in equivalent},
          "MRIExam is a defined class", errors, f"found {len(equivalent)} equivalence(s)")

    disjoint_nodes = set(tbox.subjects(RDF_TYPE, URIRef(OWL + "AllDisjointClasses")))
    check(len(disjoint_nodes) == 7, "7 AllDisjointClasses groups", errors,
          f"found {len(disjoint_nodes)}")

    rdf_individuals = individuals_of(tbox)
    ttl_individuals = individuals_of(abox)
    check(len(rdf_individuals) == 60, "60 individuals in RDF/XML", errors,
          f"found {len(rdf_individuals)}")
    check(len(ttl_individuals) == 60, "60 individuals in Turtle", errors,
          f"found {len(ttl_individuals)}")
    check(rdf_individuals == ttl_individuals, "same individual names in both files", errors,
          f"difference {sorted(names(rdf_individuals ^ ttl_individuals))}")

    for graph, label in ((tbox, "RDF/XML"), (abox, "Turtle")):
        for group in DISJOINT_GROUPS:
            for individual in individuals_of(graph):
                overlap = local_types(graph, individual) & group
                if len(overlap) > 1:
                    check(False, f"{label}: {individual} respects disjointness", errors,
                          f"{individual} is {sorted(overlap)}")
        for individual in sorted(individuals_of(graph), key=str):
            types = local_types(graph, individual)
            if "MedicalReport" in types:
                check(len(related(graph, individual, uri("producedBy"))) == 1,
                      f"{label}: {str(individual).rsplit('#', 1)[-1]} has a producedBy", errors)
            if "Payment" in types:
                check(len(related(graph, individual, uri("paysInvoice"))) == 1,
                      f"{label}: {str(individual).rsplit('#', 1)[-1]} has a paysInvoice", errors)
            if types & {"Appointment", "ConfirmedAppointment", "CancelledAppointment", "PendingAppointment"}:
                check(len(related(graph, individual, uri("concernsExam"))) == 1,
                      f"{label}: {str(individual).rsplit('#', 1)[-1]} has a concernsExam", errors)

        exams = {i for i in individuals_of(graph)
                 if local_types(graph, i) & {"MRI", "CTScan", "XRay", "Ultrasound", "Mammography"}}
        check(all(related(graph, e, uri("performedBy")) for e in exams),
              f"{label}: all exams have a technician", errors, f"{len(exams)} exams")
        check(all(related(graph, e, uri("interpretedBy")) for e in exams),
              f"{label}: all exams have a radiologist", errors, f"{len(exams)} exams")
        patients = {i for i in individuals_of(graph) if "Patient" in local_types(graph, i)}
        check(all(related(graph, p, uri("hasReport")) for p in patients),
              f"{label}: all patients have a report", errors, f"{len(patients)} patients")

        declared_functional = {s for s in tbox.subjects(RDF_TYPE, URIRef(OWL + "FunctionalProperty"))
                               if isinstance(s, URIRef)}
        for predicate in sorted(declared_functional, key=str):
            counts = functional_counts(graph, predicate)
            offenders = {s for s, n in counts.items() if n > 1}
            check(not offenders,
                  f"{label}: {str(predicate).rsplit('#', 1)[-1]} stays functional", errors,
                  f"{len(offenders)} subject(s) with multiple values")

    print()
    if errors:
        print(f"{len(errors)} check(s) failed.")
        return 1
    print("All checks pass.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
