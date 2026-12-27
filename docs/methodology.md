# Methodology

AI agents make it easier to generate, review and understand code. If both a change and its
test suite inherit an incorrect interpretation, a later agent can faithfully describe that
incorrect behaviour and preserve it in another change. The verification bottleneck is the
work of establishing that an observed result satisfies the original human intent and preserves
approved guarantees. [Original article](https://medium.com/@thisissvikas/we-abstracted-writing-code-what-about-the-rest-of-software-engineering-5a6c407e556c)

## Components

```mermaid
flowchart TD
    H["Human request"] --> S["Structured intent"]
    M["Approved project memory"] --> S
    S --> A["Agent implementation"]
    S --> T["Independently reviewed checks"]
    M --> T
    A --> O["Observed API and provider behaviour"]
    T --> E["Verification evidence"]
    O --> E
    E --> P["PR report"]
    P --> U["Reviewed memory update"]
    U --> M
```

Project memory records the expected behaviour under a documented scope. It is a small,
version-controlled record of the request flow, API contracts and architectural assumptions
in [system memory](../memory/system.md), intended [behaviour](../memory/behaviour.md) and
critical [invariants](../memory/invariants.md). Stable IDs let specifications, checks and
reviewers refer to the same guarantees. Source code, runtime observations and tests provide
evidence of what happened. A code summary can help locate a discrepancy. Establishing the
correct outcome requires the approved requirement.

## Approval and delivery

```mermaid
flowchart TD
    M["Understand current memory"] --> D["Declare human intent"]
    D --> S["Draft specification and plan"]
    S --> A{"Human approves spec and checks"}
    A -->|Revise| S
    A -->|Approve| I["Agent implements"]
    I --> V["Run independent checks"]
    V --> E["Evaluate and publish evidence"]
    E --> R{"Human reviews code and proposed memory"}
    R -->|Request correction| I
    R -->|Approve| B["Merge implementation and memory"]
    B --> M
```

A specification records the original request, assumptions, acceptance criteria,
existing guarantees, implementation outline and verification plan. The first PR approves
that reference and may introduce checks for behaviour the baseline does not yet have.
The second PR implements the change. Its report uses the approved base specification,
and humans review the implementation and memory together.

Local example approval is labelled as part of a replay. On GitHub, the base commit is
the technical reference. Required reviews, CODEOWNERS and protected branches determine
whether that commit actually represents a human decision. The project does not maintain
a separate approval database.

The repository's four [Agent Skills](../.agents/skills) give Codex repeatable instructions
for declaration, implementation, independent verification and proposing memory changes.
The approved IDD-001 memory records the default three retries, the backoff sequence and
the provider key guarantee. IDD-002 uses those records to define policy overrides and
reuses the first intent's checks as regressions.

## Evidence and scoring

```mermaid
flowchart LR
    Base["Approved base spec and checks"] --> Runner["Read-only PR workflow"]
    Head["Proposed app, tests and memory"] --> Runner
    Runner --> Gate["Required deterministic status"]
    Runner --> Evidence["JUnit, JSON and Markdown"]
    Evidence --> Publish["Trusted publisher validates and reconstructs report"]
    Base --> Publish
    Publish --> PR["Single revision-bound PR comment"]
    Env["Protected model environment"] --> Model["Optional rubric-based review"]
    Publish --> Model
    Model --> PR
```

Conventional tests give implementers fast feedback. Independent checks begin from the
approved outcomes and use the API and provider ledger. A separate directory is a
convenience. Independence requires checks designed or reviewed separately, access to
the approved definitions and human review of changes to them.

Each criterion has a required scenario set. It passes only when all mapped scenarios pass.
A missing mapped test gives `NOT_VERIFIED`. Skipped checks or incomplete execution give
`INCONCLUSIVE`. A conclusively failed scenario makes a fully evaluated criterion `FAILED`.
Coverage is conclusive criteria divided by total criteria. Alignment is passed criteria
divided by total criteria. Zero criteria yields N/A. A skipped or failed required check
blocks the recommendation regardless of the percentage. For IDD-001's defect, all five
criteria were evaluated, four passed and INV-001 was violated.

The qualitative evaluator uses the same [rubric](../verification/evaluation_rubric.md)
as the local verification skill. It considers the rationale, risk, memory and verification
gaps and cites supplied artifacts where possible. Its categorical findings are advisory.
Deterministic eligibility still requires source review where relevant and human approval.

The trusted publisher reads bounded data from the approved and proposed revisions,
recomputes the score from validated execution records and checks the live PR revision
before writing. The unprivileged job runs candidate code, so the resulting artifact
by itself does not attest to test integrity. Review gates and protected verification code
remain necessary. The model receives scoped public-demo files and evidence only after
configuration and approval. A rubric, schema and input limits reduce exposure to
untrusted instructions in submitted artifacts. Model claims still require review.

## Relationship to established practices

The demonstration combines established practices around approval, verification and
repository knowledge. It presents one concrete development workflow for AI-assisted changes.

| Practice | Overlap and emphasis |
| --- | --- |
| Test-Driven Development | Write a failing test and let it guide design. An IDD implementation can use that loop, with separate approval and independently reviewed behavioural checks. [Martin Fowler](https://martinfowler.com/bliki/TestDrivenDevelopment.html) |
| Behaviour-Driven Development | Describe business outcomes through concrete examples and shared language. IDD uses that technique for observable acceptance scenarios. [Dan North](https://dannorth.net/introducing-bdd/) |
| Spec-Driven Development | Specify behaviour before generation. The IDD example also reuses the approved spec as a review reference and feeds validated outcomes into the next cycle. [GitHub Spec Kit](https://github.com/github/spec-kit) |
| GitHub Spec Kit | Offers workflows and tooling for moving from specification through planning and implementation. An IDD-style evidence policy can complement those stages. [Project repository](https://github.com/github/spec-kit) |
| OpenSpec | Maintains project specs and change artifacts for coding assistants. Its proposal and archive workflow overlaps with IDD's specification and memory lifecycle. [Project repository](https://github.com/Fission-AI/OpenSpec) |
| Harness engineering | Uses repository knowledge, constraints and feedback to help agents work reliably. This reference applies those ideas to human-approved behavioural evidence and review. [OpenAI](https://openai.com/index/harness-engineering/) |

The experiment covers a small simulated service and a deliberately chosen defect. Scores
measure specified scenarios. They leave untested behaviours and incorrect requirements
for people to discover. [Results and limits](results.md)
