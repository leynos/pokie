# Architectural decision record (ADR) 0004: Define the job corpus schema and reference oracle

## Status

Proposed. OBS-01 and OBS-02 remain for task 1.1.2 to resolve.

## Date

2026-10-15.

## Context and problem statement

Roadmap task 1.1.1 must demonstrate filtering, capture validation, and
aggregation jobs before a pokie interpreter exists. Without executable
evidence, expected outcomes and proposed language semantics cannot be checked.
A corpus also needs a machine-readable schema, a reference oracle that models
the proposed semantics independently of any future implementation, and a way to
record where an alternative in another language legitimately differs.

## Decision drivers

- Outcomes must be specified as exact observable bytes, status, and failure
  category, not prose that can drift from tests.
- The reference oracle must not depend on the future pokie implementation it
  checks.
- Alternatives in awk and shell must be runnable under POSIX-compatible tools
  and must declare any inherent divergence so stale claims fail.
- The schema must reject unknown keys and malformed evidence rather than
  silently ignoring part of a case.
- Corpus evidence and decision ownership must be inspectable in versioned
  Markdown documents.

## Requirements

### Functional requirements

- Represent filtering, capture-validation, and aggregation jobs with inputs,
  expected outcomes, goals, contracts, questions, alternatives, and
  observations.
- Support multiple cases per job, including empty input, unterminated final
  lines, standard input, multiple files, and input failures.
- Support a pure-Python reference oracle plus executable awk and shell
  alternatives.

### Technical requirements

- Store job manifests in TOML with `schema = 1`, strict key validation, and
  exact byte encodings via `text` or `hex`.
- Run each implementation through one `ProgramRunner` port with explicit
  environment allowlists and no shell interpretation of command arguments.
- Compare outputs exactly or as sorted lines where POSIX equivalence requires
  it, and classify declared divergences and stale claims.

## Options considered

### Option A: Executable Markdown corpus

Embed programs and expected outputs in Markdown files and execute fenced blocks
directly. This is readable but makes exact bytes, schema validation, and
machine-readable metadata fragile, and it couples documentation rendering to
test execution.

### Option B: TOML corpus with a reference oracle and declared divergences

Use one TOML manifest per job, a pure-Python oracle, executable alternatives,
and declared divergences, with a separate findings document and decision
register. This is the chosen option.

### Option C: YAML corpus

YAML supports nested metadata but introduces parser and typing ambiguity around
multiline byte strings and exact newlines. TOML is already available through
the Python standard library and gives unambiguous inline tables and strings.

### Option D: Gherkin-only examples

Behavioural scenarios in Gherkin express intent well but cannot hold exact
byte-level input, output, failure category, and alternative metadata without
turning into an unstructured data dump.

| Topic                | Markdown | TOML + oracle | YAML | Gherkin-only |
| -------------------- | -------- | ------------- | ---- | ------------ |
| Exact byte encoding  | Weak     | Strong        | Fair | Weak         |
| Strict schema checks | Weak     | Strong        | Fair | Weak         |
| Executable evidence  | Fair     | Strong        | Fair | Weak         |
| Readability          | Strong   | Good          | Good | Strong       |

Table 1: Comparison of corpus formats.

## Decision outcome / proposed direction

Choose option B. Each job lives under `tests/job_corpus/jobs/<job-id>/` with
`job.toml`, `program.pokie`, `reference.py`, and executable alternatives.
`job.toml` uses `schema = 1`; the loader rejects unknown keys and missing
required keys with the corpus-relative path and dotted TOML key. Any
incompatible schema change bumps the version rather than silently widening
version 1.

The reference oracle models proposed pokie semantics in pure Python and is
tested against every case's exact expected outcome. Executable alternatives
must agree with the oracle or declare a divergence with a reason and the
alternative outcome they expect (`stdout` or `hex`, and `exit_status`); a
declaration whose case now agrees is stale and fails, and a timeout, crash, or
unrelated output fails as an unexpected difference. The decision register and
Phase 1 findings live in `docs/decision-register.md` and `docs/job-corpus.md`.

## Consequences

- Reference scripts are maintained code and must be kept free of dependencies
  outside the Python standard library.
- Awk and shell alternatives follow POSIX portability discipline and are
  checked under both GNU Awk and mawk.
- Reference scripts demonstrate proposed semantics rather than user effort;
  they are not evidence of usability or performance.
- The corpus schema is the evidence contract for later roadmap tasks.

## Outstanding decisions

- OBS-01 and OBS-02 in `docs/job-corpus.md` require task 1.1.2 to settle
  line-ending normalization and decoding granularity before this ADR can be
  accepted.
