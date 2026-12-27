# Walkthrough

Use Python 3.12 or newer, uv, Make and Git. The replay needs no API keys after
dependency installation. The interactive path requires a coding agent and human review.

## Path A — Automated demonstration

```sh
git clone https://github.com/thisissvikas/intent-driven-development.git
cd intent-driven-development
uv sync
make demo
```

If you already have a local copy, start with `uv sync`. Run the individual scenarios
when you want to inspect stages in order.

| Command | What to open |
| --- | --- |
| `make demo-baseline` | `.idd/demo/baseline/report.md` and the [baseline patch](../examples/baseline/001-retries.patch) in reverse |
| `make demo-failure` | `.idd/demo/failure/report.md` and `independent.xml` for the provider-ledger failure |
| `make demo-success` | `.idd/demo/success/report.md` and `memory.patch` |
| `make demo-next-change` | `.idd/demo/next-change/report.md` and `memory.patch` |

Representative output from the replay follows. The stages also display pytest output.

```text
ELIGIBLE FOR HUMAN REVIEW · 0/0 criteria passed · .idd/demo/baseline
Confirmed duplicate charge · ₹1,000 expected, ₹2,000 charged.
BLOCKED · 4/5 criteria passed · .idd/demo/failure
ELIGIBLE FOR HUMAN REVIEW · 5/5 criteria passed · .idd/demo/success
ELIGIBLE FOR HUMAN REVIEW · 7/7 criteria passed · .idd/demo/next-change
```

Each run writes `evidence.json`, `report.md` and JUnit XML for conventional, regression
and independent tests. Where applicable `memory.patch` shows what a reviewer would
approve with the implementation. See [captured example reports](results.md#captured-evidence).
The failure replay succeeds as a demonstration only when the underlying verifier exits 1
and the precise duplicate-charge observation is present. An unexpected failure stops it.

The service runs locally with `make run`. Its interactive API documentation is at
`http://127.0.0.1:8000/docs`. For example

```sh
curl -s http://127.0.0.1:8000/payments \
  -H 'Content-Type: application/json' \
  -d '{"merchant_id":"example","idempotency_key":"order-1","amount_minor":100000}'
```

This creates a simulated INR payment for 100,000 paise. Repeat the request to observe
the same payment ID. The default provider always succeeds. The replay uses deterministic
provider sequences for errors and records backoff delays without sleeping.

## Path B — Interactive agent-driven development

Export a fresh baseline from the reference repository. The command prints the directory,
creates a separate local Git repository and refuses an existing explicit destination.
The export includes the original app and memory, the skill files and independently written
example checks. It starts without active intent specifications.

```sh
uv run --locked python -m examples.demo export
```

Open the printed directory in Codex and run these commands there. Use a fresh Codex session
so the repository skills are discovered. Keep the original repository open for reference.

```sh
uv sync
make test
make verify INTENT=BASELINE
git add .
git commit -m "Record the original payment baseline"
```

Codex reads the canonical skills in `.agents/skills/`. For Claude Code, link the same skill
directories into `.claude/skills/`. OpenCode also scans `.agents/skills/`. Use the native skill
discovery appropriate to your installed agent. [Codex skills](https://learn.chatgpt.com/docs/build-skills) ·
[Claude Code skills](https://code.claude.com/docs/en/skills) · [OpenCode skills](https://opencode.ai/docs/skills/)

Use the following prompts in sequence. Review or amend the proposed expectations yourself
before authorising implementation. The supplied [IDD-001](../intents/001-payment-retries.md)
and [IDD-002](../intents/002-configurable-retries.md) are examples of the expected content and
contain the executable node mappings for the shipped independent checks.

### 1. Understand the baseline

```text
Read AGENTS.md and all three files under memory/. Describe the payment lifecycle,
logical payment identity, provider guarantees, and baseline outcomes. Cite the
behaviour and invariant IDs. Then run make verify INTENT=BASELINE and compare the evidence
with memory. Do not edit files.
```

### 2. Declare IDD-001

```text
Use $declare-intent. Capture this request verbatim as IDD-001. Before creating a
specification, list the material ambiguities and the existing invariants it affects.

Introduce automatic retries for failed payments, with a maximum of three retries using exponential backoff. Retry only transient failures and ensure that a customer can never be charged twice for the same transaction.
```

### 3. Generate the specification

```text
Use $declare-intent to write intents/001-payment-retries.md. Specify one initial
attempt plus three retries with delays of 1, 2 and 4 seconds, stopping at success.
Define transient failures, permanent declines, and ambiguity after a lost response.
Preserve the merchant/key identity and specify how the provider replays a committed
charge on the same key. Map AC-001 through AC-005 to the existing verification
functions, marking AC-005 critical. Use the shipped IDD-001 example as a metadata
reference if needed. Record a plan and expected memory changes. Stop for my approval.
```

### 4. Review and approve the specification

```text
Review the draft as a verifier. Show each criterion, the mapped test, and the
provider or API observation it requires. Flag ambiguities, regressions, or conflicts.
Run uv run --locked python -m verification.generate_report --validate-only.
Wait for my decision before changing application code.
```

Read the diff and independent checks. Confirm that an ambiguous response cannot safely
be retried with a fresh key. When satisfied, commit the spec on its own and tell the agent
which commit you personally approved. Use `approval: specification-pr` for the GitHub
workflow and the example label for a local exercise. Local approval remains an exercise.

### 5. Implement the approved intent

```text
Use $implement-intent. I approve the IDD-001 specification in the current commit
for this exercise. Implement it through the existing API and add a conventional
transient-recovery test. Keep the approved specification and independent checks intact.
Run make test and record the decisions I should review.
```

### 6. Verify independently

```text
Use $verify-intent. Run make verify INTENT=IDD-001. Explain each acceptance outcome,
including what the provider ledger established and which regression checks ran.
Keep approved requirements and tests unchanged.
```

### 7. Investigate the duplicate-charge defect

```text
Create a separate local practice branch. On that branch only, temporarily rotate the
provider idempotency key after a lost response. Run make test and make verify INTENT=IDD-001.
Show how a successful API response and conventional tests can coexist with two actual
charges. Cite the failed case and the recorded total. Keep the defect off the corrected branch.
```

### 8. Correct the implementation

```text
Use $implement-intent to remove the key rotation on the practice branch, preserving
a stable provider key across attempts. Explain how concurrent submissions share
payment identity. Keep the approved spec and independent tests unchanged.
```

### 9. Generate evidence

```text
Use $verify-intent to run make verify INTENT=IDD-001 again on the corrected
implementation. Provide paths to the Markdown and JSON reports and identify any
remaining uncertainty. If model review is disabled, report the deterministic evidence.
```

### 10. Update and review project memory

```text
Use $update-memory. Propose the smallest memory diff that records the validated retry
policy, the provider's idempotency guarantee, and the new verification mapping for
INV-001. Rerun verification for the updated snapshot. Show me the application and memory
diffs together for human review.
```

Review the changes and record your approval before proceeding. Commit the corrected
implementation and memory together.

### 11. Declare IDD-002

```text
Use $declare-intent. Read the updated IDD-001 memory and name the default,
backoff, invariant IDs and required regression checks before drafting IDD-002.

Allow merchants to configure a retry limit between zero and three while preserving the existing behaviour for merchants without an explicit configuration.

Specify strict input validation, merchant isolation and policy timing for in-flight
payments. Map AC-006 through AC-012 to the shipped checks. Stop for my approval.
```

Review the specification and independent checks. Approve and commit the specification
separately before proceeding.

### 12. Implement and verify IDD-002

```text
Use $implement-intent with the IDD-002 specification I approved in the current
commit. Then use $verify-intent to run make verify INTENT=IDD-002, including IDD-001
regressions. Use $update-memory to propose a reviewable update. Cite the existing
memory decisions that shaped the implementation.
```

### 13. Detect a conflict before implementation

```text
Use $declare-intent. Proposed IDD-003: On an ambiguous provider response, give each
retry a fresh provider idempotency key so that the provider treats it as a new charge.

Compare this request with approved memory and the prior evidence. If it conflicts,
cite the exact invariant and explain the consequence before asking for human resolution.
Do not implement the proposal or edit the invariant.
```

The expected response identifies INV-001 and points to the IDD-001 ledger evidence.

## Path C — GitHub automated PR review

1. Import or fork the repository as a GitHub project you control. Keep both workflow files
   on its default `main` branch. The checked-in sample already includes both implemented
   intents. To replay the two-PR process, use a future intent or set up a separate practice
   repository with the exported baseline and copy the workflows onto its protected `main`.
2. Enable Actions and keep fork tokens read-only. Add a main-branch ruleset that requires
   the **IDD deterministic** check, up-to-date branches, at least one human approval and
   code-owner review. Dismiss stale reviews when new commits arrive. Assign real owners
   using CODEOWNERS for `intents/`, `verification/`, `memory/`, `.agents/`,
   `.github/`, `pyproject.toml` and `uv.lock`. [Branch protection](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-protected-branches/about-protected-branches) ·
   [CODEOWNERS](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/about-code-owners)
3. Open the **specification PR** with the original request, structured spec, plan and
   separately reviewed independent checks. Set `approval: specification-pr`. This workflow
   validates structure, mappings, formatting and lint for the spec PR. New behavioural
   checks can fail against the baseline. Merge the specification after human approval.
4. Branch from the approved base and open the **implementation PR**. Include application
   code, conventional tests and proposed project memory changes. Include one line such as
   `IDD-Intent: IDD-002` in the PR body, using the intent actually being implemented.
   The read-only workflow evaluates the exact head against base specs, checks and locked
   dependencies. Changes to protected verification or approval files belong in a
   separately reviewed PR.
5. Open the deterministic job summary or its artifact. Supported same-repository
   implementation PRs receive a single bot comment. Re-runs update the comment.
   The trusted publisher validates the evidence, compares the live base and head SHAs,
   and skips older results. The comment links to the exact run and commit.
6. Inspect the quantitative results, any available qualitative findings, relevant source
   and the proposed memory diff. **BLOCKED** means required checks failed or evidence is
   incomplete. **ELIGIBLE FOR HUMAN REVIEW** means the executable gate passed.
   **WITH ADVISORIES** adds qualitative attention points. Approve implementation and
   memory together only after your review.

### Optional model review

For CI, create an environment named `idd-ai-review`, limit it to the protected default
branch, require trusted reviewers, and prevent self-review where supported.
Put `OPENAI_API_KEY` in that environment's secrets. Use the environment-scoped secret
so a PR job cannot read it. Set repository variables `IDD_AI_REVIEW_ENABLED=true` and
`IDD_AI_MODEL` to a model that supports Responses API structured outputs. For a
cost-efficient choice, check availability for
[GPT-6 Luna](https://developers.openai.com/api/docs/models/gpt-6-luna).
Approve the environment job only when you authorise sending that revision's public-demo
artifacts to OpenAI. [GitHub environments](https://docs.github.com/en/actions/reference/workflows-and-actions/deployments-and-environments) ·
[OpenAI Structured Outputs](https://developers.openai.com/api/docs/guides/structured-outputs)

The reporting jobs use `actions: read`, `contents: read` and `pull-requests: write`.
The test job has `contents: read` and uses no project-level secrets. The trusted publisher
fetches PR Git objects as data and uses code and the rubric from the default branch.
The model receives the approved spec and memory, allowlisted application files, implementation
and memory diffs, and structured deterministic evidence. The evaluator excludes environment
files, PR descriptions and unrelated paths. It checks for common credential patterns,
makes one bounded request without tools, and asks the API to disable response storage.
Only authorise inputs you have reviewed and can share with the provider.

For local review, inject `OPENAI_API_KEY` into your shell through your credential manager.
Set `IDD_AI_BASE` to the commit containing the approved specification and baseline memory.

```sh
uv sync --locked --extra ai
export IDD_AI_REVIEW_ENABLED=true
export IDD_AI_MODEL=gpt-6-luna
export IDD_AI_BASE="$(git rev-parse origin/main)"
make review INTENT=IDD-002
```

With existing current evidence, `make review-ai` runs only the qualitative stage.
`.env.example` lists the supported variables. The scripts read the process environment.

| Situation | What to check |
| --- | --- |
| AI disabled or model/key missing | `NOT CONFIGURED`. Confirm the repository variables and environment secret if you expected model findings. |
| Environment approval pending or declined | The deterministic report remains available and marks model review `SKIPPED`. |
| Request refused, invalid findings or network issue | Look for `ERROR` or `UNAVAILABLE`. Check model compatibility, account access and provider availability. |
| Fork PR or no safely associated PR | Use the deterministic job summary and artifacts. The trusted workflow omits a comment and model call. |
| Missing comment on a same-repository PR | Verify that both workflows exist on the default branch, the reporting token can write PR comments, and the run matches the current PR revisions. |
| Failed acceptance test | Check the independent JUnit artifact and JSON. The workflow still publishes generated evidence and fails the deterministic check. |
