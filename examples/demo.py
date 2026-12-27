"""Replay the reference changes in temporary copies or export a clean baseline."""

import argparse
import io
import json
import shutil
import subprocess
import sys
import tarfile
from dataclasses import dataclass
from pathlib import Path
from tempfile import TemporaryDirectory, mkdtemp

ROOT = Path(__file__).resolve().parents[1]
REPLAY_REVISION = "a8bf4552977150e6eb61d5b05ff18a095c44b8ae"
FIRST = ROOT / "examples/baseline/001-retries.patch"
SECOND = ROOT / "examples/passing/002-merchant-policy.patch"
DEFECT = ROOT / "examples/failing/rotate-key.patch"
IGNORE = shutil.ignore_patterns("__pycache__", ".pytest_cache", ".ruff_cache", ".DS_Store")


@dataclass(frozen=True)
class Replay:
    intent: str
    introduction: str
    reverse: tuple[Path, ...] = ()
    defect: bool = False
    proposal: Path | None = None


REPLAYS = {
    "baseline": Replay(
        "BASELINE",
        "One attempt per payment. Inspect the baseline memory.",
        (SECOND, FIRST),
    ),
    "failure": Replay(
        "IDD-001",
        "The provider charges, loses its response, and receives a new key on retry.",
        (SECOND,),
        defect=True,
        proposal=FIRST,
    ),
    "success": Replay(
        "IDD-001",
        "The retry reuses the original provider key. Run the same acceptance suite.",
        (SECOND,),
        proposal=FIRST,
    ),
    "next-change": Replay(
        "IDD-002",
        "Add merchant policies and rerun the approved IDD-001 scenarios.",
        proposal=SECOND,
    ),
}


def copy_project(destination: Path) -> None:
    paths = ("app", "tests", "verification", "memory", "intents", "pyproject.toml", "uv.lock")
    try:
        archive = subprocess.check_output(
            ["git", "archive", "--format=tar", REPLAY_REVISION, *paths],
            cwd=ROOT,
            stderr=subprocess.DEVNULL,
        )
    except subprocess.CalledProcessError:
        raise SystemExit(
            f"The demo needs reference commit {REPLAY_REVISION[:7]}. Run it from a full Git clone."
        ) from None
    with tarfile.open(fileobj=io.BytesIO(archive), mode="r:") as snapshot:
        snapshot.extractall(destination, filter="data")


def patch(destination: Path, path: Path, *, reverse: bool = False) -> None:
    subprocess.run(
        ["git", "apply", "--whitespace=nowarn", *(["--reverse"] if reverse else []), str(path)],
        cwd=destination,
        check=True,
    )


def run(stage: str) -> None:
    replay = REPLAYS[stage]
    print(f"\n{stage.upper()} · {replay.introduction}", flush=True)
    output = ROOT / ".idd" / "demo" / stage
    output.mkdir(parents=True, exist_ok=True)
    for file in ("evidence.json", "report.md", "memory.patch"):
        (output / file).unlink(missing_ok=True)
    with TemporaryDirectory(prefix="idd-demo-") as temporary:
        candidate = Path(temporary) / "candidate"
        candidate.mkdir()
        copy_project(candidate)
        for change in replay.reverse:
            patch(candidate, change, reverse=True)
        args = []
        if replay.proposal:
            approved = candidate.with_name("approved")
            shutil.copytree(candidate, approved, ignore=IGNORE)
            patch(approved, replay.proposal, reverse=True)
            args = ["--approved-root", str(approved)]
        if replay.defect:
            patch(candidate, DEFECT)
        code = subprocess.run(
            [
                sys.executable,
                "-m",
                "verification.generate_report",
                "--intent",
                replay.intent,
                "--out",
                str(output),
                *args,
            ],
            cwd=candidate,
            check=False,
        ).returncode
        report = json.loads((output / "evidence.json").read_text())
        if replay.proposal:
            memory = [part for part in replay.proposal.read_text().splitlines(keepends=True)]
            keep = False
            changes = []
            for line in memory:
                if line.startswith("--- a/"):
                    keep = line.startswith("--- a/memory/")
                if keep:
                    changes.append(line)
            (output / "memory.patch").write_text("".join(changes))

    expected = (0, 0) if stage == "baseline" else (7, 7) if stage == "next-change" else (5, 5)
    total, passed = expected
    if replay.defect:
        passed = 4
    aligned = report["alignment"] == {"numerator": passed, "denominator": total}
    covered = report["coverage"] == {"numerator": total, "denominator": total}
    expected_recommendation = "BLOCKED" if replay.defect else "ELIGIBLE FOR HUMAN REVIEW"
    if (
        code != int(replay.defect)
        or report["recommendation"] != expected_recommendation
        or report["conventional"] != "PASSED"
        or report["regression"] != "PASSED"
        or not aligned
        or not covered
    ):
        raise SystemExit(f"Unexpected {stage} verification result. Inspect {output / 'report.md'}")
    if replay.defect:
        expected_observation = any(
            item["test"] == "verification/test_acceptance.py::test_charge_survives_lost_response"
            and item["expected_charges"] == 1
            and item["observed_charges"] == 2
            and item["expected_total_minor"] == 100_000
            and item["observed_total_minor"] == 200_000
            for item in report["observations"]
        )
        failed = [item["id"] for item in report["criteria"] if item["state"] != "PASSED"]
        failed_nodes = [
            case["id"]
            for case in report["execution"]["independent"]["cases"]
            if case["state"] != "PASSED"
        ]
        if (
            failed != ["AC-005"]
            or failed_nodes
            != ["verification/test_acceptance.py::test_charge_survives_lost_response"]
            or report["critical_invariant_violations"] != ["INV-001"]
            or not expected_observation
        ):
            raise SystemExit("Failure differed from the intended duplicate-charge defect.")
        print("Confirmed duplicate charge · ₹1,000 expected, ₹2,000 charged.")
    elif report["critical_invariant_violations"]:
        raise SystemExit("Unexpected critical invariant violation.")
    print(
        f"{expected_recommendation} · {passed}/{total} criteria passed · {output.relative_to(ROOT)}"
    )


def export(destination: Path | None) -> None:
    if destination is None:
        destination = Path(mkdtemp(prefix="idd-baseline-"))
    else:
        destination = destination.expanduser().resolve()
        destination.mkdir(parents=True, exist_ok=False)
    copy_project(destination)
    patch(destination, SECOND, reverse=True)
    patch(destination, FIRST, reverse=True)
    for name in ("AGENTS.md", "Makefile", ".gitignore", ".env.example"):
        shutil.copy2(ROOT / name, destination / name)
    shutil.copytree(ROOT / ".agents", destination / ".agents", ignore=IGNORE)
    # Approved replay examples remain available in the original repository.
    for spec in (destination / "intents").glob("*.md"):
        spec.unlink()
    subprocess.run(["git", "init", "-q"], cwd=destination, check=True)
    print(destination)


def clean() -> None:
    output = ROOT / ".idd"
    folders = [output / "review", *(output / "demo" / stage for stage in REPLAYS)]
    for folder in folders:
        if folder.resolve() != folder or not folder.is_dir():
            continue
        for name in (
            "evidence.json",
            "report.md",
            "memory.patch",
            "units.xml",
            "regression.xml",
            "independent.xml",
        ):
            (folder / name).unlink(missing_ok=True)
        if not any(folder.iterdir()):
            folder.rmdir()
    for folder in (output / "demo", output):
        if folder.resolve() == folder and folder.is_dir() and not any(folder.iterdir()):
            folder.rmdir()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=[*REPLAYS, "all", "export", "clean"])
    parser.add_argument("--destination", type=Path)
    args = parser.parse_args()
    if args.stage == "export":
        export(args.destination)
    elif args.stage == "clean":
        clean()
    elif args.stage == "all":
        for stage in REPLAYS:
            run(stage)
    else:
        run(args.stage)


if __name__ == "__main__":
    main()
