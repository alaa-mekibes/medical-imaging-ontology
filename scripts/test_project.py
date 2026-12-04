#!/usr/bin/env python3
"""Non-regression tests added after the final project review."""

from __future__ import annotations

import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from rdfkit import Graph, OWL, RDF, RDFS, URIRef

ROOT = Path(__file__).resolve().parent.parent
NS = "http://www.semanticweb.org/alaa/ontologies/2026/10/untitled-ontology-5#"
uri = lambda name: URIRef(NS + name)


class ProjectTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.tbox = Graph()
        cls.tbox.parse(ROOT / "ontologies" / "MedicalImagingCenter.rdf")

    def test_radiologist_is_subclass_of_doctor(self) -> None:
        parents = set(self.tbox.objects(uri("Radiologist"), URIRef(RDFS + "subClassOf")))
        self.assertIn(uri("Doctor"), parents, "Radiologist must be a subclass of Doctor")
        self.assertNotIn(uri("Person"), parents, "Person is redundant on Radiologist")

    def test_mammography_machine_is_equipment(self) -> None:
        parents = set(self.tbox.objects(uri("MammographyMachine"), URIRef(RDFS + "subClassOf")))
        self.assertEqual(parents, {uri("MedicalEquipment")})
        types = set(self.tbox.objects(uri("MammographyUnit001"), URIRef(RDF + "type")))
        self.assertIn(uri("MammographyMachine"), types)

    def test_data_entry_agent_is_person_and_registers_patients(self) -> None:
        parents = set(self.tbox.objects(uri("DataEntryAgent"), URIRef(RDFS + "subClassOf")))
        self.assertEqual(parents, {uri("Person")})
        inverse = set(self.tbox.objects(uri("registers"), URIRef(OWL + "inverseOf")))
        self.assertEqual(inverse, {uri("registeredBy")})
        registered = set(self.tbox.objects(uri("DataEntryAgent001"), uri("registers")))
        self.assertEqual(registered, {uri("Patient001"), uri("Patient002")})

    def test_exam_uses_exactly_one_equipment(self) -> None:
        from rdfkit import BNode

        restrictions = [
            o for o in self.tbox.objects(uri("MedicalExam"), URIRef(RDFS + "subClassOf"))
            if isinstance(o, BNode)
        ]
        qualified = [
            r for r in restrictions
            if set(self.tbox.objects(r, URIRef(OWL + "onProperty"))) == {uri("usesEquipment")}
            and list(self.tbox.objects(r, URIRef(OWL + "qualifiedCardinality")))
        ]
        self.assertEqual(len(qualified), 1)
        self.assertEqual(
            set(self.tbox.objects(qualified[0], URIRef(OWL + "onClass"))),
            {uri("MedicalEquipment")},
        )
        cardinality = list(self.tbox.objects(qualified[0], URIRef(OWL + "qualifiedCardinality")))
        self.assertEqual(str(cardinality[0]), "1")

    def test_functional_counter_includes_inverses(self) -> None:
        from validate_tbox import functional_counts

        graph = Graph()
        graph.add(uri("Invoice001"), uri("generatedBy"), uri("Appointment001"))
        graph.add(uri("Invoice001"), uri("generatedBy"), uri("Appointment002"))
        counts = functional_counts(graph, uri("generatesInvoice"))
        self.assertEqual(counts.get(str(uri("Invoice001"))), 2)

    def test_hermit_driver_is_reproducible(self) -> None:
        source = (ROOT / "scripts" / "run_reasoner_tests.py").read_text(encoding="utf-8")
        self.assertNotIn("AppData", source, "no hardcoded temporary absolute path")
        self.assertIn("tempfile", source, "dependencies must be prepared in a temporary folder")
        self.assertIn("package dk.brics.automaton", source, "the Java stub must be embedded in the script")

    def test_llm_queries_are_portable(self) -> None:
        text = (ROOT / "reports" / "llm_results.md").read_text(encoding="utf-8")
        queries = re.findall(r"```sparql\n(.*?)\n```", text, re.DOTALL)
        self.assertEqual(len(queries), 5)
        for query in queries:
            self.assertIn("@prefix", query, "every generated query must declare its prefixes")

    def test_llm_question_flag_is_available(self) -> None:
        result = subprocess.run(
            [sys.executable, str(ROOT / "scripts" / "llm_sparql_demo.py"), "--help"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=30,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("--question", result.stdout)

    def test_llm_custom_question_writes_one_result(self) -> None:
        import llm_sparql_demo

        graph = llm_sparql_demo.load_graph()
        original = llm_sparql_demo.ask_ollama
        llm_sparql_demo.ask_ollama = lambda prompt: (
            '{"sparql": "SELECT ?lastName WHERE { ?patient a :Patient . '
            '?patient :lastName ?lastName . } LIMIT 5"}'
        )
        try:
            with tempfile.TemporaryDirectory() as folder:
                output = Path(folder) / "question.md"
                code = llm_sparql_demo.run_demo(
                    graph, False, ["Which patients have a last name?"], output
                )
                text = output.read_text(encoding="utf-8")
        finally:
            llm_sparql_demo.ask_ollama = original

        self.assertEqual(code, 0)
        self.assertIn("Which patients have a last name?", text)
        self.assertEqual(text.count("**Generated query:**"), 1)
        self.assertIn("1/1", text)

    def test_functional_data_properties(self) -> None:
        functional = {str(s) for s in self.tbox.subjects(
            URIRef(RDF + "type"), URIRef(OWL + "FunctionalProperty")
        )}
        expected = {
            "lastName", "firstName", "birthDate", "appointmentDate", "examPrice",
            "invoiceNumber", "amount", "specialty", "staffNumber",
            "issueDate", "paymentStatus", "examDuration", "equipmentModel",
        }
        self.assertTrue({NS + name for name in expected} <= functional)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    unittest.main(verbosity=2)
