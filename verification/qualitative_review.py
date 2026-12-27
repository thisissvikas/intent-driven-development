"""Run optional structured OpenAI review against approved and proposed snapshots."""

import argparse
import difflib
import json
import os
import re
import subprocess
from collections.abc import Callable
from pathlib import Path

from verification.evaluation_schema import Assessment
from verification.generate_report import (
    ADVISORY,
    ELIGIBLE,
    Execution,
    fingerprint,
    git,
    write_report,
)
from verification.project import MEMORY_FILES, checked_intents

MAX_BLOB = 24_000
MAX_INPUT = 85_000
SOURCE_PATH = re.compile(r"app/(?:[a-zA-Z0-9_-]+/)*[a-zA-Z0-9_-]+\.py")
SECRET = re.compile(
    r"(?i)-----BEGIN [A-Z ]*PRIVATE KEY-----|\b(?:sk-[A-Za-z0-9_-]{16,}|"
    r"gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|(?:AKIA|ASIA)[A-Z0-9]{16})\b|"
    r"""(?m:\b(?:api[_-]?key|secret|password|token)\b\s*[:=]\s*["'][^"'\n]{12,}["'])"""
)
RUBRIC = Path(__file__).with_name("evaluation_rubric.md")


class ProviderUnavailable(Exception):
    pass


class ReviewRejected(ValueError):
    pass


def review_status(status: str, detail: str = "") -> dict:
    return {"status": status, **({"detail": detail} if detail else {})}


def git_blob(root: Path, sha: str, path: str, *, optional: bool = False) -> str:
    if not re.fullmatch(r"[a-f0-9]{40}", sha) or not re.fullmatch(r"[a-zA-Z0-9_./-]+", path):
        raise ValueError("invalid Git object reference")
    ref = f"{sha}:{path}"
    try:
        size = int(git("cat-file", "-s", ref, root=root))
    except subprocess.CalledProcessError:
        if optional:
            return ""
        raise
    if size > MAX_BLOB or git("cat-file", "-t", ref, root=root) != "blob":
        raise ValueError("an evaluation artifact exceeds the Git blob limit or is not a file")
    return subprocess.check_output(["git", "cat-file", "blob", ref], cwd=root).decode()


def source_paths(root: Path, sha: str | None) -> set[str]:
    if sha is None:
        paths = (p.relative_to(root).as_posix() for p in (root / "app").rglob("*.py"))
    else:
        paths = git("ls-tree", "-r", "--name-only", sha, "--", "app", root=root).splitlines()
    result = {path for path in paths if SOURCE_PATH.fullmatch(path)}
    if len(result) > 25:
        raise ValueError("application source exceeds the file limit")
    return result


def working_blob(root: Path, name: str, *, optional: bool = False) -> str:
    path = root / name
    if path.is_symlink() or not path.resolve().is_relative_to(root.resolve()):
        raise ValueError("evaluation excludes symbolic links")
    if optional and not path.exists():
        return ""
    if path.stat().st_size > MAX_BLOB:
        raise ValueError("a working-tree evaluation artifact exceeds the file limit")
    return path.read_text()


def diff(before: dict[str, str], after: dict[str, str]) -> str:
    return "".join(
        line
        for path in sorted(before.keys() | after.keys())
        for line in difflib.unified_diff(
            before.get(path, "").splitlines(keepends=True),
            after.get(path, "").splitlines(keepends=True),
            fromfile=f"a/{path}",
            tofile=f"b/{path}",
        )
    )


def build_inputs(root: Path, base: str, head: str | None, report: dict) -> dict:
    spec = report["specification"]
    if not spec or not re.fullmatch(r"intents/[0-9]{3}-[a-z0-9-]+\.md", spec):
        raise ValueError("a valid approved specification path is required")
    specification = git_blob(root, base, spec)
    approved_intent = next(iter(checked_intents({spec: specification}).values()))
    observed_criteria = [
        {key: value for key, value in criterion.items() if key != "state"}
        for criterion in report["criteria"]
    ]
    if observed_criteria != [
        criterion.model_dump() for criterion in approved_intent.metadata.criteria
    ]:
        raise ValueError("execution criteria do not match the approved specification")
    memory_paths = [f"memory/{name}" for name in MEMORY_FILES]
    approved_memory = {path: git_blob(root, base, path) for path in memory_paths}
    current = (
        (lambda path, optional=False: working_blob(root, path, optional=optional))
        if head is None
        else (lambda path, optional=False: git_blob(root, head, path, optional=optional))
    )
    proposed_memory = {path: current(path) for path in memory_paths}
    old_paths, new_paths = source_paths(root, base), source_paths(root, head)
    previous_app = {path: git_blob(root, base, path) for path in old_paths}
    proposed_app = {path: current(path) for path in new_paths}
    return {
        "approved_reference": {
            "base": base,
            "original_intent": approved_intent.original,
            "specification_path": spec,
            "specification": specification,
            "memory": approved_memory,
        },
        "proposed_change": {
            "head": head or "working tree",
            "application_sources": proposed_app,
            "implementation_diff": diff(previous_app, proposed_app),
            "memory_diff": diff(approved_memory, proposed_memory),
        },
        "deterministic_evidence": {
            key: report[key]
            for key in (
                "criteria",
                "coverage",
                "alignment",
                "conventional",
                "regression",
                "critical_invariant_violations",
                "observations",
                "recommendation",
            )
        },
        "supplied_paths": sorted(old_paths | new_paths | set(memory_paths) | {spec}),
    }


def openai_assessment(
    model: str, api_key: str, rubric: str, payload: str
) -> tuple[object, dict | None]:
    try:
        from openai import APIConnectionError, APIStatusError, OpenAI
    except ImportError as error:
        raise ProviderUnavailable(
            "Install the optional AI dependency with uv sync --extra ai."
        ) from error

    try:
        with OpenAI(
            api_key=api_key,
            base_url="https://api.openai.com/v1",
            timeout=45.0,
            max_retries=0,
        ) as client:
            response = client.responses.parse(
                model=model,
                instructions=rubric,
                input=payload,
                text_format=Assessment,
                max_output_tokens=8_000,
                store=False,
            )
    except APIConnectionError as error:
        raise ProviderUnavailable(
            "The model provider timed out or could not be reached."
        ) from error
    except APIStatusError as error:
        if error.status_code == 429 or error.status_code >= 500:
            raise ProviderUnavailable(
                "The model provider is rate limited or unavailable."
            ) from error
        raise ReviewRejected(
            f"The model provider rejected the request (HTTP {error.status_code})."
        ) from error
    if response.status != "completed" or response.output_parsed is None:
        raise ReviewRejected("The model returned an incomplete, refused or invalid assessment.")
    usage = response.usage
    return response.output_parsed, (
        {"input_tokens": usage.input_tokens, "output_tokens": usage.output_tokens}
        if usage
        else None
    )


def assess(
    inputs: Callable[[], dict],
    *,
    env=os.environ,
    provider=openai_assessment,
    rubric: str | None = None,
) -> dict:
    if env.get("IDD_AI_REVIEW_ENABLED", "").lower() != "true":
        return review_status("NOT CONFIGURED", "Deterministic review ran without a model.")
    model, key = env.get("IDD_AI_MODEL", "").strip(), env.get("OPENAI_API_KEY", "").strip()
    if not model or not key:
        return review_status(
            "NOT CONFIGURED", "Set IDD_AI_MODEL and OPENAI_API_KEY to enable review."
        )
    try:
        data = inputs()
        payload = json.dumps(data, ensure_ascii=False)
        if (
            len(payload.encode()) > MAX_INPUT
            or SECRET.search(payload)
            or SECRET.search(json.dumps(data).replace('\\"', '"'))
        ):
            return review_status(
                "SKIPPED", "The input exceeded the size limit or matched a credential pattern."
            )
        output, usage = provider(model, key, rubric or RUBRIC.read_text(), payload)
        result = Assessment.model_validate(output)
        paths = set(data["supplied_paths"])
        for finding in result.findings:
            for ref in finding.source_references:
                path, _, line = ref.partition(":")
                if path not in paths or (
                    line and not re.fullmatch(r"[1-9][0-9]*(?:-[1-9][0-9]*)?", line)
                ):
                    raise ReviewRejected(
                        "The assessment cited a file that was not supplied or used an invalid reference."
                    )
        return {
            "status": "COMPLETED",
            "model": model,
            "findings": [finding.model_dump(mode="json") for finding in result.findings],
            "usage": usage,
        }
    except ProviderUnavailable as error:
        return review_status("UNAVAILABLE", str(error))
    except ReviewRejected as error:
        return review_status("ERROR", str(error))
    except (ValueError, OSError, KeyError, subprocess.CalledProcessError):
        return review_status(
            "ERROR", "The review inputs or the structured model response could not be validated."
        )


def add_assessment(report: dict, assessment: dict) -> dict:
    recommendation = report["recommendation"]
    if recommendation in (ELIGIBLE, ADVISORY):
        has_advice = any(
            finding["assessment"] != "ALIGNED" for finding in assessment.get("findings", [])
        )
        recommendation = ADVISORY if has_advice else ELIGIBLE
    return {**report, "qualitative": assessment, "recommendation": recommendation}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", default=os.environ.get("IDD_AI_BASE"))
    parser.add_argument("--out", type=Path, default=Path(".idd/review"))
    args = parser.parse_args()
    try:
        report = json.loads((args.out / "evidence.json").read_text())
        execution = Execution.model_validate_json(json.dumps(report["execution"]))
        if execution.fingerprint != fingerprint():
            raise ValueError("verification evidence belongs to a different working-tree snapshot")
    except (OSError, ValueError, KeyError) as error:
        parser.exit(2, f"Run deterministic verification first. {error}\n")

    def prepare():
        base = git("rev-parse", "--verify", "--end-of-options", f"{args.base}^{{commit}}")
        return build_inputs(Path("."), base, None, report)

    ai = assess(prepare)
    if ai["status"] == "ERROR" and not args.base:
        ai = review_status("SKIPPED", "Set IDD_AI_BASE to the approved specification commit.")
    consolidated = add_assessment(report, ai)
    write_report(args.out, consolidated)
    print(f"Qualitative review · {ai['status']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
