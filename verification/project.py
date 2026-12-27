"""Load approved declarations and check the lightweight traceability conventions."""

import ast
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Annotated, Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, StringConstraints

IntentID = Annotated[str, StringConstraints(pattern=r"^IDD-[0-9]{3}$")]
CriterionID = Annotated[str, StringConstraints(pattern=r"^AC-[0-9]{3}$")]
InvariantID = Annotated[str, StringConstraints(pattern=r"^INV-[0-9]{3}$")]
TestID = Annotated[
    str, StringConstraints(pattern=r"^verification/test_[a-z0-9_]+\.py::test_[a-z0-9_]+$")
]
ShortText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=400)]
MEMORY_FILES = ("system.md", "behaviour.md", "invariants.md")
REGRESSION = tuple(
    f"verification/{file}.py::{test}"
    for file, test in (
        ("test_regression", "test_success_contract"),
        ("test_regression", "test_conflicting_amount"),
        ("test_regression", "test_payment_keys_are_merchant_scoped"),
        ("test_invariants", "test_concurrent_submissions"),
        ("test_invariants", "test_completed_payment_replay"),
        ("test_invariants", "test_permanent_failure_is_terminal"),
    )
)
BASELINE_CHECKS = (
    "verification/test_baseline.py::test_baseline_transient_has_no_retry",
    "verification/test_baseline.py::test_baseline_lost_response_stays_unknown",
)


class Metadata(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class Criterion(Metadata):
    id: CriterionID
    title: ShortText
    critical: bool = False
    tests: list[TestID] = Field(min_length=1, max_length=24)


class IntentMetadata(Metadata):
    id: IntentID
    title: ShortText
    approval: Literal["example", "specification-pr"]
    depends_on: list[IntentID]
    preserves: list[InvariantID]
    changes: list[ShortText] = Field(min_length=1, max_length=16)
    criteria: list[Criterion] = Field(min_length=1, max_length=30)


class Invariant(Metadata):
    id: InvariantID
    critical: bool
    tests: list[TestID] = Field(max_length=24)
    intents: list[IntentID]


class InvariantMetadata(Metadata):
    invariants: list[Invariant] = Field(min_length=1, max_length=30)


@dataclass(frozen=True)
class Intent:
    metadata: IntentMetadata
    path: str
    original: str


@dataclass(frozen=True)
class Project:
    intents: dict[str, Intent]
    invariants: dict[str, Invariant]
    implemented: frozenset[str] = frozenset()

    def predecessors(self, intent_id: str) -> list[Intent]:
        ordered: dict[str, Intent] = {}

        def visit(current: str, ancestors: frozenset[str]) -> None:
            if current in ancestors:
                raise ValueError(f"cyclic intent dependencies at {current}")
            if current in ordered:
                return
            if current not in self.intents:
                raise ValueError(f"unknown intent {current}")
            intent = self.intents[current]
            for dependency in intent.metadata.depends_on:
                visit(dependency, ancestors | {current})
            ordered[current] = intent

        visit(intent_id, frozenset())
        del ordered[intent_id]
        return list(ordered.values())


class UniqueKeyLoader(yaml.SafeLoader):
    def construct_mapping(self, node, deep=False):
        mapping = super().construct_mapping(node, deep=deep)
        if len(mapping) != len(node.value):
            raise ValueError("duplicate YAML mapping key")
        return mapping


def front_matter(text: str) -> tuple[object, str]:
    match = re.fullmatch(r"---\n(.*?)\n---\n(.*)", text, re.DOTALL)
    if not match:
        raise ValueError("expected YAML front matter")
    return yaml.load(match[1], Loader=UniqueKeyLoader), match[2]


def unique(values, label: str) -> None:
    values = list(values)
    if len(set(values)) != len(values):
        raise ValueError(f"duplicate {label}")


def checked_intents(files: dict[str, str]) -> dict[str, Intent]:
    intents = {}
    for path, text in sorted(files.items()):
        metadata, body = front_matter(text)
        spec = IntentMetadata.model_validate(metadata)
        if not re.fullmatch(rf"intents/{spec.id[-3:]}-[a-z0-9-]+\.md", path):
            raise ValueError(f"intent filename does not match {spec.id}")
        if spec.id in intents:
            raise ValueError(f"duplicate intent {spec.id}")
        original = re.search(r"(?m)^## Original human intent\n\n> (\S[^\n]*)$", body)
        if not original:
            raise ValueError(f"{spec.id} needs the original human intent in a one-line quote")
        unique(spec.depends_on, f"dependencies in {spec.id}")
        unique(spec.preserves, f"invariant references in {spec.id}")
        for criterion in spec.criteria:
            unique(criterion.tests, f"test mappings for {criterion.id}")
        intents[spec.id] = Intent(spec, path, original[1])
    unique(
        (criterion.id for item in intents.values() for criterion in item.metadata.criteria),
        "acceptance criterion IDs",
    )
    return intents


def checked_memory(memory: dict[str, str], intents: dict[str, Intent]) -> dict[str, Invariant]:
    for name in MEMORY_FILES:
        if not memory.get(name, "").strip():
            raise ValueError(f"missing memory/{name}")
    metadata, body = front_matter(memory["invariants.md"])
    guarantees = InvariantMetadata.model_validate(metadata).invariants
    invariants = {item.id: item for item in guarantees}
    unique((item.id for item in guarantees), "invariant IDs")
    unique(re.findall(r"(?m)^\| (BEH-\d{3}) \|", memory["behaviour.md"]), "behaviour IDs")
    documented = re.findall(r"(?m)^\| (INV-\d{3}) \|", body)
    unique(documented, "documented invariant IDs")
    if set(documented) != set(invariants):
        raise ValueError("invariant table and metadata disagree")
    for invariant in guarantees:
        if invariant.critical and not invariant.tests:
            raise ValueError(f"{invariant.id} has no critical invariant checks")
        unique(invariant.tests, f"test mappings for {invariant.id}")
        unique(invariant.intents, f"intent references for {invariant.id}")
    refs = set(re.findall(r"\bIDD-\d{3}\b", "\n".join(memory.values())))
    for invariant in guarantees:
        refs.update(invariant.intents)
    if unknown := refs - intents.keys():
        raise ValueError(f"unknown memory intent references {sorted(unknown)}")
    for match in re.finditer(
        r"\[(IDD-\d{3})\]\(\.\./(intents/[^)]+)\)", "\n".join(memory.values())
    ):
        if intents[match[1]].path != match[2]:
            raise ValueError(f"broken link for {match[1]} in project memory")
    return invariants


def parse_project(files: dict[str, str], memory: dict[str, str]) -> Project:
    intents = checked_intents(files)
    invariants = checked_memory(memory, intents)
    behaviour_rows = re.findall(r"(?m)^\| BEH-\d{3} \|.*$", memory["behaviour.md"])
    implemented = frozenset(
        intent_id
        for row in behaviour_rows
        for intent_id in re.findall(r"\bIDD-\d{3}\b", row.rsplit("|", 2)[-2])
    )
    project = Project(intents, invariants, implemented)
    for intent_id, intent in intents.items():
        project.predecessors(intent_id)
        if unknown := set(intent.metadata.preserves) - invariants.keys():
            raise ValueError(f"{intent_id} references missing invariants {sorted(unknown)}")
    return project


def load_project(root: Path = Path(".")) -> Project:
    return parse_project(
        {
            file.relative_to(root).as_posix(): file.read_text()
            for file in (root / "intents").glob("*.md")
        },
        {
            name: (root / "memory" / name).read_text()
            for name in MEMORY_FILES
            if (root / "memory" / name).is_file()
        },
    )


def test_inventory(root: Path = Path(".")) -> set[str]:
    nodes = set()
    for file in (root / "verification").glob("test_*.py"):
        for definition in ast.parse(file.read_text(), filename=str(file)).body:
            if isinstance(definition, ast.FunctionDef) and definition.name.startswith("test_"):
                nodes.add(f"verification/{file.name}::{definition.name}")
    return nodes


def missing_mappings(project: Project, inventory: set[str]) -> set[str]:
    mappings = {node for item in project.invariants.values() for node in item.tests}
    mappings.update(
        node
        for item in project.intents.values()
        for c in item.metadata.criteria
        for node in c.tests
    )
    return (mappings | set(REGRESSION)) - inventory


def preserve_invariants(approved: Project, proposed: Project) -> None:
    for invariant in approved.invariants.values():
        if not invariant.critical:
            continue
        current = proposed.invariants.get(invariant.id)
        if not current or not current.critical or not set(invariant.tests) <= set(current.tests):
            raise ValueError(f"proposed memory weakens the verification mapping for {invariant.id}")
