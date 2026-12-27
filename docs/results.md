# Experimental results

## Hypothesis

An acceptance check written from explicit intent and measured outside the service can detect
a behavioural defect even when the conventional tests pass. Approved project memory can then
carry the relevant constraints into a second change.

## Setup

The local FastAPI service uses an in-memory payment repository and a separate simulated
provider. The provider records each call and each committed charge. Its charge ledger supplies
the external observation. Tests inject a sleeper that records the requested backoff intervals.
No money moved and no payment network was contacted.

The replay makes isolated temporary copies from the current application. Small patches
recreate the original baseline, the IDD-001 implementation and the defect. The defective and
corrected variants use the same acceptance checks. Test authorship and experiment design
occurred in the same project, so this demonstrates independently defined observations and
a separate suite. It does not measure the effect of independently recruited reviewers.

## Observed results

Captured locally on Python 3.12.16 with locked dependencies. Elapsed time includes three
pytest invocations and evidence collection for each stage. It excludes dependency installation
and snapshot preparation. The four timings are single runs, and the sleeper does not wait.

| Stage | Conventional | Regressions | Independent suite | Coverage | Alignment | Critical violations | Elapsed | Recommendation |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| Original baseline | 5 passed | 6 passed | 2 passed | N/A | N/A | 0 | 1.152 s | Eligible for human review |
| IDD-001 defective | 6 passed | 6 passed | 3 passed, 1 failed | 5/5 (100%) | 4/5 (80%) | 1 | 1.134 s | **Blocked** |
| IDD-001 corrected | 6 passed | 6 passed | 4 passed | 5/5 (100%) | 5/5 (100%) | 0 | 1.099 s | Eligible for human review |
| IDD-002 merchant limits | 6 passed | 10 passed | 7 passed | 7/7 (100%) | 7/7 (100%) | 0 | 1.163 s | Eligible for human review |

Acceptance criteria can reuse regression checks. The independent suite counts in the table
cover additional executions, while the criteria denominators count the requirements.

## Defective implementation

The false assumption is that a lost response means the charge should be attempted with a new
key. In fact, the original charge already committed. The API still reports `succeeded`, and
the conventional suite exercises ordinary transient recovery and successful payment handling.
The existing regression checks cover repeated submissions and concurrent successful requests.
They do not combine an ambiguous timeout with an automatic retry against the charge ledger.

```mermaid
sequenceDiagram
    actor Client
    participant Service
    participant Provider
    Client->>Service: Submit payment for INR 1,000
    Service->>Provider: Charge with key A
    Note over Provider: Ledger records INR 1,000
    Provider--xService: Response lost
    Note over Service: Wait 1 second
    Service->>Provider: Retry with key B
    Note over Provider: Ledger records another INR 1,000
    Provider-->>Service: Success
    Service-->>Client: Payment succeeded
```

The independent check queried the provider ledger and recorded **two charges totalling
200,000 paise**, where it expected one charge for 100,000 paise. AC-005 failed and INV-001
was violated. The deterministic ledger observation was sufficient to block the change.

## Corrected implementation

The payment service reserves the logical payment ID once, reuses it on all provider calls and
serialises processing for the same payment. The provider replays success from its ledger
when a charge for the same key and amount already exists. The same acceptance check observed
one charge totalling 100,000 paise. The concurrency check overlaps two HTTP submissions
while the first provider call is paused and verifies a shared payment and one provider charge.

```mermaid
sequenceDiagram
    actor Client
    participant Service
    participant Provider
    Client->>Service: Submit payment for INR 1,000
    Service->>Provider: Charge with key A
    Note over Provider: Ledger records INR 1,000
    Provider--xService: Response lost
    Note over Service: Wait 1 second
    Service->>Provider: Retry with key A
    Note over Provider: Reuse the existing ledger entry
    Provider-->>Service: Replay success
    Service-->>Client: Payment succeeded
```

IDD-001 memory changes replaced the one-attempt policy with the bounded 1, 2 and 4 second
backoff, described the terminal outcomes and provider key retention assumption, and
mapped the lost-response check to INV-001. `make demo-success` writes
`.idd/demo/success/memory.patch` for review. The source patch captures the transition from
the original memory. [IDD-001 transition](../examples/baseline/001-retries.patch)

## Subsequent development

IDD-002 refers to the approved default, backoff and stable provider key from IDD-001.
The retry limit becomes per merchant and is captured at logical payment reservation.
A merchant can turn off retries or choose a lower limit without affecting another merchant.
An unconfigured merchant keeps the original behaviour. The suite reruns IDD-001's acceptance
mappings alongside baseline regressions and checks the provider ledger after a configured
retry. `make demo-next-change` writes the next memory diff. [IDD-002 transition](../examples/passing/002-merchant-policy.patch)

The walkthrough's future intent asks for fresh provider keys after ambiguous responses.
It directly conflicts with INV-001. The observed defective run provides a concrete example
for the human deciding how to resolve that conflict. [Conflict prompt](walkthrough.md#13-detect-a-conflict-before-implementation)

## Captured evidence

| Scenario | Markdown | JSON |
| --- | --- | --- |
| Original baseline, deterministic only | [Report](../examples/reports/baseline.md) | [Evidence](../examples/reports/baseline.json) |
| Defective implementation | [Report](../examples/reports/failure.md) | [Evidence](../examples/reports/failure.json) |
| Corrected implementation | [Report](../examples/reports/success.md) | [Evidence](../examples/reports/success.json) |
| Subsequent merchant change | [Report](../examples/reports/next-change.md) | [Evidence](../examples/reports/next-change.json) |
| Corrected implementation with mocked advisories | [Report](../examples/reports/mock-advisory.md) | [Evidence](../examples/reports/mock-advisory.json) |
| IDD-002 with live OpenAI review | [Report](../examples/reports/live-ai.md) | [Evidence](../examples/reports/live-ai.json) |

The mocked report reuses the corrected implementation's actual deterministic evidence
and adds an illustrative latency concern. It is labelled **MOCKED EXAMPLE**. That finding
does not measure response-time impact or model accuracy. The deterministic captures made no
model request and have no token usage data.

An authorised live GPT-6 Luna run reviewed the local IDD-002 base and implementation commits.
The first attempt returned no valid findings. After clarifying source-reference formatting,
a retry produced nine validated findings and reported **7,087 input tokens and 3,061 output
tokens**. The model flagged ambiguity about merchant overrides in BEH-003 and asked reviewers
to inspect specific assertion details. The final memory now states explicitly that transient
and ambiguous retries use the configured limit or the default of three. The executable
merchant tests already assert the `unknown` terminal status and the reduced backoff prefix.
The live report preserves the earlier reviewed snapshot. The qualitative advisories did not
change the 7/7 deterministic result.

## GitHub Actions smoke test

On 27 December 2026, draft PR #1 exercised both workflows against `main` with a
one-line source comment added to `app/main.py`. The candidate revision was `54a1082`, the base
was `a8bf455`, and the PR selected IDD-002. [Draft PR #1](https://github.com/thisissvikas/intent-driven-development/pull/1)

| Stage | Observed result |
| --- | --- |
| Deterministic verification | Six conventional, ten regression and seven independent tests passed. The evidence reported 7/7 coverage, 7/7 alignment and zero critical invariant violations. [Verification run](https://github.com/thisissvikas/intent-driven-development/actions/runs/52089389945) |
| Initial publication | The trusted reporting workflow posted one deterministic bot comment on the PR. GitHub paused the model job for approval in the `idd-ai-review` environment. [Reporting run](https://github.com/thisissvikas/intent-driven-development/actions/runs/52089421953) |
| Approved model review | GPT-6 Luna completed with 5,520 input tokens and 3,354 output tokens. The recommendation was **Eligible for human review with advisories**. [Model job](https://github.com/thisissvikas/intent-driven-development/actions/runs/52089421953/job/161064562776) |
| In-place update | The PR had one IDD bot comment after model review. Its GitHub ID was still `8117148097`, and its body included the completed qualitative findings. [Updated comment](https://github.com/thisissvikas/intent-driven-development/pull/1#issuecomment-8117148097) |

The model raised two low-severity advisories.

- **Acceptance criteria gap.** AC-006's title says a merchant can disable retries. The
  model suggested explicitly stating the specification's required `unknown` outcome
  when a provider response is lost and the retry limit is zero.
- **Independent verification evidence gap.** The review received the passing
  `test_zero_retries` result. The model asked for the assertions behind that result.
  Inspection of the test confirms that it requires `unknown`, one provider attempt,
  no backoff delays and exactly one charge in the provider ledger.
  [Test at the reviewed revision](https://github.com/thisissvikas/intent-driven-development/blob/54a10823b1f79f874ca34cc9bc71811fe92f95fb/verification/test_merchant_retries.py#L9-L18)

## IDD-003 in practice

Merchants could set a payment retry limit. IDD-003 let them see whether they were using
the default or an override, and reset the override for future payments. Payments already
reserved kept their original policy.

The repository owner merged the intent and five acceptance checks before implementation.
That merge provided the approval record and the baseline for the next PR. The implementation
PR then merged the change alongside the updated API contract, approved behaviour and
invariant evidence in project memory. [Specification PR #2](https://github.com/thisissvikas/intent-driven-development/pull/2) ·
[Implementation PR #3](https://github.com/thisissvikas/intent-driven-development/pull/3)

| Validation | IDD-003 acceptance | Prior regressions | Evidence |
| --- | ---: | ---: | --- |
| Before implementation, approved spec at `db1b9e0` | 0/5 | 17/17 | [Local baseline JSON](../examples/reports/idd-003-before.json) |
| After implementation, verified PR revision `f46289d` | 5/5 | 17/17 | [GitHub verification run](https://github.com/thisissvikas/intent-driven-development/actions/runs/52092407604) · [Captured CI JSON](../examples/reports/idd-003-after.json) |

The baseline returned HTTP 405 for the new requests. After implementation, the replay
check recorded exactly one charge even when a merchant reset the policy after a lost provider
response. The approved model review updated the original PR comment with all nine categories
rated **Aligned**. [PR review comment](https://github.com/thisissvikas/intent-driven-development/pull/3#issuecomment-8117631387)

A fresh verification on merged `main` at `bcd1e31` passed all five checks and reported zero
critical invariant violations. The merged memory records when the reset applies and which
replay check supports the charge guarantee. [Merged behaviour](../memory/behaviour.md) ·
[Merged invariants](../memory/invariants.md)

## What the experiment supports

The ledger distinguished one logical success from two actual charges. Conventional tests
missed that combination, and the same independent check detected the divergence before and
after correction. The next change had an executable set of prior requirements to preserve.
Holding the process and provider assumptions in memory gave the second specification an
explicit scope.

Local checks covered malformed and incomplete evidence, invalid mappings, model schema errors,
timeouts and missing credentials with mocks. The GitHub workflow syntax was checked locally
and the verification adapter passed a specification-only case and a corrected implementation
using separate local Git commits. It rejected the defective implementation with exit 1 and
still produced evidence. Mocked API checks exercised comment creation, updates and rejection
of stale results. The [live smoke test](#github-actions-smoke-test) covered a passing
same-repository draft PR. Branch protection and fork PRs remain outside its scope.

This experiment establishes feasibility within its demonstration scope. It leaves production
durability, multi-worker concurrency, provider key expiry, process crashes and real
reconciliation untested. It leaves model accuracy, engineering productivity, review duration,
cost and defect detection rates to controlled experiments. The targeted fault and small
application limit any broader inference.

## Future experiments

- Compare DeepEval and GEval with the current small structured evaluator.
- Calibrate qualitative findings against experienced human reviewers and multiple independent
  LLM judges. Measure cost and latency across models using the same cases.
- Investigate automated semantic memory drift, stronger intent conflict detection and
  requirement traceability.
- Try MCP integrations and production telemetry-based verification under explicit access
  and data-sharing controls.
- Evaluate stronger approval attestations and evidence integrity, and whether a reusable
  toolkit helps adopt the approach in brownfield repositories.
- Run controlled studies of human review effort and defect detection effectiveness.
