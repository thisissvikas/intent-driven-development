"""GitHub adapters for read-only verification and trusted review publication."""

import argparse
import io
import json
import os
import re
import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import BadZipFile, ZipFile

from verification.generate_report import (
    BLOCKED,
    Execution,
    evaluate,
    execute,
    git,
    make_plan,
    render,
    write_report,
)
from verification.project import (
    MEMORY_FILES,
    Project,
    load_project,
    missing_mappings,
    parse_project,
    test_inventory,
)
from verification.qualitative_review import (
    add_assessment,
    assess,
    build_inputs,
    git_blob,
    review_status,
)

MARKER = "<!-- idd-verification -->"
MAX_ARTIFACT = 1_000_000


def intent_from_body(body: str) -> str:
    ids = re.findall(r"(?m)^IDD-Intent: (IDD-[0-9]{3})[ \t]*\r?$", body)
    if len(ids) != 1:
        raise ValueError("add one IDD-Intent: IDD-NNN line to the implementation PR body")
    return ids[0]


def classify(paths: set[str]) -> str:
    spec = any(path.startswith("intents/") for path in paths)
    application = any(path.startswith(("app/", "tests/", "memory/")) for path in paths)
    if application and (
        spec
        or any(path.startswith(("verification/", ".github/")) for path in paths)
        or paths & {"pyproject.toml", "uv.lock", "Makefile", "AGENTS.md"}
        or any(path.startswith(".agents/") for path in paths)
    ):
        raise ValueError(
            "land specifications and verification policy before implementing the change"
        )
    if spec and any(
        not (
            path.startswith(("intents/", "docs/"))
            or re.fullmatch(r"verification/test_[a-z0-9_]+\.py", path)
        )
        for path in paths
    ):
        raise ValueError(
            "a specification PR may change its specification, documentation and verification tests"
        )
    return "specification" if spec else "implementation" if application else "maintenance"


def require_intent(project: Project, intent_id: str) -> None:
    if intent_id not in project.intents:
        raise ValueError("the selected specification does not exist on the approved base")
    lineage = {intent_id, *(prev.metadata.id for prev in project.predecessors(intent_id))}
    if missing := project.implemented - lineage:
        raise ValueError(
            f"the selected intent does not preserve implemented intents {sorted(missing)}"
        )


def append_summary(body: str) -> None:
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with Path(summary).open("a") as file:
            file.write(body + "\n")
    print(body)


def output_value(name: str, value: str) -> None:
    output = os.environ.get("GITHUB_OUTPUT")
    if output:
        with Path(output).open("a") as file:
            file.write(f"{name}={value}\n")


def verify_event(candidate: Path, approved: Path, event: dict, output: Path) -> int:
    pr = event["pull_request"]
    head, base = pr["head"]["sha"], pr["base"]["sha"]
    if (
        git("rev-parse", "HEAD", root=candidate) != head
        or git("rev-parse", "HEAD", root=approved) != base
    ):
        raise ValueError("checkout and GitHub event revisions differ")
    subprocess.run(["git", "fetch", "--no-tags", str(approved), base], cwd=candidate, check=True)
    paths = set(
        git("diff", "--no-renames", "--name-only", f"{base}...{head}", root=candidate).splitlines()
    )
    kind = classify(paths)
    ruff = Path(sys.executable).with_name("ruff")
    config = str(approved / "pyproject.toml")
    checks = [
        subprocess.run(command, cwd=candidate, check=False).returncode == 0
        for command in (
            [str(ruff), "format", "--check", "--config", config, "."],
            [str(ruff), "check", "--config", config, "."],
        )
    ]
    if kind != "implementation":
        project = load_project(candidate)
        if missing := missing_mappings(project, test_inventory(candidate)):
            raise ValueError(f"missing independent check mappings {sorted(missing)}")
        status = "PASSED" if all(checks) else "FAILED"
        append_summary(
            f"## IDD {kind} checks · {status}\n\nRevision `{head}`.\n\n"
            "Checked formatting, lint and intent/memory structure. "
            "Implementation acceptance checks run on the implementation PR."
        )
        return int(not all(checks))

    intent_id = intent_from_body(pr.get("body") or "")
    approved_project = load_project(approved)
    require_intent(approved_project, intent_id)
    with TemporaryDirectory(prefix="idd-ci-") as directory:
        stage = Path(directory)
        for name in ("app", "tests", "memory"):
            shutil.copytree(candidate / name, stage / name, symlinks=True)
        for name in ("intents", "verification"):
            shutil.copytree(approved / name, stage / name, symlinks=True)
        for name in ("pyproject.toml", "uv.lock"):
            shutil.copy2(approved / name, stage / name)

        previous_directory = Path.cwd()
        try:
            os.chdir(stage)
            report = execute(
                intent_id,
                output,
                approved_root=approved,
                base_revision=base,
                revision=head,
                prechecks_passed=all(checks),
            )
        finally:
            os.chdir(previous_directory)

    append_summary(
        render(report, compact=True)
        + "\nQualitative review and PR posting are handled by the separate trusted workflow. "
        "Fork PRs use this summary and the deterministic evidence artifact.\n"
    )
    return int(report["recommendation"] == BLOCKED)


def gh(path: str, *, method: str = "GET", data: dict | None = None, raw: bool = False):
    command = ["gh", "api", "--method", method, path]
    if data is not None:
        command += ["--input", "-"]
    result = subprocess.run(
        command,
        input=json.dumps(data).encode() if data is not None else None,
        capture_output=True,
        check=True,
        timeout=30,
    )
    return result.stdout if raw else json.loads(result.stdout)


@dataclass(frozen=True)
class Publication:
    repo: str
    pr: int
    run_id: int
    run_number: int
    attempt: int
    head: str
    base: str
    intent_id: str
    upstream_passed: bool

    @property
    def current_marker(self) -> str:
        return f"<!-- idd-run:{self.run_number}:{self.attempt} -->"


def publication(event: dict, repo: str) -> Publication | None:
    run = event["workflow_run"]
    candidates = run["pull_requests"]
    if (
        run["event"] != "pull_request"
        or run["path"] != ".github/workflows/verify.yml"
        or run["conclusion"] not in ("success", "failure")
        or run["head_repository"]["full_name"] != repo
        or len(candidates) != 1
    ):
        return None
    linked = candidates[0]
    number = int(linked["number"])
    pr = gh(f"repos/{repo}/pulls/{number}")
    if (
        pr["state"] != "open"
        or pr["head"]["repo"]["full_name"] != repo
        or pr["base"]["repo"]["full_name"] != repo
        or pr["base"]["ref"] != event["repository"]["default_branch"]
        or pr["head"]["sha"] != run["head_sha"]
        or pr["head"]["sha"] != linked["head"]["sha"]
        or pr["base"]["sha"] != linked["base"]["sha"]
    ):
        return None
    if any(
        not re.fullmatch(r"[a-f0-9]{40}", sha) for sha in (pr["head"]["sha"], pr["base"]["sha"])
    ):
        return None
    try:
        intent_id = intent_from_body(pr.get("body") or "")
    except ValueError:
        return None
    return Publication(
        repo,
        number,
        int(run["id"]),
        int(run["run_number"]),
        int(run["run_attempt"]),
        pr["head"]["sha"],
        pr["base"]["sha"],
        intent_id,
        run["conclusion"] == "success",
    )


def read_evidence(archive_bytes: bytes) -> Execution:
    if len(archive_bytes) > MAX_ARTIFACT:
        raise ValueError("evidence archive exceeds the size limit")
    with ZipFile(io.BytesIO(archive_bytes)) as archive:
        matches = [item for item in archive.infolist() if item.filename == "evidence.json"]
        if len(matches) != 1 or matches[0].file_size > MAX_ARTIFACT:
            raise ValueError("missing, ambiguous or oversized evidence file")
        with archive.open(matches[0]) as file:
            report = json.loads(file.read(MAX_ARTIFACT + 1))
    # Only the validated execution records are consumed. The Markdown and computed fields
    # in the uploaded archive have no authority in the privileged job.
    return Execution.model_validate_json(json.dumps(report["execution"]))


def load_artifact(target: Publication) -> Execution | None:
    path = f"repos/{target.repo}/actions"
    artifacts = gh(f"{path}/runs/{target.run_id}/artifacts?per_page=100")["artifacts"]
    name = f"idd-deterministic-{target.run_id}-{target.attempt}"
    matches = [item for item in artifacts if item["name"] == name and not item["expired"]]
    if not matches:
        return None
    if len(matches) != 1 or matches[0]["size_in_bytes"] > MAX_ARTIFACT:
        raise ValueError("unexpected artifact count or size")
    artifact_id = int(matches[0]["id"])
    return read_evidence(gh(f"{path}/artifacts/{artifact_id}/zip", raw=True))


def load_pr_projects(root: Path, target: Publication):
    specs = git(
        "ls-tree", "-r", "--name-only", target.base, "--", "intents", root=root
    ).splitlines()
    specs = [path for path in specs if re.fullmatch(r"intents/[0-9]{3}-[a-z0-9-]+\.md", path)]
    if len(specs) > 25:
        raise ValueError("too many specs for the reference workflow")
    declarations = {path: git_blob(root, target.base, path) for path in specs}
    before = {name: git_blob(root, target.base, f"memory/{name}") for name in MEMORY_FILES}
    after = {name: git_blob(root, target.head, f"memory/{name}") for name in MEMORY_FILES}
    return (
        parse_project(declarations, before),
        parse_project(declarations, after),
        [f"memory/{name}" for name in MEMORY_FILES if before[name] != after[name]],
    )


def validate_execution(execution: Execution, target: Publication, plan) -> None:
    if (
        execution.revision != target.head
        or execution.base_revision != target.base
        or execution.working_tree
        or execution.intent_id != target.intent_id
    ):
        raise ValueError("evidence does not describe this pull request revision")
    suites = (
        (execution.units, None),
        (execution.regression, plan.regression),
        (execution.independent, plan.independent),
    )
    for run, expected in suites:
        actual = {case.id for case in run.cases}
        if (
            len(actual) != len(run.cases)
            or (expected is not None and not actual <= expected)
            or (expected is None and any(not node.startswith("tests/") for node in actual))
        ):
            raise ValueError("evidence contains unexpected test identifiers")
        if run.complete and (
            not actual
            or run.exit_code not in (0, 1)
            or (run.exit_code == 0 and any(case.state == "FAILED" for case in run.cases))
            or (run.exit_code == 1 and all(case.state == "PASSED" for case in run.cases))
        ):
            raise ValueError("evidence contains inconsistent pytest results")
        for case in run.cases:
            if (
                case.charges
                and case.state == "PASSED"
                and (
                    case.charges.expected_charges != case.charges.observed_charges
                    or case.charges.expected_total_minor != case.charges.observed_total_minor
                )
            ):
                raise ValueError("a passing check contains contradictory charge measurements")


def publish_comment(target: Publication, body: str, *, ai: bool) -> bool:
    path = f"repos/{target.repo}"
    # GitHub serialises comment jobs for the PR. Re-check the live PR after listing comments.
    pages = subprocess.check_output(
        ["gh", "api", "--paginate", "--slurp", f"{path}/issues/{target.pr}/comments?per_page=100"],
        timeout=30,
    )
    comments = [comment for page in json.loads(pages) for comment in page]
    ours = next(
        (
            c
            for c in comments
            if c["user"]["login"] == "github-actions[bot]" and c["body"].startswith(MARKER)
        ),
        None,
    )
    if ours:
        rank = re.search(r"<!-- idd-run:(\d+):(\d+) -->", ours["body"])
        if rank and tuple(map(int, rank.groups())) > (target.run_number, target.attempt):
            return False
        if target.current_marker in ours["body"] and "<!-- idd-ai -->" in ours["body"] and not ai:
            return False
    live = gh(f"{path}/pulls/{target.pr}")
    if (
        live["state"] != "open"
        or live["head"]["sha"] != target.head
        or live["base"]["sha"] != target.base
        or intent_from_body(live.get("body") or "") != target.intent_id
    ):
        return False
    marker = "<!-- idd-ai -->\n" if ai else ""
    payload = {"body": f"{MARKER}\n{target.current_marker}\n{marker}{body}"}
    if ours:
        gh(f"{path}/issues/comments/{int(ours['id'])}", method="PATCH", data=payload)
    else:
        gh(f"{path}/issues/{target.pr}/comments", method="POST", data=payload)
    return True


def publish(event: dict, output: Path, *, ai: bool) -> int:
    repo = os.environ["GITHUB_REPOSITORY"]
    target = publication(event, repo)
    if target is None:
        append_summary(
            "IDD reporting skipped. No current, supported same-repository implementation PR was associated with the run."
        )
        return 0
    execution = load_artifact(target)
    if execution is None:
        append_summary(
            "IDD reporting skipped. The verification run did not publish usable evidence. Inspect its job summary."
        )
        return 0
    root = Path.cwd()
    fetch = [
        "git",
        "-c",
        "credential.helper=",
        "-c",
        "credential.helper=!gh auth git-credential",
        "fetch",
        "--no-tags",
        "origin",
    ]
    subprocess.run([*fetch, target.base], check=True, timeout=60, capture_output=True)
    subprocess.run(
        [*fetch, f"refs/pull/{target.pr}/head"], check=True, timeout=60, capture_output=True
    )
    if git("rev-parse", "FETCH_HEAD", root=root) != target.head:
        raise ValueError("the pull request moved during reporting")
    paths = set(
        git(
            "diff", "--no-renames", "--name-only", f"{target.base}...{target.head}", root=root
        ).splitlines()
    )
    if classify(paths) != "implementation":
        append_summary("IDD reporting skipped. This run was not an implementation PR.")
        return 0
    approved, proposed, changed = load_pr_projects(root, target)
    require_intent(approved, target.intent_id)
    plan = make_plan(target.intent_id, approved, proposed)
    validate_execution(execution, target, plan)
    report = evaluate(
        execution, plan, memory_changes=changed, upstream_passed=target.upstream_passed
    )
    if ai:
        result = assess(lambda: build_inputs(root, target.base, target.head, report))
    elif os.environ.get("IDD_AI_REVIEW_ENABLED") == "true":
        result = review_status(
            "SKIPPED", "Qualitative review requires approval in the idd-ai-review environment."
        )
    else:
        result = review_status(
            "NOT CONFIGURED", "The repository has not enabled automated qualitative review."
        )
    report = add_assessment(report, result)
    write_report(output, report)
    run_url = (
        f"https://github.com/{target.repo}/actions/runs/{target.run_id}/attempts/{target.attempt}"
    )
    body = render(report, compact=True) + f"\n[Deterministic run and evidence]({run_url})\n"
    try:
        posted = publish_comment(target, body, ai=ai)
    except subprocess.CalledProcessError:
        posted = False
    append_summary(
        body + ("\nPR comment published.\n" if posted else "\nPR comment skipped or unavailable.\n")
    )
    output_value("review_ready", "true")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=["verify", "publish", "publish-ai"])
    parser.add_argument("--candidate", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    try:
        event = json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_text())
        output = args.out.resolve()
        if args.mode == "verify":
            return verify_event(args.candidate.resolve(), Path.cwd(), event, output)
        return publish(event, output, ai=args.mode == "publish-ai")
    except (BadZipFile, OSError, KeyError, ValueError, subprocess.SubprocessError) as error:
        if args.mode == "verify":
            append_summary(f"## IDD verification blocked\n\n{str(error)[:1000]}")
            return 2
        # Never echo untrusted artifact data or model/API errors to the privileged job summary.
        append_summary(
            "## IDD reporting unavailable\n\nThe trusted publisher could not validate or retrieve the evidence. Inspect the deterministic run."
        )
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
