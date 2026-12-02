#!/usr/bin/env python3
"""Layout tests for the folder reorganization: red -> green."""

from __future__ import annotations

import subprocess
import sys
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

HERE = Path(__file__).resolve().parent
PROJECT = next(p for p in (HERE, *HERE.parents) if (p / "projectinfo.md").exists())

EXPECTED_DIRS = {
    "ontologies", "scripts", "reasoning", "sparql", "reports", "screenshots", "assets",
}
EXPECTED_FILES = {
    "ontologies/MedicalImagingCenter.rdf",
    "ontologies/abox.ttl",
    "ontologies/alignments.ttl",
    "scripts/rdfkit.py",
    "scripts/validate_tbox.py",
    "scripts/test_project.py",
    "scripts/run_reasoner_tests.py",
    "scripts/run_sparql.py",
    "scripts/llm_sparql_demo.py",
    "reasoning/ReasonerCheck.java",
    "reasoning/ReasonerCheck.class",
    "sparql/queries.sparql",
    "reports/report.md",
    "reports/reasoner_report.md",
    "reports/sparql_results.md",
    "reports/llm_results.md",
    "reports/validation_final.txt",
    "reports/reasoner_final.txt",
    "reports/sparql_final.txt",
    "reports/selftest_final.txt",
    "reports/tests_final.txt",
    "screenshots/README.md",
    "screenshots/hermit_output.txt",
    "assets/medical_imaging_center_ontology.png",
}
ALLOWED_ROOT = {
    "projectinfo.md", "catalog-v001.xml", "README.md", "AGENTS.md", "LICENSE",
    ".gitignore", ".git", "Protege-5.6.9", "__pycache__", *EXPECTED_DIRS,
}


class LayoutTests(unittest.TestCase):
    def test_topic_folders_contain_deliverables(self) -> None:
        """A clean root without scattered deliverables."""
        missing_dirs = sorted(name for name in EXPECTED_DIRS if not (PROJECT / name).is_dir())
        self.assertEqual(missing_dirs, [], f"missing folders: {missing_dirs}")
        missing_files = sorted(name for name in EXPECTED_FILES if not (PROJECT / name).is_file())
        self.assertEqual(missing_files, [], f"missing files: {missing_files}")
        extra = sorted(p.name for p in PROJECT.iterdir() if p.name not in ALLOWED_ROOT)
        self.assertEqual(extra, [], f"files still at the root: {extra}")

    def test_catalog_points_to_moved_ontology(self) -> None:
        """Protégé must find the ontology from the project root."""
        root = ET.parse(PROJECT / "catalog-v001.xml").getroot()
        uri = next(e.attrib["uri"] for e in root.iter() if "uri" in e.attrib)
        self.assertTrue((PROJECT / uri).is_file(), f"catalog target not found: {uri}")

    def test_markdown_links_resolve(self) -> None:
        """No report link may point to a moved file."""
        broken = []
        for md in PROJECT.rglob("*.md"):
            if "Protege-5.6.9" in md.parts or "__pycache__" in md.parts:
                continue
            import re
            for target in re.findall(r"\]\(([^)#]+)\)", md.read_text(encoding="utf-8")):
                if "://" not in target and not (md.parent / target).exists():
                    broken.append(f"{md.relative_to(PROJECT)} -> {target}")
        self.assertEqual(broken, [], f"broken links: {broken}")

    def test_scripts_run_from_project_root(self) -> None:
        """The documented commands must work from the root."""
        commands = [
            ["validate_tbox.py"],
            ["run_sparql.py"],
            ["llm_sparql_demo.py", "--selftest"],
            ["test_project.py"],
        ]
        for command in commands:
            with self.subTest(command=command):
                result = subprocess.run(
                    [sys.executable, "scripts/" + command[0], *command[1:]],
                    cwd=PROJECT, capture_output=True, text=True, encoding="utf-8",
                    errors="replace", timeout=300,
                )
                self.assertEqual(
                    result.returncode, 0,
                    f"{command} failed: {(result.stdout + result.stderr)[-800:]}",
                )

    def test_generated_results_are_in_reports(self) -> None:
        """Scripts write their outputs into the right folder."""
        for name in ("sparql_results.md", "llm_results.md", "validation_final.txt"):
            path = PROJECT / "reports" / name
            self.assertTrue(path.is_file() and path.stat().st_size > 0, f"empty output: {name}")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    unittest.main(verbosity=2)
