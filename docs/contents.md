# Documentation contents

[Documentation contents](contents.md) is the index for pokie's documentation
set.

## Product definition and delivery

- [Terms of reference](terms-of-reference.md) defines users, goals,
  non-goals, assumptions, and success evidence.
- [Context](context.md) defines domain vocabulary and evidence statuses.
- [Technical design](pokie-design.md) specifies the ratified language,
  compiler, execution semantics, and verification decisions.
- [Design contracts](design-contracts.md) supplies canonical IR, adapter, CLI,
  example, pipeline, and decision-index artefacts.
- [Roadmap](roadmap.md) sequences GIST delivery slices and decision gates.
- [Representative job corpus](job-corpus.md) lists the jobs, Phase 1
  findings, and how the corpus feeds later tasks.
- [Decision register](decision-register.md) assigns owners, evidence tasks,
  deadlines, and gates for open questions Q1–Q8.

## Accepted decision records

- [ADR 0001: Lower pokie through Python ASTs](adrs/adr-0001-lower-pokie-through-python-asts.md)
  records the initial compiler/execution direction and alternatives.
- [ADR 0002: Preserve one program scope and ordered lifecycle](adrs/adr-0002-preserve-one-program-scope-and-ordered-lifecycle.md)
  records persistent scope, binding commit, and control/finalization policy.
- [ADR 0005: Give the record reader sole ownership of input](adrs/adr-0005-give-the-record-reader-sole-ownership-of-input.md)
  records input ownership, fields, standard-input guarding, and the v1 Q3 scope.

## Proposed decision records

- [ADR 0003: Resolve adapters through an explicit registry](adrs/adr-0003-resolve-adapters-through-an-explicit-registry.md)
  records registry resolution and explicit rejection outcomes.
- [ADR 0004: Define the job corpus schema and reference oracle](adrs/adr-0004-define-the-job-corpus-schema-and-reference-oracle.md)
  records the corpus schema, strict loading, reference oracle, and divergence
  policy.

## Project guides

- [Repository layout](repository-layout.md) describes current paths and
  separates the scaffold from proposed compiler components.
- [User guide](users-guide.md) explains how to use the generated project and
  its public build and test commands.
- [Developer guide](developers-guide.md) explains the contributor workflow and
  points maintainers to script automation standards.
- [Documentation style guide](documentation-style-guide.md) defines the
  spelling, structure, Markdown, Architecture Decision Record (ADR), Request
  for Comments (RFC), and roadmap conventions used by this documentation set.

## Engineering practice

- [Complexity antipatterns and refactoring strategies](complexity-antipatterns-and-refactoring-strategies.md)
  explains cognitive complexity, the bumpy-road antipattern, and refactoring
  approaches for maintainable code.
- [Local validation of GitHub Actions with act and pytest](local-validation-of-github-actions-with-act-and-pytest.md)
  explains how to validate workflow behaviour locally before relying on remote
  Continuous Integration (CI) runs.
- [Scripting standards](scripting-standards.md) explains the preferred Python
  scripting stack, command execution patterns, and test expectations for helper
  scripts.
- Executable plans
  - [Establish the representative job corpus and decision register](execplans/1-1-1-establish-the-representative-job-corpus-and-decision-register.md)
    records the plan for the executable job corpus, reference outcomes,
    alternative implementations, and the decision register.
  - [Ratify the compiler and execution proposals against the corpus](execplans/1-1-2-ratify-compiler-and-execution-proposals.md)
    records the plan for contract ratification, owner verdicts, and decision
    index synchronization.
