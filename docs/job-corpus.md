# Representative job corpus

The representative job corpus specifies filtering, capture-validation, and
aggregation jobs before any interpreter exists. It is evidence for the proposed
language, not a claim that pokie can run these jobs yet. Every job has
`evidence_status = "Assumption"` until later roadmap tasks and the project
owner ratify the relevant contracts.

The corpus lives under `tests/job_corpus/jobs/`. Each job directory contains a
`job.toml` manifest, a proposed `program.pokie` source, a pure-Python
`reference.py` oracle, and whichever executable alternatives the job declares
(for example `alternative.awk` or `alternative.sh`). The manifest is the single
source of truth for inputs, expected outcomes, tags, alternatives, declared
divergences, and observations. The schema and rationale are recorded in
[ADR 0004](adrs/adr-0004-define-the-job-corpus-schema-and-reference-oracle.md).

## How to read a job

- `job.toml` records the job identifier, category, goals, decisions, contracts,
  provenance, alternatives, cases, and observations. Each case names its
  inputs, operands, tags, expected standard output, exit status, failure
  category, and earliest roadmap task. Expected outputs are exact byte strings,
  including ordinary Python escapes for missing newlines and invalid UTF-8
  bytes.
- `program.pokie` is the proposed pokie program for the job. It is
  non-executable: no pokie interpreter exists in this checkout.
- `reference.py` is the reference oracle. It models the proposed semantics in
  pure Python and does not use the language implementation it checks.
- `alternative.awk` and `alternative.sh` are independent alternatives. A
  declared divergence records why an alternative cannot match the oracle on a
  particular case and the outcome it expects instead (`stdout` or `hex`, and
  `exit_status`); the tests fail if the declaration becomes stale or the run
  does not produce that declared alternative outcome.
- Observations are contract tensions found while specifying the job. An
  ambiguity, ergonomic smell, or host divergence is recorded with its affected
  contracts and open questions. A contradiction flips the Phase 1 verdict to
  `revise-contracts`.
- A job added to probe a contract rather than represent the user baseline names
  `contract probe` in `provenance`.

## Jobs

| Job                          | Category           | Cases | Evidence                                                                  |
| ---------------------------- | ------------------ | ----- | ------------------------------------------------------------------------- |
| `filter-error-lines`         | filtering          | 4     | [directory](../tests/job_corpus/jobs/filter-error-lines/job.toml)         |
| `filter-server-errors`       | filtering          | 1     | [directory](../tests/job_corpus/jobs/filter-server-errors/job.toml)       |
| `filter-missing-email`       | filtering          | 2     | [directory](../tests/job_corpus/jobs/filter-missing-email/job.toml)       |
| `filter-first-timeouts`      | filtering          | 2     | [directory](../tests/job_corpus/jobs/filter-first-timeouts/job.toml)      |
| `filter-skip-comments`       | filtering          | 1     | [directory](../tests/job_corpus/jobs/filter-skip-comments/job.toml)       |
| `filter-complete-rows`       | filtering          | 4     | [directory](../tests/job_corpus/jobs/filter-complete-rows/job.toml)       |
| `validate-user-records`      | capture-validation | 2     | [directory](../tests/job_corpus/jobs/validate-user-records/job.toml)      |
| `validate-request-ids`       | capture-validation | 1     | [directory](../tests/job_corpus/jobs/validate-request-ids/job.toml)       |
| `validate-optional-unit`     | capture-validation | 3     | [directory](../tests/job_corpus/jobs/validate-optional-unit/job.toml)     |
| `validate-last-good-uid`     | capture-validation | 2     | [directory](../tests/job_corpus/jobs/validate-last-good-uid/job.toml)     |
| `aggregate-status-counts`    | aggregation        | 3     | [directory](../tests/job_corpus/jobs/aggregate-status-counts/job.toml)    |
| `aggregate-endpoint-latency` | aggregation        | 2     | [directory](../tests/job_corpus/jobs/aggregate-endpoint-latency/job.toml) |
| `aggregate-port-changes`     | aggregation        | 3     | [directory](../tests/job_corpus/jobs/aggregate-port-changes/job.toml)     |
| `aggregate-csv-by-header`    | aggregation        | 7     | [directory](../tests/job_corpus/jobs/aggregate-csv-by-header/job.toml)    |

Table 1: The fourteen corpus jobs and their case counts.

## Phase 1 findings

The corpus records twelve observations. None of them contradicts a proposed
contract, so the Phase 1 audit verdict is `proceed`.

| ID     | Classification  | Contracts                           | Questions | Recommendation                                                                                         |
| ------ | --------------- | ----------------------------------- | --------- | ------------------------------------------------------------------------------------------------------ |
| OBS-01 | ambiguity       | DES-4.1                             | Q5        | Decide whether a lone carriage return or U+2028 ends a record before ratifying line-ending rules.      |
| OBS-02 | ambiguity       | DES-4.1, DES-9                      | Q5        | Fix decoding granularity; the expected outcome assumes per-record decoding before an input failure.    |
| OBS-03 | ambiguity       | DES-3.2                             | Q6        | Defer the `$9.isascii()` lexical rule as LEX-1 to task 1.2.1; 1.1.2 fixtures use `($9).isascii()`.     |
| OBS-04 | ergonomic smell | DC-3                                | Q4, Q6    | Decide whether expression predicates can reuse adapters instead of rebuilding `digits` by hand.        |
| OBS-05 | ergonomic smell | DC-3                                | Q6        | Document that `int` accepts non-ASCII digits, digit separators, signs, and surrounding whitespace.     |
| OBS-06 | ergonomic smell | DES-5                               | Q5, Q6    | Decide how to distinguish a missing optional unit from an empty one; `\w+` cannot match an empty unit. |
| OBS-07 | ergonomic smell | DES-4.1                             | Q3        | Decide whether structured input is needed where a literal separator misreads quoted CSV fields.        |
| OBS-08 | host divergence | DES-5, ADR-0002                     | Q5        | Implement the binding transaction explicitly rather than relying on Python's native `match`.           |
| OBS-09 | ergonomic smell | DC-3                                | Q6        | Keep the `math.isfinite` requirement explicit; `float` accepts `nan` and `inf`.                        |
| OBS-10 | ambiguity       | CONTROL-2, CONTROL-5                | Q5        | Apply CONTROL-2: `next` runs the enclosing `finally` and leaves only the current record.               |
| OBS-11 | ambiguity       | BIND-1, BIND-2, BIND-7              | Q5        | Apply BIND-2: a helper called from a guard reads committed program state.                              |
| OBS-12 | ergonomic smell | INPUT-1, INPUT-5, INPUT-7, INPUT-10 | Q3        | Apply INPUT-5 and INPUT-10: own standard input and expose `FNR` for per-file headers.                  |

Table 2: Phase 1 observations and their proposed handling.

- **OBS-01 (resolved by INPUT-2, ADR 0005):** after decoding, records split on
  U+000A only, a CR before LF or at the end of an unterminated final record is
  removed, and other separators are content. Corpus inputs avoid lone carriage
  returns and U+2028; the contract now states their treatment as content.
- **OBS-02 (resolved by INPUT-3, ADR 0005):** each operand uses a stateful
  incremental strict decoder, so complete records before a decode error are
  delivered with their output before the failure names the operand, line, and
  `NR + 1`.
- **OBS-03 (deferred as LEX-1 to task 1.2.1):** `$9.isascii()` is lexically
  ambiguous. One proposed scanner rule reads `$` as the longest run of ASCII
  digits and lets a following `.` begin attribute access, but no lexical rule
  is ratified here; the 1.1.2 parser fixtures write `($9).isascii()` with
  explicit parentheses and do not settle it.
- **OBS-04, OBS-05, and OBS-09** remain ergonomic smells informing open Q4 and
  Q6: OBS-04 informs Q4 and Q6, while OBS-05 and OBS-09 inform Q6.
- **OBS-06 (routed to Q6, task 4.1.x):** distinguishing a missing optional unit
  from an empty one remains an open adapter-catalogue question; Q5's ratified
  lifecycle contract does not decide it.
- **OBS-07 (resolved for v1 by INPUT-1, ADR 0005):** read-only fields and one
  reader are ratified; quoted CSV and library-owned structured input are
  deferred to task 6.1.1, where Q3's expansion is considered.
- **OBS-08 (resolved by BIND-1, ADR 0002):** candidate bindings stay private
  until pattern and guard succeed and the first accepted case commits them at
  once; native Python `match` bindings are not used, so the lowering and
  reference model implement the transaction explicitly.
- **OBS-10 and OBS-11** are ambiguities raised by the 1.1.2 contract probes;
  CONTROL-2 and CONTROL-5 resolve OBS-10, while BIND-2 resolves OBS-11.
- **OBS-12** is an ergonomic smell whose v1 aspects are resolved by INPUT-5 and
  INPUT-10 (ADR 0005); its structured-reader expansion remains open for Q3 in
  task 6.1.1.

Verdict: proceed to 1.1.2 with OBS-01, OBS-02, and OBS-03 as its agenda

## How the corpus feeds later tasks

- **1.1.2** ratifies the compiler and execution proposals against these cases,
  resolves OBS-01 and OBS-02, defers OBS-03 as LEX-1 to task 1.2.1, and records
  decisions in the [decision register](decision-register.md) and ADRs.
- **2.1.3** executes the baseline filtering and aggregation cases through the
  single-owner reader, fields, counters, and separator configuration.
- **2.2.2** validates inline and file invocation, input failures, and
  diagnostic translation for cases that expect input or program failures.
- **2.2.3** verifies the installed command-line surface against the corpus and
  the guide.
- **3.2.2** exercises capture and guard interaction, including optional
  captures and binding isolation.
- **4.2.3** validates adapter, guard, and fallback interaction.
- **5.1.2** uses the corpus during packaging and console-entry-point checks.
- **5.2.1** measures reproducible workloads, including the
  non-accumulating-per-record `aggregate-status-counts` job and the accumulating
  `aggregate-endpoint-latency` job.
- **5.2.2** records comparative task evidence and updates public readiness
  using the corpus and its alternatives.
