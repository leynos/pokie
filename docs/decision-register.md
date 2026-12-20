# Decision register

This register records who owns each open question in
[terms of reference §9](terms-of-reference.md#9-open-questions), which roadmap
tasks supply its evidence, when the decision is due relative to those tasks,
which tasks it gates, and which representative jobs in the
[job corpus](job-corpus.md) bear on it. The table between the HTML comment
markers is authoritative; the notes below explain the interim defaults and what
would close each question.

## Evidence statuses

The status column uses the vocabulary in
[context §1](context.md#1-evidence-and-authority), with `Ratified contract` and
`Ratified contract (v1)` for choices the project owner accepted. Q5 has status
`Ratified contract` (1.1.2, ADR 0002); Q3 has status `Ratified contract (v1)`
(1.1.2, ADR 0005), with its expansion open for task 6.1.1. Every other row has
status `Open question`: no owner ratification is recorded for Q1, Q2, Q4, Q6,
Q7, or Q8.

## Column meanings

- **ID**: the open question from terms of reference §9 Table 5.
- **Decision owner**: the established role accountable for resolving it. Every
  row is owned by `@leynos (project owner)`; no other role has accepted
  ownership.
- **Evidence tasks**: roadmap tasks that produce evidence for the decision, or
  the reserved token `gap` when no roadmap task does so.
- **Decide before**: the earliest roadmap task that cannot start until the
  decision is made.
- **Gates**: roadmap tasks whose delivery is blocked by the decision.
- **Corpus evidence**: job identifiers in the representative corpus that
  supply evidence, or `all` when every job does, or `none` when no job does.
- **Status**: the evidence status vocabulary above.

## Authoritative table

<!-- decision-register:start -->

| ID  | Decision owner          | Evidence tasks | Decide before | Gates                             | Corpus evidence                                                                                                                                                                                                                                               | Status                 |
| --- | ----------------------- | -------------- | ------------- | --------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ---------------------- |
| Q1  | @leynos (project owner) | 1.1.1, gap     | 5.2.2         | 5.2.2                             | filter-error-lines, filter-server-errors, filter-missing-email, filter-first-timeouts, filter-skip-comments, validate-user-records, validate-request-ids, validate-optional-unit, validate-last-good-uid, aggregate-status-counts, aggregate-endpoint-latency | Open question          |
| Q2  | @leynos (project owner) | 5.1.1          | 5.1.2         | 5.1.2, 5.1.3                      | none                                                                                                                                                                                                                                                          | Open question          |
| Q3  | @leynos (project owner) | 1.1.2, 6.1.1   | 2.1.3         | 2.1.3                             | filter-missing-email, aggregate-endpoint-latency, aggregate-csv-by-header                                                                                                                                                                                     | Ratified contract (v1) |
| Q4  | @leynos (project owner) | 4.2.1          | 4.2.2         | 4.2.2, 4.2.3                      | filter-server-errors, validate-request-ids                                                                                                                                                                                                                    | Open question          |
| Q5  | @leynos (project owner) | 1.1.2          | 2.1.2         | 2.1.2, 2.2.1, 2.2.2, 3.2.1, 3.2.2 | filter-error-lines, filter-first-timeouts, filter-skip-comments, validate-user-records, validate-optional-unit, validate-last-good-uid, filter-complete-rows, aggregate-port-changes, aggregate-csv-by-header                                                 | Ratified contract      |
| Q6  | @leynos (project owner) | 1.1.1, 4.1.1   | 4.1.2         | 4.1.2, 6.1.2                      | filter-server-errors, validate-user-records, validate-request-ids, validate-optional-unit, aggregate-endpoint-latency                                                                                                                                         | Open question          |
| Q7  | @leynos (project owner) | gap            | 5.2.1         | 5.2.1, 5.2.2                      | aggregate-status-counts, aggregate-endpoint-latency                                                                                                                                                                                                           | Open question          |
| Q8  | @leynos (project owner) | gap            | 5.2.2         | 5.2.2                             | none                                                                                                                                                                                                                                                          | Open question          |

<!-- decision-register:end -->

Table 1: Decision ownership, evidence, deadlines, and downstream gates for the
open questions in terms of reference §9.

## Question notes

### Q1: Which primary-user jobs justify adoption?

- **Interim default:** the corpus is a candidate, not the "agreed corpus" its
  resolution criterion requires. `gap` means no roadmap task observes users.
- **Options:** adopt the candidate corpus as the first-release baseline and
  gather user evidence in 5.2.2; revise the corpus before ratification; or
  delay adoption until external observations exist.
- **Corpus evidence:** the eleven representative jobs, and the Phase 1
  findings in [the corpus document](job-corpus.md) covering OBS-01 through
  OBS-12. The three 1.1.2 contract-probe jobs are not counted as representative
  evidence for Q1.
- **What would close it:** an explicit owner decision naming the representative
  jobs for the first release and the evidence that justifies them.

### Q2: Which runtimes, platforms, and distribution channels ship?

- **Interim default:** CPython 3.14 on Linux, matching the scaffold
  (design §3.2).
- **Options:** ship a Linux CPython 3.14 wheel and console entry point first;
  widen to other environments after packaging evidence; or defer distribution.
- **Corpus evidence:** none; no job names a runtime beyond the corpus
  reference environment. The POSIX-only contract probes for fork, descriptor
  ownership, SIGINT status, and SIGPIPE carry a stated `skip_reason` and are
  skipped on non-POSIX hosts; that skip is a Q2 input.
- **What would close it:** an ADR from 5.1.1 fixing the compatibility matrix
  and distribution channel.

### Q3: Are fields mutable, and can libraries own structured input?

- **Ratified v1 baseline:** read-only fields and one reader (design §4.1;
  ADR 0005). The 1.1.2 ratification of that v1 baseline gates 2.1.3. The later
  6.1.1 expansion decision does not gate 2.1.3 and closes separately.
- **Options:** retain read-only fields and a single reader; add mutable fields;
  allow a structured reader to own input.
- **Corpus evidence:** `filter-missing-email` records OBS-07, where a literal
  comma separator misreads quoted CSV; `aggregate-endpoint-latency` exercises
  structured numeric conversion; and `aggregate-csv-by-header` records OBS-12,
  where per-file header skipping needs `FNR` and a driver-owned reader.
- **What would close it:** v1 ratification in 1.1.2 is recorded in ADR 0005
  and gates 2.1.3; a later explicit expansion decision in 6.1.1 closes
  separately and does not gate 2.1.3.

### Q4: How are custom adapters registered before compilation?

- **Interim default:** built-in catalogue only; OBS-04 records the ergonomic
  cost of rebuilding `digits` in expression predicates.
- **Options:** a pre-compilation registration API; a manifest; or retaining the
  built-in catalogue until an ADR selects a mechanism.
- **Corpus evidence:** `filter-server-errors` records OBS-04, and
  `validate-request-ids` notes that a stricter identifier rule would need a
  custom adapter.
- **What would close it:** the registration spike and ADR selected by 4.2.1.

### Q5: Do proposed guard bindings and lifecycle failures meet expectations?

- **Ratified contract:** ADR 0002, accepted on 2026-12-11 with no exceptions.
- **Options:** ratify the ordered lifecycle, binding transaction, and `next` /
  `exit` semantics as proposed; revise them for the observed corpus; or defer
  lowering until further evidence exists. The first option was accepted.
- **Corpus evidence:** OBS-01 and OBS-02 in `filter-error-lines` (line-ending
  and decoding granularity), OBS-06 in `validate-optional-unit` (missing versus
  empty unit), OBS-08 in `validate-last-good-uid` (explicit binding
  transaction), OBS-10 in `filter-complete-rows` (`next` inside `except` runs
  `finally`), OBS-11 in `aggregate-port-changes` (a guard helper sees committed
  state), OBS-12 in `aggregate-csv-by-header` (per-file header visibility), and
  the `filter-first-timeouts` and `filter-skip-comments` lifecycle cases.
- **What would close it:** the semantic contract was ratified on 2026-12-11
  against the corpus counterexamples and the accepted plan; later changes
  require a new ADR or an amendment.

### Q6: Which semantic validators belong in the catalogue?

- **Interim default:** `digits`, `hexstr`, `int`, and `float` as design
  contract DC-3.
- **Options:** retain those four adapters; narrow `int` and `float`; or add
  adapters only after further corpus evidence.
- **Corpus evidence:** OBS-03 in `filter-server-errors` (`$9.isascii()`
  lexical ambiguity), OBS-04, OBS-05 (`int` spellings), OBS-06 (optional
  capture), and OBS-09 (`float` accepts `nan` and `inf`) in
  `filter-server-errors`, `validate-user-records`, `validate-request-ids`,
  `validate-optional-unit`, and `aggregate-endpoint-latency`.
- **What would close it:** an explicit catalogue decision in 4.1.1 with
  accepted types and rejection rules for each adapter.

### Q7: What performance and usability thresholds justify release?

- **Interim default:** no thresholds and no speed claims. Thresholds must be
  agreed before 5.2.1 measures, so they cannot be fitted to results. Task 5.2.1
  only checks those pre-agreed thresholds; it does not supply evidence for this
  decision, so the evidence column records `gap`.
- **Options:** set measurable workload and memory thresholds before 5.2.1;
  publish descriptive measurements without a target; or defer performance
  claims beyond the first release.
- **Corpus evidence:** `aggregate-status-counts` is the named
  non-accumulating-per-record workload for 5.2.1, and
  `aggregate-endpoint-latency` exercises accumulating state.
- **What would close it:** owner-approved workload definitions and thresholds
  recorded before measurement.

### Q8: Who sponsors the work and approves releases?

- **Interim default:** the project owner acts as sponsor and release approver
  pending elicitation; `gap` means no roadmap task elicits this.
- **Options:** confirm the project owner as sponsor and release approver;
  identify another accountable sponsor; or defer the release claim.
- **Corpus evidence:** none; this is an authority question rather than a
  language behaviour.
- **What would close it:** confirmation by `@leynos`, not by the implementer.
