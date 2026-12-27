"""Execute independent checks and derive deterministic evidence from pytest JUnit XML."""

import argparse
import hashlib
import json
import re
import subprocess
import sys
import time
from collections import Counter
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Annotated, Literal
from xml.etree import ElementTree

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from verification.project import (
    BASELINE_CHECKS,
    MEMORY_FILES,
    REGRESSION,
    Criterion,
    Intent,
    Invariant,
    Project,
    load_project,
    missing_mappings,
    preserve_invariants,
    test_inventory,
)

CaseState = Literal["PASSED", "FAILED", "NOT_VERIFIED", "INCONCLUSIVE"]
Digest = Annotated[str, StringConstraints(pattern=r"^[a-f0-9]{64}$")]
SHA = Annotated[str, StringConstraints(pattern=r"^[a-f0-9]{40}$")]
SubjectID = Annotated[str, StringConstraints(pattern=r"^(BASELINE|IDD-[0-9]{3})$")]
SafeCount = Annotated[int, Field(ge=0, le=1_000_000_000_000)]
CaseID = Annotated[str, StringConstraints(min_length=1, max_length=300)]
OBSERVATION_FIELDS = (
    "expected_charges",
    "observed_charges",
    "expected_total_minor",
    "observed_total_minor",
)
BLOCKED = "BLOCKED"
ELIGIBLE = "ELIGIBLE FOR HUMAN REVIEW"
ADVISORY = "ELIGIBLE FOR HUMAN REVIEW WITH ADVISORIES"


class EvidenceModel(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, allow_inf_nan=False)


class ChargeObservation(EvidenceModel):
    expected_charges: SafeCount
    observed_charges: SafeCount
    expected_total_minor: SafeCount
    observed_total_minor: SafeCount


class Case(EvidenceModel):
    id: CaseID
    state: CaseState
    charges: ChargeObservation | None = None


class Run(EvidenceModel):
    exit_code: int = Field(ge=0, le=255)
    duration_seconds: float = Field(ge=0, le=3600)
    complete: bool
    cases: list[Case] = Field(max_length=300)


class Execution(EvidenceModel):
    format_version: Literal[1]
    intent_id: SubjectID
    revision: SHA | None
    base_revision: SHA | None = None
    working_tree: bool
    fingerprint: Digest
    generated_at: datetime
    elapsed_seconds: float = Field(ge=0, le=3600)
    metadata_valid: bool
    prechecks_passed: bool
    units: Run
    regression: Run
    independent: Run


@dataclass(frozen=True)
class Plan:
    intent: Intent | None
    criteria: list[Criterion]
    invariants: dict[str, Invariant]
    regression: set[str]
    independent: set[str]


def make_plan(intent_id: str, approved: Project, proposed: Project | None = None) -> Plan:
    intent = approved.intents[intent_id] if intent_id != "BASELINE" else None
    criteria = intent.metadata.criteria if intent else []
    predecessors = approved.predecessors(intent_id) if intent else []
    regression = set(REGRESSION)
    regression.update(
        node for prev in predecessors for c in prev.metadata.criteria for node in c.tests
    )

    # A proposed memory edit cannot remove an approved invariant or its test mappings.
    invariants = dict(approved.invariants)
    if proposed is not None:
        preserve_invariants(approved, proposed)
        invariants.update(proposed.invariants)
    required = {node for criterion in criteria for node in criterion.tests}
    required.update(node for invariant in invariants.values() for node in invariant.tests)
    if intent is None:
        required.update(BASELINE_CHECKS)
    return Plan(intent, criteria, invariants, regression, required - regression)


def parse_junit(path: Path, exit_code: int, duration: float) -> Run:
    incomplete = Run(exit_code=exit_code, duration_seconds=duration, complete=False, cases=[])
    try:
        root = ElementTree.parse(path).getroot()
        suites = list(root) if root.tag == "testsuites" else [root]
        if not suites or any(suite.tag != "testsuite" for suite in suites):
            return incomplete
        cases = {}
        for suite in suites:
            rows = list(suite.findall("testcase"))
            counts = {
                tag: sum(row.find(tag) is not None for row in rows)
                for tag in ("failure", "error", "skipped")
            }
            if int(suite.attrib["tests"]) != len(rows) or any(
                int(suite.attrib[key]) != counts[tag]
                for key, tag in (
                    ("failures", "failure"),
                    ("errors", "error"),
                    ("skipped", "skipped"),
                )
            ):
                return incomplete
            for row in rows:
                file = row.get("file") or row.attrib["classname"].replace(".", "/") + ".py"
                node = f"{file}::{row.attrib['name']}"
                # pytest may emit a second row for a teardown error.
                if node in cases:
                    return incomplete
                state = "PASSED"
                if row.find("failure") is not None:
                    state = "FAILED"
                if row.find("skipped") is not None or row.find("error") is not None:
                    state = "INCONCLUSIVE"
                values = {
                    prop.attrib["name"]: int(prop.attrib["value"])
                    for prop in row.findall("properties/property")
                    if prop.attrib["name"] in OBSERVATION_FIELDS
                }
                observation = ChargeObservation.model_validate(values) if values else None
                cases[node] = Case(id=node, state=state, charges=observation)
        has_failure = any(case.state == "FAILED" for case in cases.values())
        complete = bool(cases) and (
            (exit_code == 0 and not has_failure)
            or (exit_code == 1 and any(case.state != "PASSED" for case in cases.values()))
        )
        return Run(
            exit_code=exit_code,
            duration_seconds=duration,
            complete=complete,
            cases=list(cases.values()),
        )
    except (OSError, ElementTree.ParseError, KeyError, ValueError):
        return incomplete


def run_pytest(output: Path, name: str, nodes: list[str], baseline: bool = False) -> Run:
    path = output / f"{name}.xml"
    path.unlink(missing_ok=True)
    start = time.monotonic()
    if not nodes:
        return Run(exit_code=5, duration_seconds=0.0, complete=False, cases=[])
    command = [sys.executable, "-m", "pytest", "-q", f"--junitxml={path}", *nodes]
    if baseline:
        command.extend(["-m", ""])
    result = subprocess.run(command, check=False)
    return parse_junit(path, result.returncode % 256, round(time.monotonic() - start, 3))


def git(*args: str, root: Path = Path(".")) -> str:
    return subprocess.check_output(
        ["git", *args], cwd=root, text=True, stderr=subprocess.DEVNULL
    ).strip()


def fingerprint(root: Path = Path(".")) -> str:
    digest = hashlib.sha256()
    paths = [root / "pyproject.toml", root / "uv.lock"]
    for directory, suffix in (
        ("app", "*.py"),
        ("tests", "*.py"),
        ("verification", "*.py"),
        ("memory", "*.md"),
        ("intents", "*.md"),
    ):
        paths.extend((root / directory).rglob(suffix))
    for path in sorted(paths):
        digest.update(path.relative_to(root).as_posix().encode() + b"\0")
        digest.update(hashlib.sha256(path.read_bytes()).digest())
    return digest.hexdigest()


def evidence_identity() -> tuple[str | None, bool]:
    try:
        return git("rev-parse", "HEAD"), bool(git("status", "--porcelain"))
    except subprocess.CalledProcessError:
        return None, True


def state_for(nodes: list[str], cases: dict[str, Case]) -> CaseState:
    states = [cases[node].state if node in cases else "NOT_VERIFIED" for node in nodes]
    if not states or "NOT_VERIFIED" in states:
        return "NOT_VERIFIED"
    if "INCONCLUSIVE" in states:
        return "INCONCLUSIVE"
    return "FAILED" if "FAILED" in states else "PASSED"


def suite_state(run: Run, required: set[str] | None = None) -> CaseState:
    cases = {case.id: case for case in run.cases}
    if not run.complete or len(cases) != len(run.cases):
        return "INCONCLUSIVE"
    if required is not None and not required <= cases.keys():
        return "NOT_VERIFIED"
    return state_for(list(cases), cases)


def evaluate(
    execution: Execution,
    plan: Plan,
    ai: dict | None = None,
    memory_changes: list[str] | None = None,
    upstream_passed: bool = True,
) -> dict:
    cases = {}
    for run in (execution.regression, execution.independent):
        for case in run.cases:
            if case.id in cases or (not run.complete and case.state == "PASSED"):
                cases[case.id] = Case(id=case.id, state="INCONCLUSIVE")
            else:
                cases[case.id] = case
    criteria = [{**c.model_dump(), "state": state_for(c.tests, cases)} for c in plan.criteria]
    baseline = execution.intent_id == "BASELINE" and plan.intent is None
    total = len(criteria)
    evaluated = sum(c["state"] in ("PASSED", "FAILED") for c in criteria)
    passed = sum(c["state"] == "PASSED" for c in criteria)
    violations = [
        inv.id
        for inv in plan.invariants.values()
        if inv.critical
        and any(node in cases and cases[node].state == "FAILED" for node in inv.tests)
    ]
    units = suite_state(execution.units)
    regression = suite_state(execution.regression, plan.regression)
    independent = suite_state(execution.independent, plan.independent)
    deterministic_pass = (
        execution.metadata_valid
        and execution.prechecks_passed
        and upstream_passed
        and units == regression == independent == "PASSED"
        and (baseline or (total > 0 and passed == total and plan.intent is not None))
        and not violations
        and all(
            state_for(inv.tests, cases) == "PASSED"
            for inv in plan.invariants.values()
            if inv.critical
        )
    )
    ai = ai or {"status": "NOT CONFIGURED"}
    findings = ai.get("findings", [])
    recommendation = BLOCKED
    if deterministic_pass:
        recommendation = (
            ADVISORY if any(f["assessment"] != "ALIGNED" for f in findings) else ELIGIBLE
        )
    observations = [
        {"test": case.id, **case.charges.model_dump()}
        for case in cases.values()
        if case.charges is not None
    ]
    return {
        "execution": execution.model_dump(mode="json"),
        "specification": plan.intent.path if plan.intent else None,
        "approval_reference": plan.intent.metadata.approval if plan.intent else None,
        "title": plan.intent.metadata.title if plan.intent else "Original payment behaviour",
        "original_intent": plan.intent.original if plan.intent else None,
        "behavioural_changes": plan.intent.metadata.changes if plan.intent else [],
        "criteria": criteria,
        "coverage": {"numerator": evaluated, "denominator": total},
        "alignment": {"numerator": passed, "denominator": total},
        "conventional": units,
        "regression": regression,
        "independent": independent,
        "critical_invariant_violations": violations,
        "observations": observations,
        "qualitative": ai,
        "memory_changes": memory_changes or [],
        "upstream_passed": upstream_passed,
        "recommendation": recommendation,
    }


def metric(value: dict) -> str:
    top, bottom = value["numerator"], value["denominator"]
    return f"{top}/{bottom} ({top / bottom:.0%})" if bottom else "N/A (0/0)"


def text(value: str) -> str:
    """Render submitted data as text, including mentions and markup."""
    value = " ".join(value.split())
    return re.sub(
        r"[\x00-\x1f\x7f%@\\`*_{}\[\]()<>&|!#~:]", lambda match: f"&#{ord(match[0])};", value
    )


def code_span(value: str) -> str:
    value = " ".join(value.split()).replace("|", r"\|")
    fence = "`" * (max(map(len, re.findall(r"`+", value)), default=0) + 1)
    return f"{fence}{value}{fence}" if fence == "`" else f"{fence} {value} {fence}"


def render(report: dict, *, compact: bool = False) -> str:
    execution = report["execution"]
    revision = execution["revision"] or "uncommitted snapshot"
    if execution["working_tree"] and execution["revision"]:
        revision += " plus working-tree changes"
    lines = [
        f"## {execution['intent_id']} — {text(report['title'])}",
        "",
        f"**{report['recommendation']}**",
        "",
        f"Evaluated revision `{revision}` · {execution['generated_at']} · {execution['elapsed_seconds']}s",
        f"Snapshot `{execution['fingerprint']}`.",
        "",
    ]
    if execution["base_revision"]:
        lines += [f"Approved base `{execution['base_revision']}`.", ""]
    if report["specification"]:
        label = (
            "pre-approved local example"
            if report["approval_reference"] == "example"
            else "specification PR"
        )
        lines += [
            f"Approved specification {code_span(report['specification'])} ({label}).",
            "",
            "### Original intent",
            "",
            f"> {text(report['original_intent'])}",
            "",
            "### Expected behavioural changes",
            "",
            *(f"- {text(change)}" for change in report["behavioural_changes"]),
            "",
        ]
    lines += [
        "### Quantitative verification",
        "",
        "| Metric | Result |",
        "| --- | --- |",
        f"| Conventional tests | {report['conventional']} |",
        f"| Regression tests | {report['regression']} |",
        f"| Independent suite | {report['independent']} |",
        f"| Verification coverage | {metric(report['coverage'])} |",
        f"| Intent alignment | {metric(report['alignment'])} |",
        f"| Critical invariant violations | {len(report['critical_invariant_violations'])} |",
        f"| Metadata validation | {'PASSED' if execution['metadata_valid'] else 'FAILED'} |",
    ]
    if not execution["prechecks_passed"] or not report["upstream_passed"]:
        lines += ["| Required workflow checks | FAILED |"]
    if report["criteria"]:
        lines += [
            "",
            "| Criterion | State |",
            "| --- | --- |",
            *(f"| {c['id']} · {text(c['title'])} | {c['state']} |" for c in report["criteria"]),
        ]
    if report["critical_invariant_violations"]:
        lines += [
            "",
            "**Violated guarantees** " + ", ".join(report["critical_invariant_violations"]),
        ]
    lines += ["", "### Evidence", ""]
    for run_name in ("units", "regression", "independent"):
        run = execution[run_name]
        counts = Counter(case["state"] for case in run["cases"])
        outcomes = ", ".join(f"{count} {state.lower()}" for state, count in sorted(counts.items()))
        lines.append(
            f"- {run_name.title()} · {outcomes or 'no results'} · pytest exit {run['exit_code']} · {run['duration_seconds']}s"
        )
    for item in report["observations"]:
        if (
            compact
            and item["expected_charges"] == item["observed_charges"]
            and item["expected_total_minor"] == item["observed_total_minor"]
        ):
            continue
        lines += [
            f"- {code_span(item['test'])} · Expected {item['expected_charges']} charge(s) totaling "
            f"{item['expected_total_minor']:,} paise. Observed {item['observed_charges']} "
            f"charge(s) totaling {item['observed_total_minor']:,} paise.",
        ]
    if not compact:
        lines += [
            "",
            "| Mapped scenario | State |",
            "| --- | --- |",
            *(
                f"| {code_span(case['id'])} | {case['state']} |"
                for suite in ("regression", "independent")
                for case in execution[suite]["cases"]
            ),
            "",
            "The companion `evidence.json` contains per-test outcomes. Local runs also retain pytest XML.",
        ]
    ai = report["qualitative"]
    lines += ["", "### Qualitative assessment", "", f"**{ai['status']}**"]
    if ai.get("usage"):
        usage = ai["usage"]
        lines += [
            "",
            f"Model {code_span(ai['model'])} · {usage['input_tokens']} input and {usage['output_tokens']} output tokens.",
        ]
    if ai.get("detail"):
        lines += ["", text(ai["detail"])]
    for finding in ai.get("findings", []):
        refs = ", ".join(code_span(ref) for ref in finding["source_references"])
        lines += [
            "",
            f"- **{text(finding['dimension'].replace('_', ' ').title())} · {finding['assessment']}** "
            f"({finding['severity']}, {finding['basis']}). {text(finding['explanation'])}",
            f"  Evidence · {text(finding['supporting_evidence'])}" + (f" ({refs})" if refs else ""),
            f"  Reviewer action · {text(finding['reviewer_action'])}",
        ]
    lines += ["", "### Proposed project memory", ""]
    lines += [f"- {code_span(path)}" for path in report["memory_changes"]] or [
        "No memory paths recorded. Compare the approved and proposed memory during review."
    ]
    lines += [
        "",
        "### Reviewer focus",
        "",
        "Inspect failed or missing scenarios, provider assumptions, and the proposed memory diff. "
        "Eligibility requires human review. Intent alignment measures the approved criteria shown here.",
    ]
    return "\n".join(lines) + "\n"


def write_report(output: Path, report: dict) -> None:
    output.mkdir(parents=True, exist_ok=True)
    (output / "evidence.json").write_text(json.dumps(report, indent=2) + "\n")
    (output / "report.md").write_text(render(report))


def memory_diffs(base: Path | None) -> list[str]:
    if base is None:
        try:
            changed = git("diff", "--name-only", "HEAD", "--", "memory").splitlines()
            new = git("ls-files", "--others", "--exclude-standard", "--", "memory").splitlines()
            return sorted(set(changed + new))
        except subprocess.CalledProcessError:
            return []
    return [
        f"memory/{name}"
        for name in MEMORY_FILES
        if (base / "memory" / name).read_bytes() != (Path("memory") / name).read_bytes()
    ]


def execute(
    intent_id: str,
    output: Path,
    *,
    approved_root: Path | None = None,
    base_revision: str | None = None,
    revision: str | None = None,
    prechecks_passed: bool = True,
) -> dict:
    start = time.monotonic()
    output = output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    for name in ("evidence.json", "report.md", "units.xml", "regression.xml", "independent.xml"):
        (output / name).unlink(missing_ok=True)
    approved = load_project(approved_root or Path("."))
    proposed = load_project()
    inventory = test_inventory()
    missing = missing_mappings(approved, inventory) | missing_mappings(proposed, inventory)
    plan = make_plan(intent_id, approved, proposed)
    if missing:
        print("Missing test mappings:", ", ".join(sorted(missing)), file=sys.stderr)
    head, dirty = evidence_identity()
    snapshot = fingerprint()
    units = run_pytest(output, "units", ["tests"])
    regression = run_pytest(output, "regression", sorted(plan.regression & inventory))
    independent = run_pytest(
        output,
        "independent",
        sorted(plan.independent & inventory),
        baseline=intent_id == "BASELINE",
    )
    execution = Execution(
        format_version=1,
        intent_id=intent_id,
        revision=revision or head,
        base_revision=base_revision,
        working_tree=dirty if revision is None else False,
        fingerprint=snapshot,
        generated_at=datetime.now(UTC),
        elapsed_seconds=round(time.monotonic() - start, 3),
        metadata_valid=not missing,
        prechecks_passed=prechecks_passed and fingerprint() == snapshot,
        units=units,
        regression=regression,
        independent=independent,
    )
    report = evaluate(execution, plan, memory_changes=memory_diffs(approved_root))
    write_report(output, report)
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--intent", default="IDD-002")
    parser.add_argument("--out", type=Path, default=Path(".idd/review"))
    parser.add_argument("--approved-root", type=Path)
    parser.add_argument("--validate-only", action="store_true")
    args = parser.parse_args()
    try:
        if args.validate_only:
            missing = missing_mappings(load_project(), test_inventory())
            if missing:
                raise ValueError(f"missing test mappings {sorted(missing)}")
            print("Intent and memory metadata validated.")
            return 0
        report = execute(args.intent, args.out, approved_root=args.approved_root)
    except (OSError, ValueError, KeyError) as error:
        print(f"Verification blocked: {error}", file=sys.stderr)
        return 2
    print(f"{report['recommendation']} · evidence in {args.out}")
    return int(report["recommendation"] == BLOCKED)


if __name__ == "__main__":
    raise SystemExit(main())
