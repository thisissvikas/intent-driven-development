# Intent-Driven Development

**Declare intent. Verify behaviour. Preserve knowledge.**

An agent can explain what software does and still miss what it was supposed to do.
If the implementation and its tests share the same misunderstanding, that behaviour can
become an accidental requirement. This repository accompanies Vikas Kumar's article
[We Abstracted Writing Code. What About the Rest of Software Engineering?](https://medium.com/@thisissvikas/we-abstracted-writing-code-what-about-the-rest-of-software-engineering-5a6c407e556c)

IDD makes approved human intent the reference for implementation and review. Independent
checks record what the software actually does. Reviewers use that evidence to assess the
change and approve updates to the project memory that will guide the next change.

```mermaid
flowchart LR
    M["Read project memory"] --> I["Declare intent"]
    I --> S["Human approves spec"]
    S --> C["Agent implements"]
    C --> V["Verify and collect evidence"]
    V --> R["Human reviews code and memory"]
    R --> M
```

## The payment retry experiment

[IDD-001](intents/001-payment-retries.md) asks for at most three retries for transient payment
failures, with exponential backoff and protection against duplicate charges. The defective
variant retries an ambiguous response with a fresh provider key. Its API reports a successful
₹1,000 payment while the provider ledger records **two charges totalling ₹2,000**.
[IDD-002](intents/002-configurable-retries.md) then adds merchant-specific retry limits while
rerunning the checks approved for IDD-001.

| Replay | Conventional tests | Regression tests | Coverage | Alignment | Critical violations | Recommendation |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| [Baseline](examples/reports/baseline.md) | 5 passed | 6 passed | N/A | N/A | 0 | Eligible for human review |
| [Defective](examples/reports/failure.md) | 6 passed | 6 passed | 5/5 | 4/5 (80%) | 1 | **Blocked** |
| [Corrected](examples/reports/success.md) | 6 passed | 6 passed | 5/5 | 5/5 (100%) | 0 | Eligible for human review |
| [Next change](examples/reports/next-change.md) | 6 passed | 10 passed | 7/7 | 7/7 (100%) | 0 | Eligible for human review |

Open the [defective PR report](examples/reports/failure.md) to see the failed criterion, the
independent charge count and the merge recommendation. The accompanying [JSON evidence](examples/reports/failure.json)
contains the per-test results. An [illustrative advisory report](examples/reports/mock-advisory.md)
shows how qualitative findings appear alongside passing checks. The [live model report](examples/reports/live-ai.md) records an authorised GPT-6 Luna assessment of IDD-002.

## Quick start

Install Python 3.12 or newer, [uv](https://docs.astral.sh/uv/getting-started/installation/),
Git and Make. In the repository root, run

```sh
uv sync
make demo
```

The replay works without credentials or external runtime services after installing dependencies.
It uses the original reference commit `a8bf455` from your Git history, creates temporary
application snapshots and writes evidence under `.idd/demo/`.

| Command | What to inspect |
| --- | --- |
| `make demo-baseline` | Original one-attempt behaviour |
| `make demo-failure` | A genuine failing check and evidence of the duplicate charge |
| `make demo-success` | The same acceptance checks with a stable provider key |
| `make demo-next-change` | Merchant policies, earlier regressions and updated memory |
| `make run` | Local simulated API at `http://127.0.0.1:8000/docs` |
| `make verify` | Deterministic evidence for the current application |
| `make review` | Consolidated review with optional model findings |

**Quantitative verification** maps actual pytest outcomes to required scenarios and
calculates coverage and intent alignment. Failed or missing required evidence blocks the
recommendation. **Qualitative review** uses the [shared rubric](verification/evaluation_rubric.md)
to surface assumptions, architectural concerns and gaps. Its findings are advisory.

## Work with Codex and GitHub

The [agent guide](AGENTS.md) explains the four skills. The interactive walkthrough exports
a clean baseline so you can declare, approve, implement, verify and document both changes
with Codex. The automated replay runs prebuilt snapshots.

On GitHub, merge a specification PR before opening an implementation PR. The read-only
verification workflow uses the approved base's independent checks. A separate trusted
workflow publishes a revision-bound report on supported same-repository PRs. Forks use
the deterministic job summary and artifacts. AI review is optional and requires a protected
environment. Follow [GitHub setup and troubleshooting](docs/walkthrough.md#path-c--github-automated-pr-review).

| Location | Contents |
| --- | --- |
| `app/`, `tests/` | Sample payment API, simulated provider and conventional tests |
| `intents/`, `memory/` | Specifications, API contracts, approved behaviours and invariants |
| `verification/` | Independent checks, evidence generator, evaluator and CI adapters |
| `.agents/skills/` | Reusable skills for declaration, implementation, verification and memory |
| `examples/`, `.github/workflows/` | Replay patches, generated reports and automation |

Read the [methodology](docs/methodology.md), follow the [walkthrough](docs/walkthrough.md)
or inspect the [experimental results](docs/results.md).

The example runs in one process and loses its in-memory state on restart. It simulates all
charges. Its scores measure explicit scenarios, and human review remains necessary.
[Future experiments](docs/results.md#future-experiments) include calibration against human
reviewers, stronger evidence integrity and trials in existing repositories.
