#!/usr/bin/env python3
"""Run HermiT on the ontology and on the project inconsistency tests.

Produces screenshots/hermit_output.txt and one readable image per test.
The images are rendered from the HermiT text output, not from the Protégé GUI.

Missing Java dependencies are prepared automatically in a temporary folder:
no machine-specific absolute path is hardcoded. All you need is a JDK and the
Protege-5.6.9 folder at the project root.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont
from rdfkit import OWL, RDF, Graph, URIRef

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent.parent
SHOTS = ROOT / "screenshots"
SHOTS.mkdir(exist_ok=True)

BASE = "http://www.semanticweb.org/alaa/ontologies/2026/10/untitled-ontology-5#"
RDF_TYPE = URIRef(RDF + "type")
uri = lambda name: URIRef(BASE + name)

STUB_SOURCES = {
    "dk/brics/automaton/Automaton.java": """package dk.brics.automaton;
import java.util.Set;
/** Permissive stub: replaces the automaton library missing from Protégé. */
public class Automaton {
    public boolean run(String value) { return true; }
    public Set<String> getFiniteStrings() { return null; }
    public Set<String> getFiniteStrings(int limit) { return null; }
    public boolean isEmpty() { return false; }
    public Automaton intersection(Automaton other) { return this; }
    public Automaton concatenate(Automaton other) { return this; }
    public Automaton union(Automaton other) { return this; }
    public Automaton minus(Automaton other) { return this; }
    public Automaton repeat() { return this; }
    @Override public String toString() { return "*"; }
}
""",
    "dk/brics/automaton/BasicAutomata.java": """package dk.brics.automaton;
public final class BasicAutomata {
    public static Automaton makeAnyChar() { return new Automaton(); }
    public static Automaton makeAnyString() { return new Automaton(); }
    public static Automaton makeChar(char c) { return new Automaton(); }
    public static Automaton makeEmpty() { return new Automaton(); }
    public static Automaton makeEmptyString() { return new Automaton(); }
    public static Automaton makeString(String value) { return new Automaton(); }
}
""",
    "dk/brics/automaton/BasicOperations.java": """package dk.brics.automaton;
public final class BasicOperations {
    public static Automaton optional(Automaton automaton) { return automaton; }
    public static Automaton repeat(Automaton automaton, int min) { return automaton; }
    public static Automaton repeat(Automaton automaton, int min, int max) { return automaton; }
}
""",
    "dk/brics/automaton/Datatypes.java": """package dk.brics.automaton;
public final class Datatypes {
    public static Automaton get(String name) { return new Automaton(); }
}
""",
    "dk/brics/automaton/RegExp.java": """package dk.brics.automaton;
public class RegExp {
    private final String pattern;
    public RegExp(String pattern) { this.pattern = pattern; }
    public Automaton toAutomaton() { return new Automaton(); }
    @Override public String toString() { return pattern; }
}
""",
}


def find_tool(name: str, pattern: str) -> str:
    """Find java/javac even when the JDK is not on PATH."""
    found = shutil.which(name)
    if found:
        return found
    program_files = Path(os.environ.get("ProgramFiles", r"C:\Program Files"))
    matches = sorted(program_files.glob(pattern), reverse=True)
    if not matches:
        raise RuntimeError(f"{name} not found: install a JDK or add it to PATH")
    return str(matches[0])


def prepare_classpath(tmp: Path) -> tuple[str, str]:
    """Extract the OWLAPI jars, compile the stub and ReasonerCheck, return the classpath."""
    javac = find_tool("javac", "Java/jdk-*/bin/javac.exe")
    java = find_tool("java", "Java/jdk-*/bin/java.exe")

    protege = ROOT / "Protege-5.6.9"
    bundles = protege / "bundles"
    plugins = protege / "plugins"
    base_cp = os.pathsep.join([str(plugins / "*"), str(bundles / "*")])

    libs = tmp / "libs"
    libs.mkdir()
    with zipfile.ZipFile(bundles / "owlapi-osgidistribution.jar") as archive:
        for entry in archive.namelist():
            if entry.startswith("lib/") and entry.endswith(".jar"):
                (libs / Path(entry).name).write_bytes(archive.read(entry))

    stub_src = tmp / "stub-src"
    stub_classes = tmp / "stub-classes"
    stub_classes.mkdir()
    for relative, source in STUB_SOURCES.items():
        path = stub_src / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(source, encoding="utf-8")
    sources = [str(p) for p in stub_src.rglob("*.java")]
    subprocess.run([javac, "-d", str(stub_classes), *sources], check=True, capture_output=True)
    stub_jar = tmp / "automaton-stub.jar"
    subprocess.run(
        [find_tool("jar", "Java/jdk-*/bin/jar.exe"), "cf", str(stub_jar),
         "-C", str(stub_classes), "."],
        check=True, capture_output=True,
    )

    compile_cp = os.pathsep.join([base_cp, str(libs / "*"), str(stub_jar)])
    classes = tmp / "classes"
    classes.mkdir()
    subprocess.run(
        [javac, "-proc:none", "-d", str(classes), "-cp", compile_cp,
         str(ROOT / "reasoning" / "ReasonerCheck.java")],
        check=True, capture_output=True, cwd=ROOT,
    )
    classpath = os.pathsep.join([str(classes), base_cp, str(libs / "*"), str(stub_jar)])
    return java, classpath


def base_graph() -> Graph:
    graph = Graph()
    graph.parse(ROOT / "ontologies" / "MedicalImagingCenter.rdf")
    return graph


def make_cases() -> list[tuple[str, Graph]]:
    cases: list[tuple[str, Graph]] = [("Main ontology", base_graph())]

    dual = base_graph()
    dual.add(uri("MRI001"), RDF_TYPE, uri("CTScan"))
    cases.append(("T1 - MRI001 is also a CTScan", dual))

    functional = base_graph()
    functional.add(uri("Invoice001"), uri("generatedBy"), uri("Appointment002"))
    cases.append(("T2 - two generatedBy on Invoice001", functional))

    cardinality = base_graph()
    cardinality.add(uri("Appointment001"), uri("concernsExam"), uri("CTScan001"))
    cases.append(("T3 - two concernsExam on Appointment001", cardinality))

    no_equipment = base_graph()
    no_equipment.store.discard((uri("MRI001"), uri("usesEquipment"), uri("MRIMachine001")))
    cases.append(("T4 - MRI001 without explicit equipment", no_equipment))

    patient_doctor = base_graph()
    patient_doctor.add(uri("Patient001"), RDF_TYPE, uri("Doctor"))
    cases.append(("T5 - Patient001 is also a Doctor", patient_doctor))

    return cases


def run_case(java: str, classpath: str, graph: Graph, label: str,
             path: Path) -> list[str]:
    graph.serialize_rdfxml(path)
    result = subprocess.run(
        [java, "-Dfile.encoding=UTF-8", "-cp", classpath, "ReasonerCheck", str(path), label],
        cwd=ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=180,
    )
    raw = (result.stdout or "") + "\n" + (result.stderr or "")
    kept = []
    for line in raw.splitlines():
        stripped = line.strip()
        if (stripped.startswith("===") or stripped.startswith("coherent=")
                or stripped.startswith("inferred=") or stripped.startswith("inverse=")
                or stripped.startswith("Exception")):
            kept.append(stripped)
    return kept or [f"HermiT error (code {result.returncode})"]


def save_image(lines: list[str], path: Path) -> None:
    font = ImageFont.load_default()
    width = max(520, max(len(line) * 7 for line in lines) + 40)
    height = 30 * len(lines) + 30
    image = Image.new("RGB", (width, height), "#f7f7f4")
    draw = ImageDraw.Draw(image)
    for row, line in enumerate(lines):
        draw.text((15, 12 + row * 30), line, fill="#1d2733", font=font)
    image.save(path)


def main() -> int:
    all_lines: list[str] = []
    with tempfile.TemporaryDirectory(prefix="rcr-hermit-") as folder:
        tmp = Path(folder)
        java, classpath = prepare_classpath(tmp)
        cases = tmp / "cases"
        cases.mkdir()
        for index, (label, graph) in enumerate(make_cases(), start=1):
            lines = run_case(java, classpath, graph, label, cases / f"case{index}.rdf")
            all_lines.extend(lines)
            all_lines.append("")
            save_image(lines, SHOTS / f"hermit-{index}.png")
            print("\n".join(lines))
            print()
    output = "\n".join(all_lines) + "\n"
    (SHOTS / "hermit_output.txt").write_text(output, encoding="utf-8")
    (ROOT / "reports" / "reasoner_final.txt").write_text(output, encoding="utf-8")
    (SHOTS / "README.md").write_text(
        "# HermiT evidence\n\n"
        "These images are captures of the HermiT reasoner output produced from the "
        "command line with `python scripts/run_reasoner_tests.py` and "
        "`reasoning/ReasonerCheck.java`.\n\n"
        "Missing Java dependencies are extracted and compiled automatically into a "
        "temporary folder, so the script works on any machine with a JDK and the "
        "`Protege-5.6.9` folder at the project root.\n\n"
        "To get Protégé GUI captures: open "
        "`ontologies/MedicalImagingCenter.rdf`, start HermiT, then repeat the same "
        "tests and take screenshots.\n\n"
        "The `hermit_output.txt` file contains the filtered raw output; "
        "`reports/reasoner_final.txt` is a copy of it.\n",
        encoding="utf-8",
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
