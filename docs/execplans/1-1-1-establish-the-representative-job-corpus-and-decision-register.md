# Establish the representative job corpus and decision register

This ExecPlan (execution plan) is a living document. The sections `Constraints`,
`Tolerances`, `Risks`, `Progress`, `Surprises & discoveries`, `Decision log`,
`Outcomes & retrospective`, `Conformance basis`, and `Verification plan` must
be kept up to date as work proceeds.

Status: COMPLETE

Roadmap item: `docs/roadmap.md` task 1.1.1, "Establish the representative job
corpus and decision register".

## Purpose / big picture

Pokie is a proposed language for Python-fluent command-line users: awk-like
ordered record processing with Python statements, regex capture dispatch, and
explicit validating or converting patterns. No interpreter exists. Phase 1 of
the roadmap asks whether the proposed contracts survive contact with real
text-processing jobs before anyone builds a parser, and says to "reject the
foundation if representative examples cannot be specified without incompatible
rules". Task 1.1.1 supplies the evidence that task 1.1.2 (ratification) and
later phases are judged against.

After this change, a reader can open `docs/job-corpus.md` and find eleven
representative jobs grouped as filtering, capture validation, and aggregation,
together with a "Phase 1 findings" section that lists every contract tension
the corpus exposed and states whether task 1.1.2 may proceed. Each job lives in
`tests/job_corpus/jobs/<job-id>/` and records the proposed pokie program, exact
input records, the exact expected standard output, exit status, and failure
category, and the alternatives a user has today: an awk program, a shell
pipeline where one is natural, prior art such as PAWK, and the status quo. A
second document, `docs/decision-register.md`, assigns an accountable decision
owner, evidence tasks, a "decide before" deadline, and gated roadmap tasks to
each of the open questions Q1–Q8 in `docs/terms-of-reference.md` §9, and links
each question to the jobs that bear on it.

The corpus is executable evidence. Running `make test` loads every job,
executes each job's *reference implementation* (a Python script that models the
proposed pokie semantics, standing in for the interpreter that does not yet
exist) and its awk and shell alternatives as real subprocesses, and checks that:

- the reference reproduces every expected outcome exactly;
- each other alternative agrees, or produces only the declared outcome on
  cases where the job declares a divergence with a reason and expected
  alternative outcome;
- the corpus covers all three categories and every required edge case;
- the decision register gives exactly one owner to each of Q1–Q8 and agrees
  with the jobs; and
- every recorded contract tension appears in the Phase 1 findings.

The proposed pokie programs are recorded but deliberately not executed; task
1.1.2 ratifies them and tasks 2.1.3 onwards execute them.

Success is observable. `make test` passes and reports one passing test per job
case, for example
`test_reference_reproduces_expected[validate-user-records/design-example]`.
Editing `tests/job_corpus/jobs/validate-user-records/job.toml` so that the case
expects `1 3` makes that test fail naming expected `1 3` and observed `1 2`.
Deleting the Q5 row from `docs/decision-register.md` makes the register test
fail naming `Q5`. Adding an observation of kind `contradiction` to any job
changes the audit verdict from `proceed` to `revise-contracts`.

## Constraints

- No product behaviour is introduced. `pokie/` must not be modified, and no
  document may describe pokie as able to run a corpus program. Proposed
  programs are labelled "proposed, not executable".
- The corpus must not silently change a design contract. A job that cannot be
  specified without contradicting `docs/design-contracts.md`,
  `docs/pokie-design.md`, or ADRs 0001–0003 is recorded as an observation of
  kind `contradiction`, which flips the audit verdict; the implementer then
  sets this plan to `BLOCKED` and escalates. This is the falsification output
  the phase 1 idea asks for; it must not be smoothed over.
- Decision owners must be roles that exist today. The only established role is
  the project owner (`@leynos`, terms-of-reference §4 Table 2). Do not invent
  sponsors, teams, or people.
- No runtime dependencies are added; `pyproject.toml` `dependencies` stays
  empty. Only `pytest-bdd`, `syrupy`, and `hypothesis` may be added, to the
  `dev` group.
- The harness lives under `tests/` and is never packaged
  (`[tool.hatch.build.targets.wheel] packages = ["pokie"]`).
- Every code file stays under 400 lines; functions respect the Ruff limits in
  `pyproject.toml` (`max-complexity = 8`, `max-args = 4`, `max-locals = 10`,
  `max-bool-expr = 2`).
- Subprocesses run with argument lists, never `shell=True`; every child gets
  an explicit environment allowlist; the reference implementation runs as
  `sys.executable -I`; no alternative uses the network or writes outside its
  temporary directory.
- Domain modules (`model.py`, `findings.py`, `policy.py`, `comparison.py`,
  `audit.py`, `register_policy.py`, `report.py`) perform no I/O and import
  nothing from `adapters/`, `tomllib`, `subprocess`, `os`, `io`, `shutil`, or
  `tempfile`. `pathlib` is allowed only for `PurePosixPath`.
- Corpus input bytes live inside `job.toml` as single-line TOML basic strings
  (`text`) or hexadecimal (`hex`); the repository holds no separate input
  files. This avoids the `.gitignore` rule for `*.log`, binary files, and
  `tomllib`'s line-ending normalization in multi-line strings.
- All prose and identifiers use en-GB-oxendict spelling, except external API
  names.

## Tolerances (exception triggers)

- Scope: if the change needs more than 92 files outside
  `tests/job_corpus/jobs/`, or more than 9,600 net lines of Python outside that
  directory, stop and escalate. The project owner raised the file limit from 45
  to 92 on 2026-11-01, because the inline case tables moved to `tests/data/`.
  On 2026-12-18 the project owner raised the net-line limit from 4,800 to 9,600
  so the partial implementation can be completed without compressing prose
  below the repository's clarity standards; the file limit remains 92.
- Interface: if anything under `pokie/` must change, stop and escalate.
- Dependencies: if anything beyond the three approved development dependencies
  is needed, stop and escalate.
- Contracts: if any job's expected outcome contradicts a proposed contract,
  record the `contradiction` observation, set this plan to `BLOCKED`, and
  escalate.
- Ownership: if the project owner rejects the proposed owner assignment or
  interim defaults during review, change the register only as directed.
- Tooling: if a lint gate rejects the job scripts and the only fix is to
  exclude `tests/` or `tests/job_corpus/` from that gate, stop and escalate
  rather than weakening it.
- Coverage: if the continuous integration (CI) coverage ratchet falls because
  harness branches are unreachable on Linux, restructure the harness; do not
  lower or bypass the ratchet.
- Runtime: if the new tests add more than 60 seconds to `make test` on this
  machine, stop and reduce subprocess fan-out.
- Portability: if mawk (CI) and GNU Awk (local) disagree on any case that is
  not a declared divergence, stop and escalate; do not add implementation
  special cases.
- Iterations: if a gate still fails after three fix attempts, stop and
  escalate.

## Risks

- Risk: the corpus is mostly synthetic, so "representative" is an assumption,
  not user evidence (terms-of-reference §8.2 Table 4). Severity: high.
  Likelihood: high. Mitigation: every job records
  `evidence_status = "Assumption"` and a `provenance` list; four jobs draw on
  public sources (Eric Pement's "Handy One-Line Scripts for AWK" v0.28 and the
  Apache Common Log Format); the register keeps Q1 open with an explicit `gap`
  for user observation; `docs/developers-guide.md` documents how to add a
  user-sourced job.
- Risk: the reference implementation is mistaken for an "ordinary user
  script" in comparisons. Severity: medium. Likelihood: medium. Mitigation: the
  kind is named `reference`; `docs/job-corpus.md` states that reference scripts
  deliberately model pokie semantics and are lint-conformant, so their size and
  shape are not evidence for roadmap task 5.2.2; no line counts are recorded.
- Risk: CI's `awk` is mawk, not GNU Awk. Evidence: the Ubuntu 24.04 runner
  image's installed-software list (version 20261004.327.1) has no gawk, and
  stock Ubuntu installs mawk as `awk`. Severity: medium. Likelihood: certain.
  Mitigation: awk alternatives use POSIX features only and validate numbers
  with explicit regular expressions, never numeric-string coercion; every awk
  case was run under mawk 1.3.4 in an `ubuntu:24.04` container during planning;
  `JOB_CORPUS_AWK` overrides the executable; the version (from `awk -W version`
  or `awk --version`) is shown in the pytest report header.
- Risk: awk checks skip silently where no `awk` exists. Severity: medium.
  Likelihood: low. Mitigation: a missing `awk` skips only when the `CI`
  environment variable is unset; under CI it fails.
- Risk: the coverage ratchet counts `tests/`. `generate-coverage` runs
  `python -m slipcover --branch -m pytest -v -n auto` without `--source`.
  Severity: medium. Likelihood: medium. Mitigation: unit tests reach every
  harness branch (each `EvidenceFormatError` key, timeout, missing script, awk
  absent via constructor argument); EP-M0, EP-M2, and EP-M3 run the CI coverage
  command locally. The baseline was re-based to this branch's measured coverage
  through a versioned baseline path on 2026-10-30, so the scaffold-era 98.88%
  archive no longer governs the harness.
- Risk: the strict lint stack (Ruff preview, Interrogate 100%, Pylint on PyPy
  3.12, Skylos, Vulture at 60% confidence, nose duplication with
  `min-size = 24`, `ty`) rejects step functions, unread model fields, or
  near-duplicate job scripts. Severity: medium. Likelihood: high. Mitigation:
  EP-M0 proves the toolchain on realistic code (the full domain model, one
  complete job with reference and awk scripts, and one scenario); Vulture gains
  `ignore_decorators` for pytest-bdd step decorators; `StrEnum` members reached
  from TOML text and fields whose consumers arrive in later milestones are
  declared in `tests/job_corpus/vulture_whitelist.py`, which
  `tests/test_job_corpus_dead_code.py` checks against Vulture in both
  directions so it cannot rot into a blanket exemption. (EP-M0 falsified the
  original claim here — "every model field is read by policy or the report" —
  because a member resolved by `enum_type(text)` is invisible to Vulture
  however much consuming code exists; see `Surprises & discoveries`.)
- Risk: Hypothesis deadlines flake under slipcover instrumentation on CI.
  Severity: low. Likelihood: medium. Mitigation: `tests/conftest.py` registers
  a default profile with `deadline=None` and a `ci` profile adding
  `derandomize=True`.
- Risk: `coverage-main.yml` sets up Python 3.13 while `requires-python` is
  `>=3.14`. Severity: low. Likelihood: unknown. Mitigation: EP-M0 confirms
  which interpreter the coverage run uses and records it in
  `Surprises & discoveries`; the reference scripts must not rely on 3.14-only
  behaviour beyond what `uv` installs.
- Risk: the decision register drifts from the corpus. Severity: medium.
  Likelihood: medium. Mitigation: INV-REG-2 makes the register's corpus
  evidence column and the jobs' `decisions` lists mutually derivable.
- Risk: `make fmt` (mdtablefix) re-pads or rewraps the register table and
  turns three consecutive full stops, even inside inline code, into a single
  ellipsis character. Severity: low. Likelihood: high. Mitigation: the register
  parser strips cells and tolerates alignment rows; EP-M4 runs `make fmt`
  before its green run and an adapter test parses an mdtablefix-formatted table.
- Risk: the corpus is Linux-only: Windows newline translation and macOS BWK
  awk are untested. Severity: low. Likelihood: low. Mitigation: state the
  Linux-only scope in the developers' guide.

## Progress

- [x] (2026-12-19) Formal review `6425751653` on `ad53c7a` recorded one minor
  inline finding: the ExecPlan described the Hypothesis property tests as
  proofs for all inputs and scripts. The wording now states that Hypothesis
  samples inputs to check those behaviours; no code or test behaviour changed.
- [x] (2026-12-20) Hosted assessment `PLAN-1-1-1-20261219-18` (comment
  7876269355 on `855cbd5`) returned **substantially complete**, with no
  remaining in-scope implementation defect. The ExecPlan line count is
  corrected from 4,156 to 4,157 net Python lines; the measured count remains
  within the amended 92-file and 9,600-line ceiling.
- [x] (2026-12-19) Hosted review convergence on `f482c4f`:
  - assessments `PLAN-1-1-1-20261219-15` through `-17` found no further
    in-scope implementation defect; the latest verdict was **substantially
    complete, subject to hosted checks**, and hosted `lint-test`,
    `act-validation`, and Gecko Security Review all passed on `f482c4f`.
  - the resumed formal review `6424757432` recorded no inline findings and
    reframed the single failed pre-merge check, Testing (Property / Proof),
    which asked for Hypothesis property coverage of the shell substitution
    scanner and awk classifier. `tests/test_shell_substitutions.py` now
    samples arbitrary text to check that the scanner raises nothing, that
    complete masking leaves no nested substitutions for the outer lexer, and
    that text without `$(`, a backtick, or a double quote passes through
    unchanged. The existing parameterized scanner and inspection cases remain
    as named regression tests, and `tests/test_shell_awk_inspection.py` samples
    arbitrary script text to check that inspection always yields one of the
    three `AwkInspection` values.
- [x] (2026-12-19) Formal review `6424228573` on `a771be1` requested changes
  with one inline finding and two failed pre-merge checks, all verified and
  repaired:
  - the POSIX byte filter in `filter-error-lines/alternative.sh` matched the
    ASCII word-byte class as `9[0-57-9]`, which also included bytes 91–94
    (`[`, `\`, `]`, `^`); the class now uses `90|95|9[7-9]`, so `[ERROR]` is
    accepted and `ERROR_code` is rejected. Synthetic controls cover both
    cases against the reference and awk alternatives, and the shell filter
    has a direct control for the same input.
  - `tests/steps/job_corpus_support.py` is split by responsibility into
    scenario state and job selection in `job_corpus_support.py`, CI and
    missing-awk policy in `job_corpus_policy.py`, and case execution and
    recorded-result accessors in `job_corpus_execution.py`; all importers and
    the ExecPlan layout were updated.
  - `docs/developers-guide.md` now names the step-support modules under
    module boundaries, `docs/repository-layout.md` adds a `tests/steps/` row,
    and the pull request body counts are corrected to twenty-three cases and
    seven declared job/case divergence pairs with refreshed validation
    evidence.
  - hosted `lint-test` on `c6c7368` then failed with six
    `typing-only-*-import` findings in the new step modules; moving the
    annotation-only imports in `job_corpus_support.py` and
    `job_corpus_execution.py` into `TYPE_CHECKING` blocks repaired them, and
    the full local gates were rerun.
- [x] (2026-12-19) Hosted assessment `PLAN-1-1-1-20261219-14` (reply
  7868727699 on `156242b`) returned **incomplete** with one finding: the
  scanner repair made `tests/steps/shell_substitutions.py` 409 lines, over the
  400-line file limit, and hosted `lint-test` failed with Pylint `C0302`. The
  repair folds the double-quoted scan into `_append_double_quoted`, compacts
  the private helper docstrings while keeping their `Returns` sections, and
  brings the module to 379 lines; the scanner and masking behaviour and tests
  are unchanged. Hosted `act-validation` and Gecko passed on `156242b`; the
  failed lint step prevented the remaining hosted jobs from running, so they
  are rerun on this repair.
- [x] (2026-12-19) Hosted assessment `PLAN-1-1-1-20261219-13` (reply
  7868276833 on `cba35c5`) returned **incomplete** with one finding: a valid
  shell script whose command substitution contains its own quoted fragment,
  such as `result="$(printf '%s' "can't")"; printf '%s\n' "$result"`, made outer
  `shlex` tokenization fail and was reported as `UNINSPECTABLE`. The repair:
  - `tests/steps/shell_substitutions.py` now scans substitutions into a masked
    source with a placeholder shell word, sharing that scan with
    `nested_substitutions`; incomplete substitutions and double-quoted
    fragments are reported explicitly.
  - `tests/steps/shell_awk.py` tokenizes the masked source through
    `_masked_tokens` and treats incomplete fragments as uninspectable, so the
    independently quoted non-awk script is accepted while an awk command after
    it is still detected.
  - tests cover the independently quoted substitution with and without a
    following awk command, unterminated substitutions and backticks, and
    substitution masking.
- [x] (2026-12-19) Hosted assessment `PLAN-1-1-1-20261219-12` (reply
  7868051092 on `4c86c5f`) returned **substantially complete, subject to the
  pre-merge checks**, found no concrete implementation defect, and asked for
  the blocked CodeRabbit pre-merge checks to be refreshed. Formal review
  `6422983377` on `7738616` had requested changes; its two inline findings
  (temporary-file containment and `sed` failure propagation) were already
  addressed by the assessment-11 byte-filter repair in `4c86c5f`. Two pre-merge
  repairs followed:
  - `tests/steps/shell_awk.py` now reports explicit `AwkInspection` outcomes
    (`REQUIRED`, `NOT_REQUIRED`, `UNINSPECTABLE`) instead of hiding unreadable
    or unlexable scripts behind `False`; `requires_awk` raises
    `ports.EvidenceFormatError` for `UNINSPECTABLE`, and
    `tests/test_shell_awk_inspection.py` covers a missing script and three
    unlexable shell fragments.
  - `tests/test_filter_error_lines_shell.py` adds a control for a missing
    operand, requiring a non-zero status, empty standard output, and non-empty
    standard error.
- [x] (2026-12-19) Hosted assessment `PLAN-1-1-1-20261219-11` (reply
  7862625282 on `7738616`) returned **incomplete** with three findings, all
  verified and repaired:
  - `filter-error-lines/alternative.sh` now reads operands through POSIX
    `od -v -A n -t u1`, matches the ASCII word boundary byte by byte, strips
    trailing carriage returns, and emits records with POSIX `printf` octal
    escapes. It preserves NUL bytes, creates no temporary files, uses only
    POSIX features, and propagates `od` and `printf` failures.
  - a containment control verifies the shell filter leaves its work and
    `TMPDIR` directories empty, and a fake-`od` control feeds partial matching
    bytes before failing and requires status 2 with no output.
- [x] (2026-12-19) Formal review `6422079998` on `54e9fce` raised four
  findings, all verified and repaired:
  - `filter-error-lines/alternative.sh` initially streamed `grep -a` output
    through a temporary file into `sed` to strip trailing carriage returns
    and preserve NUL bytes; the assessment-11 repair above replaces that with
    the POSIX byte filter; the CRLF control also covers a matching record
    containing a NUL byte.
  - `set_ci`, `clear_ci`, and `assert_missing_awk_policy` gained structured
    parameter documentation.
  - `tests/steps/shell_awk.py` recognizes control keywords only at command
    positions, so `printf '%s\n' if awk` is not mistaken for a dependency,
    while `if true; then awk ...; fi` remains detected.
  - the missing-awk scanner queues command substitutions before attempting
    outer tokenization, so an unbalanced outer quote no longer hides an awk
    invocation inside a substitution.
- [x] (2026-12-19) Hosted assessment `PLAN-1-1-1-20261219-09` (reply
  7861504346 on `233f207`) returned **incomplete** with one finding: the CRLF
  control compared stdout byte-for-byte, so a valid `sorted-lines` reordering
  from an aggregation awk alternative would be rejected. `_run_crlf_control`
  now uses `comparison.compare_outcome` with `implementation.comparison`, and a
  new control accepts reordered aggregation lines while rejecting incorrect
  counts and a missing final newline. Hosted `lint-test`, `act-validation` and
  Gecko Security Review passed on `233f207`.
- [x] (2026-12-19) Hosted assessment `PLAN-1-1-1-20261219-08` (reply
  7861317909 on `3e9d973`) returned **incomplete** with one finding, verified
  and repaired, and confirmed that `lint-test`, `act-validation`, and the Gecko
  Security Review passed on `3e9d973`:
  - `tests/test_job_corpus_normalization.py` now parameterizes the CRLF sweep
    per control, so an awk-dependent control skips independently and the
    reference and shell controls still run; a new control runs a non-awk CRLF
    case with awk unavailable outside CI.
  - A formal-review follow-up on the raw-source carriage-return scan showed
    that an escaped TOML spelling of the probe marker could collide with the
    marker and mask a divergence `stdout` carriage return; the probe now
    retries with a widened marker until exactly one decoded string matches, and
    `tests/test_job_corpus_toml.py` pins the escaped-marker regression.
- [x] (2026-12-19) Hosted assessment `PLAN-1-1-1-20261219-07` (reply
  7861124895 on `ba6b4c4`) returned **incomplete** with one finding: a `#`
  comment inside `$(...)` could hide a closing parenthesis, so the scanner
  ended the substitution early. The scanner now tokenizes comments, quoted
  regions, escapes, and parentheses in `$(...)`, skipping comments to their
  newline through `_dollar_end`, and shares the comment line-end helper with
  the newline splitter. The CodeRabbit example, a literal hash inside a word,
  and the missing-awk guard with and without `CI` are covered. Hosted
  `act-validation` on `ba6b4c4` failed inside `setup-uv` on an anonymous GitHub
  API rate limit rather than in repository code. Local gates were rerun:
  `make fmt`, `make check-fmt`, `make lint`, `make typecheck`, `make test` (441
  passed, two snapshots), `make markdownlint`, `make nixie`, `make audit`,
  `make validate`, `make test-workflow-contracts`, `make build`, SlipCover (441
  passed; first-party 4,382/4,491 lines, 97.57%), the mawk normalization and
  controls run (25 passed), and `cs delta 3b351d5 --error-on-warnings`.
- [x] (2026-12-19) Hosted assessment `PLAN-1-1-1-20261219-06` (reply
  7860901972 on head `2c035c5`) returned **incomplete** with two findings, both
  verified and repaired:
  - every awk alternative now strips trailing carriage returns before
    matching, splitting, or printing, and both shell alternatives do the
    same (the filter shell strips only trailing returns through POSIX shell
    parameter expansion), with CRLF parity and interior-return controls in
    `tests/test_job_corpus_normalization.py` and the developers' guide
    updated to state the convention for both kinds;
  - the missing-awk guard now inspects command substitutions inside double
    quotes and backticks, including nested substitutions, through
    `tests/steps/shell_substitutions.py`, with quoted-assignment, argument,
    backtick, nested, escaped, literal, comment, and unterminated controls.
  All gates were rerun on the repaired tree: `make fmt`, `make check-fmt`,
  `make lint`, `make typecheck`, `make test` (437 passed, two snapshots),
  `make markdownlint` (including spelling), `make nixie`, `make audit`,
  `make validate`, `make test-workflow-contracts`, `make build`, SlipCover (437
  passed; first-party 4,360/4,468 lines, 97.58%), the mawk container runs, and
  `cs delta 3b351d5 --error-on-warnings`.
- [x] (2026-12-19) Hosted assessment `PLAN-1-1-1-20261219-05` (reply
  7859542125 on head `69e306f`) found the implementation complete subject to
  the documented limitations and confirmed the prior markdownlint correction.
- [x] (2026-12-19) Formal review of `69e306f` (CodeRabbit review 6421151920;
  Codex review 6421107066) raised seventeen findings across sixteen CodeRabbit
  threads and one Codex P2 thread; all were verified against source and
  repaired:
  - the raw-source carriage-return scan now recognizes divergence `stdout`
    multiline strings, refusing physical carriage returns before `tomllib`
    normalizes them, with refused and accepted source tables under
    `tests/data/carriage_return_sources.json`;
  - `comparison.evaluate_agreement` rejects a signal-terminated negative exit
    status before declaration matching, with a negative-control test;
  - the `aggregate-endpoint-latency` reference streams records and counts the
    total during collection, so unmatched records remain in the denominator;
  - `filter-error-lines` gains a `unicode-boundary` case and declares the
    divergence for both alternatives; its shell alternative filters each
    operand separately so grep prints no filename prefixes, with a multi-file
    control, and still converts a no-match status to success while preserving
    stage failures;
  - `filter-first-timeouts` and `filter-missing-email` awk alternatives strip
    trailing carriage returns before matching, splitting, and printing, with
    new `crlf-timeouts` and `crlf-roster` cases;
  - `validate-last-good-uid` awk accepts signed ASCII decimals and preserves an
    unset binding as `None 0`; a `python-int-spellings` case declares the
    remaining digit-separator and non-ASCII-digit divergence, and synthetic
    controls cover unset and accepted-zero bindings;
  - `validate-optional-unit` gains a `unicode-unit` divergence and case, and
    its reference catches CPython's integer digit-limit `ValueError` so the
    fallback prints `unknown unit None` or `unknown unit KiB`, with an
    oversized-digit control;
  - the missing-awk shell inspection moved to `tests/steps/shell_awk.py` and
    now treats unquoted newlines as command separators while preserving
    quoted newlines and backslash continuations, with newline, comment, quoted
    newline, and continuation controls;
  - doctest examples in `markdown_docs.py` and `report.py` import their
    runtime dependencies and use raw-docstring-safe output;
  - the decision register clarifies that 1.1.2 gates 2.1.3 while the later
    6.1.1 expansion does not, records `gap` as Q7's evidence with 5.2.1
    checking pre-agreed thresholds, and uses "further"; `docs/job-corpus.md`
    traces the ergonomic observations to Q3 and Q5 as well as Q4 and Q6.
  The corpus now has twenty-three cases and seven declared job/case divergence
  pairs; non-vacuity assertions and documentation record the inventory.
- [x] (2026-12-19) Final formal-review gate pass: split the raw-source key and
  shell-inspection helpers to satisfy Ruff complexity and CodeScene health
  thresholds, then ran `make fmt`, `make check-fmt`, `make lint` (Interrogate
  100%, Pylint 10.00/10, duplication 37 allowed families), `make typecheck`,
  `make test` (394 passed, two snapshots), `make markdownlint` including
  spelling, `make nixie`, `make audit`, `make validate`,
  `make test-workflow-contracts`, `make build`, SlipCover coverage (394 passed;
  first-party 4,026/4,135 lines, 97.36%), the mawk container runs (30
  alternatives passed and 26 deselected; 21 controls passed), and
  `cs delta 3b351d5 --error-on-warnings`.
- [x] (2026-12-19) Follow-up to the Codex carriage-return finding in
  `fc7aba6`: CodeRabbit reported that the scanner's raw-text context search
  could be fooled by a divergence `reason` string or a preceding comment
  containing `expected =`. The scan now replaces the candidate multiline
  literal with a unique probe marker, parses the resulting document, and
  locates the marker's TOML key path, so strings and comments cannot masquerade
  as schema keys. Full-job regressions cover a reason string and a preceding
  comment; an expected-`stdout` CRLF source stays accepted. All gates pass:
  `make test` (399 passed, two snapshots), SlipCover (399 passed; first-party
  4,048/4,160 lines, 97.31%), the mawk container runs (30 alternatives and 21
  controls passed), and `cs delta 3b351d5 --error-on-warnings`.
- [x] (2026-10-15) Branch renamed to
  `1-1-1-establish-the-representative-job-corpus-and-decision-register`,
  tracking the same name on `origin`.
- [x] (2026-10-15) Reconnaissance of the terms of reference, design,
  contracts, context, ADRs, roadmap, tooling, and test conventions.
- [x] (2026-10-15) Prior-art and format research: PAWK, pyawk, the POSIX awk
  specification, Pement's awk one-liners, the Apache log formats, and Markdown
  Architectural Decision Records (MADR) 4.0.0.
- [x] (2026-10-15) Scratch prototypes of every case under CPython 3.14, GNU
  Awk 5.3.0, and mawk 1.3.4.
- [x] (2026-10-15) Draft ExecPlan written.
- [x] (2026-10-15) Expert-panel review (semantics, architecture and
  contracts, testing, operations, product) and revision.
- [x] (2026-10-15) Firecrawl re-verification of POSIX awk, the CI runner
  image, pytest-bdd, and syrupy after credits were restored.
- [x] (2026-10-29) Plan approved by the project owner, including owner
  assignments and interim defaults.
- [x] (2026-10-15) EP-M0: toolchain proof on realistic code. The domain types,
  the first job (`validate-user-records`) with its oracle and awk alternative,
  the runner, the parameterized tests, and the first scenario all exist and
  pass. Every gate passes: `check-fmt`, `typecheck`, `lint` (all ten sub-gates,
  including the five pylint had previously aborted), `test` (44 passed, no
  skips), `markdownlint`, `nixie`, `audit`, `spelling`, `validate`, and the CI
  coverage command under CPython 3.14.7. Non-vacuity is enforced by
  `test_corpus_is_non_vacuous`, and the Vulture whitelist is guarded in both
  directions by `tests/test_job_corpus_dead_code.py`.
- [x] (2026-10-16) EP-M0 review round: the CodeRabbit CLI review of `7603f88`
  returned four findings, all four verified valid against source and resolved in
  `98b5506`. The alternative-corpus tests now consume the shared
  `process_runner_instance` fixture instead of duplicating the awk lookup and
  runner construction, the `EXPECTED_CATEGORIES` docstring no longer claims a
  fourth job category, and the stale line-number citation in this plan is
  replaced by a citation by section name. All ten gates re-run green at
  `98b5506`, with coverage instrumentation independently confirming the awk
  alternative executed rather than skipped.
- [x] (2026-10-16) EP-M0 review round 2: the CodeRabbit CLI review of `98b5506`
  returned five further findings. All five were verified against source; one
  (`_materialize`'s standard-input selection) proved more severe than reported
  and was repaired red-first with `tests/test_job_corpus_runner.py`. The other
  four: the divergence branch now compares the whole outcome rather than the
  stdout alone, the awk comment's "regressive test" reads "restrictive test",
  the Vulture whitelist docstring drops a first-person pronoun per the style
  guide, and the three new dev dependencies gained upper bounds. Every gate
  re-run green — `lint` reached all ten sub-gates with pylint at 10.00/10 —
  against uncommitted tree `git diff | git hash-object --stdin` = `d2c79fa6`,
  with `test` at 50 passed and the coverage command at 50 passed under
  instrumentation.
- [x] (2026-10-16) EP-M0 review round 3: the CodeRabbit CLI review of `a1fd5e6`
  reported all five round-2 findings resolved by direct read of the head blobs
  and raised one new minor finding against `process_runner.py`. Both of its
  premises verified against source, and the absolute-path case proved worse
  than reported: `pathlib`'s `/` discards the left operand when the right is
  absolute, so an absolute input name would have the harness write outside its
  temporary directory, against the plan's own constraint. Repaired red-first —
  `tests/test_job_corpus_runner.py` grew two tests, both observed failing
  (`DID NOT RAISE EvidenceFormatError`) before `_inputs_by_name` was added. The
  reachability check that preceded the fix is part of the finding: the loader
  accepts a path-like or duplicated `name`, so neither was merely theoretical.
  Recorded as obligation INV-RUNNER-1 and as the shared root cause of all three
  runner defects review has found.
- [x] (2026-10-16) EP-M0 review round 4: the CodeRabbit CLI review of `26ba269`
  confirmed all three round-3 repairs resolved and raised one new minor finding
  against `tests/test_job_corpus_dead_code.py` — a file `26ba269` does not
  touch, so it is late-surfacing material from round 1 rather than a
  regression. The premise verified and was reproduced: Vulture prints paths
  relative to its own directory (`cwd=REPO_ROOT`), and resolving one against
  the caller's directory raised
  `FileNotFoundError: 'tests/job_corpus/model.py'` under `cd tests && pytest`.
  No documented invocation triggers it — `make test` and every workflow run
  from the root — so CI was never affected; it is fixed because a guard that
  dies with a missing-file error is worse than useless to whoever hits it.
  Repaired red-first with
  `test_reporting_does_not_depend_on_the_callers_directory`, which reproduced
  the error before the one-line anchor and passes after it. The whole suite
  also now runs from `tests/` (53 passed), which is recorded in the plan rather
  than left as an incidental benefit.
- [x] (2026-10-16) EP-M0 review round 5: the CodeRabbit CLI review of `1a82f50`
  confirmed the round-4 repair resolved and raised one new minor finding against
  `tests/job_corpus/adapters/toml_jobs.py` — a file last changed by `7603f88`,
  so again late-surfacing round-1 material rather than a regression. The
  finding is that `schema != SCHEMA_VERSION` accepts `schema = true` and
  `schema = 1.0`, because Python makes `True == 1` and `1.0 == 1`. The premise
  verified by direct probe before any edit: both spellings loaded the corpus's
  real job file as version 1, while `"1"` and `2` were correctly refused — so
  the two malformed spellings were the *only* ones admitted, which is exactly
  the silent acceptance LEM-LOAD-1 and the plan's loader strictness exist to
  prevent. Repaired red-first in `tests/test_job_corpus_toml.py` (new, the
  artefact LEM-LOAD-1 names), whose seven version spellings reproduced two
  failures — the `boolean` and `float` parameters did not raise — before the
  fix and pass after it. The fix routes `schema` through the shared integer
  guard, which `_load_expected` already used for `exit_status`; the guard was
  renamed `_status` -> `_integer` because the new call site reads a version,
  not a status, and the old name described its first caller rather than its
  job. The guard's docstring now states why the type check rather than a value
  check is what rejects the coercible spellings. A sweep for sibling
  comparisons against a constant in `adapters/` found none with this defect:
  the others compare two already-validated strings or two literals.
- [x] (2026-10-16) EP-M0 review round 6: the CodeRabbit CLI review of `1df97cd`
  confirmed the round-5 repair resolved — it re-read the repaired lines and
  raised nothing against `toml_jobs.py`, `toml_values.py`, or the new test
  module — and raised one new minor finding against *this plan*, not the code:
  `Concrete steps` ran `make check-fmt` and then `make fmt`, and since
  `make fmt` rewrites tracked files, a run following that order cannot log a
  passing `check-fmt` for the tree it leaves behind. Verified against the file
  and fixed: the two lines are swapped and the surrounding paragraph now states
  why formatting precedes checking, so every later gate describes one fixed
  tree. `git blame` put the finding on `7603f88` lines, so it is late-surfacing
  round-1 material for the sixth round running rather than a regression from
  `1df97cd`. The finding's premise held up under checking — the plan's other
  gate lists (the EP-M0 acceptance criterion, `Idempotence and recovery`, the
  EP-M4 risk mitigation) name `make fmt` as a fixing step run before a green
  run and do not restate a check-then-format order, so the concrete-steps block
  was the only place that contradicted itself.
- [x] EP-M1: domain policy, comparison, and audit with unit and property
  tests. Hosted CI exposed a coverage-ratchet failure after the sixth-review
  repairs: 92.75% against the unchanged 98.88% baseline and 1-point tolerance.
  Full sequential attempt 19 passes after public loader rejection, real runner
  boundary, and duplicate-divergence controls: 188 tests and project line
  coverage 2245/2290 (98.0349%), above the unchanged 97.88% floor. The local
  CodeRabbit CLI review completed on 2026-10-31 with two docstyle findings,
  both fixed; after the rebase onto `main` `f4f4278` the full gate set and the
  CI coverage command pass again (194 tests, 2249/2294 lines, 98.0384%).
  Accepted 2026-10-31.
- [x] EP-M2 (2026-12-18): adapters, runner, report snapshots, and unhappy
  scenarios. Added the Markdown evidence adapter (`markdown_docs.py`), the pure
  report renderer (`report.py`) with two syrupy snapshots, the repository
  evidence fixture bundle in `tests/conftest.py`, and the complete scenario
  step definitions. The runner command shape was extended for reference, awk,
  and shell invocations while keeping one `ProgramRunner` port. All repository
  and unhappy-path scenarios pass (319 tests).
- [x] EP-M3 (2026-12-18): corpus content and executable alternatives. Added the
  remaining ten jobs with eighteen cases, reference oracles, awk and shell
  alternatives, four declared divergences, and OBS-01–OBS-09. Non-vacuity,
  exact expected outcomes, GNU Awk agreement, and mawk agreement pass,
  including 24 alternative parameters inside the containerized mawk run.
- [x] EP-M4 (2026-12-18): decision register document and register tests.
  Added `docs/decision-register.md` with Q1–Q8 and the owner, evidence, gate,
  and corpus columns, plus the register/roadmap parsers and their tests. The
  repository audit reports the `proceed` verdict with no findings.
- [x] (2026-12-18) Hosted ExecPlan assessment of `ed8c762` (request comment
  7855044114; CodeRabbit reply 7855082678) returned `incomplete` with two
  remaining findings. Repaired both: `aggregate-status-counts/alternative.sh`
  now invokes `${JOB_CORPUS_AWK:-awk}`, the runner passes the selected awk to
  shell children as `JOB_CORPUS_AWK`, the shared guard recognizes
  `JOB_CORPUS_AWK` expansions, and tests cover both a different `PATH` awk and a
  `PATH` with no awk while the selected executable still runs; the EP-M2–EP-M5
  red–green–refactor evidence is recorded in `Artefacts and notes`, with
  uncaptured runs stated explicitly.
- [x] (2026-12-19) Hosted ExecPlan assessment of `70acc7e` (request comment
  7855825927; CodeRabbit reply 7855874408) returned `incomplete` with two
  remaining findings. Repaired both: the project owner accepted the EP-M2 and
  EP-M3 red-first deviation with compensating red controls recorded in
  `Artefacts and notes`; and OBS-03 was reconciled to Q6 across the manifest,
  `docs/job-corpus.md`, `docs/decision-register.md`, and this plan.
- [x] EP-M5 (2026-12-18): documentation, ADR 0004, Phase 1 findings, and
  roadmap completion. Added ADR 0004, `docs/job-corpus.md`, and updates to the
  contents, context, design, terms of reference, developers' and users' guides,
  repository layout, and README; ticked roadmap item 1.1.1 after the full
  sequential gate run. The corpus verdict is
  `proceed to 1.1.2 with OBS-01, OBS-02, and OBS-03 as its agenda`, and Q1–Q8
  remain open for their stated owners.
- [x] (2026-12-19) Hosted ExecPlan assessment of `7c950e2` (request comment
  7856402514; CodeRabbit reply 7856447080; Assessment-ID
  `PLAN-1-1-1-20261219-02`) returned `incomplete` with two findings, both
  verified against source and repaired:
  - declared divergences now carry the expected alternative outcome (`stdout`
    or `hex`, and `exit_status`); `comparison.evaluate_agreement` requires that
    outcome, so a timeout, crash, or unrelated output is an unexpected
    difference, and the four corpus declarations and sample job state their
    expected outputs. The alternative sweep relabels each declared run as both
    timed out and crashed and requires rejection; audit diagnostics and the
    comparison truth table cover the new control.
  - `validate-user-records/reference.py` now catches `UnicodeDecodeError`,
    prints `input error: invalid UTF-8` to stderr and exits 1. A synthetic
    subprocess control runs `user=ada uid=42\n` followed by `\xff\n` and
    asserts the prefix, empty stdout, and that no traceback is emitted.
- [x] (2026-12-19) Hosted ExecPlan assessment of `6c41ad5` (request comment
  7857055250; CodeRabbit reply 7857100681; Assessment-ID
  `PLAN-1-1-1-20261219-03`) returned `incomplete` with two findings, both
  verified against source and repaired:
  - `aggregate-status-counts/alternative.sh` now captures each pipeline stage
    and checks its status separately, because POSIX `sh` has no `pipefail` and
    reports only the last command's status. An upstream `awk` that prints
    matching partial output and then fails can no longer produce an apparently
    valid aggregate. A synthetic control runs the shell implementation with an
    `awk` that prints `200` and exits 2, asserting status 2 and empty stdout.
  - all eleven reference oracles now catch `OSError` as well as
    `UnicodeDecodeError`, reporting an `input error:` diagnostic and status 1
    before any final aggregate is printed. A synthetic subprocess control
    passes a valid operand followed by a missing operand to every reference
    oracle and asserts status 1, empty stdout, the prefix, and no traceback.
- [x] (2026-12-19) Hosted ExecPlan assessment of `0f821ff` (request comment
  7859446464; CodeRabbit reply 7859482594; Assessment-ID
  `PLAN-1-1-1-20261219-04`) found no blocking implementation defect and one
  non-blocking documentation correction: the plan said `make markdownlint` did
  not include `make spelling`, though the Makefile runs spelling from that
  target. The sentence now identifies `make validate` as the separate target
  and records that `make markdownlint` also runs `make spelling`.
- [x] (2026-12-18) Hosted ExecPlan assessment of `2200352` (request comment
  7853445762; CodeRabbit reply 7853518475) returned `incomplete` with five
  findings. Repaired all five: multi-file reference lifecycles now share one
  lazy operand iterator and have synthetic controls; the latency awk
  alternative counts zero samples and leaves unmatched records in the
  denominator, also covered by controls; `Decide before` rejects empty or
  multi-task cells with public Markdown-to-audit tests; the missing-awk guard
  is shared by the parameterized sweep and scenario step and classifies shell
  scripts that invoke awk, with CI on/off tests; report tests assert rendered
  verdict, count, and ordered finding lines beside the snapshots; and the stale
  current-state text above and the layout notes below were corrected.
- [x] (2026-10-30) Coverage baseline bootstrap: the owner asked to remove the
  unrealistic ratchet before further milestones land. The committed
  `.coverage-baseline-v2.python` holds `98.07`, measured on this branch as
  2282/2327 first-party lines (98.0662%) with 195 passing tests; `ci.yml` and
  `coverage-main.yml` both name it, and new contract tests pin the shared path,
  the single ratchet step, and the file's one-percentage-line format. Naming a
  new path also resets the action's baseline cache version, so the stale 98.88%
  archive is not restored.
- [x] (2026-10-31) Local CodeRabbit CLI review of the committed milestone range
  `ccbf8841..4c2b54b` (CLI 0.9.2, 46 reviewed files, completed). Two docstyle
  findings, both fixed: the ExecPlan was missing from `docs/contents.md`, and
  the developer guide used "users' guide" where the style guide names the
  "user's guide".
- [x] (2026-10-31) Rebased onto `main` `f4f4278` (three upstream commits).
  Conflicts in `ci.yml`, `coverage-main.yml`, and `uv.lock` resolved by keeping
  `main`'s newer pins and workflow shape and adding only
  `baseline-python-file`. The rebase dropped the CodeScene helper integration
  test together with the helper that `main` deleted. Full suite after the
  rebase: 194 tests; first-party coverage 2249/2294 lines (98.0384%),
  re-baselined to `98.04`.
- [x] (2026-10-31) Hosted ExecPlan assessment of `f305d1a` (request
  6542733126, Assessment-ID `PLAN-1-1-1-20261031-01`; CodeRabbit reply
  6542746791). The reply accepted the plateau as substantially implemented and
  found no further defect in the pure EP-M1 policy, but named two medium
  harness defects and one traceability omission, all repaired in this round:
  - the repository alternative sweep judged a declared divergence by hand,
    so a timed-out run could satisfy the declaration and
    `implementation.comparison` was ignored. The sweep now delegates to
    `comparison.evaluate_agreement` through `agreement_failure`, and
    `test_alternative_agrees_or_declares_divergence` relabels a real diverging
    run as timed out and requires its rejection, so the timeout negative
    control runs beside the case it guards.
    `test_corpus_is_non_vacuous` additionally asserts the corpus declares at
    least one divergence, so that control cannot empty itself.
  - the loader's carriage-return check could never see a `text` input authored
    as a multiline string, because `tomllib` normalizes CRLF and
    `Path.read_text` had already erased physical CRs. `load_jobs` now reads
    with `newline=""`, and `adapters/toml_source.py` refuses a multiline
    ``text`` (bare or quoted key, basic or literal string) before parsing.
  - the pytest report header now names the awk executable and its version
    banner, as the mawk risk bullet promises, marking a `JOB_CORPUS_AWK`
    override.

  All three repairs were then compacted to keep the branch inside its
  tolerances. The scan is tested directly, as a text-level function, rather
  than through a full document per case, and the timeout control sits inside
  `test_alternative_agrees_or_declares_divergence`, beside the run it judges.
  Measured against the merge base outside `tests/job_corpus/jobs/`: 26 files
  and 4,794 net Python lines against limits of 45 and 4,800. CodeScene reports
  every touched file at code health 10.00, and the one duplication family the
  shared gate raised is a recorded, reasoned exception (see the Decision log).
- [x] (2026-10-31) Hosted assessment follow-up (CodeRabbit reply 6545783852)
  accepted items 1 (comparison sweep) and 3 (awk banner) as resolved and kept
  item 2 open with two remaining scanner bypasses, both verified against source
  and repaired here:
  - `_names_text` stripped a quoted key's quotes but compared raw source, so a
    quoted key that spells `text` with a unicode escape for one letter (valid
    TOML naming the same key) was not refused.
    The key is now decoded by `tomllib` and its leaf name compared, so any
    spelling of the name is caught; an unreadable key is not `text`, because
    the document parse refuses it moments later.
  - `_literal_end` advanced `index` by two for an escape and then by one more
    at the bottom of the loop, so an escaped backslash or quote immediately
    before a closing delimiter consumed the delimiter's first quote and could
    swallow the next multiline string's opener. The escape branch now
    continues, advancing exactly once per iteration.

  Both defects were reproduced red-first: the three new loader cases (escaped
  key, escaped backslash, escaped quote) bypass the scanner at `b00c240` and
  raise `EvidenceFormatError` with `cases.inputs.text` after the repair. The
  whole refusal family now runs through `toml_jobs.load_job`, so these are
  full-loader regressions rather than direct scans, with the accepted family
  still exercising the scan alone. Fitting the repair inside the untouched
  tolerance required reclaiming lines rather than raising it: prose in
  `toml_source.py` was tightened and the test module's milestone-progress
  paragraph moved to this plan. Final measurement outside
  `tests/job_corpus/jobs/`: 26 Python files and 4,798 net Python lines, 44
  files overall, against limits of 45 and 4,800. CodeScene keeps both touched
  files at 10.00 and `cs delta origin/main` is clean.
- [x] (2026-10-31) CodeRabbit's automatic review of `d86f8a7` (review
  5724115300) posted three actionable findings, all verified against source and
  all repaired here:
  - the awk version probe inherited standard input, so an awk that treats
    `version` as program text could block until the ten-second timeout; the
    probe now passes `stdin=subprocess.DEVNULL`.
  - `load_jobs` caught only `OSError`, so invalid UTF-8 escaped as a raw
    `UnicodeDecodeError` without the corpus-relative path; it now reports both
    `OSError` and `UnicodeDecodeError` as `EvidenceFormatError`, and the
    read-error test is parameterized over a directory and over `b"\xff"`.
  - the isolated mutation tree did not receive the committed coverage baseline,
    so the workflow-contract check would raise `FileNotFoundError` there;
    `[tool.mutmut] also_copy` now carries `.coverage-baseline-v2.python`,
    documented in the developer guide.

  A fourth, unverified nitpick in `docs/pokie-design.md` was answered rather
  than applied. Pairing a link with its repo-relative path in backticks is the
  existing convention in `docs/roadmap.md`, `docs/developers-guide.md`, and
  `docs/terms-of-reference.md`, all unchanged from `main`, and this branch only
  renamed the three ADR targets. Final measurement outside
  `tests/job_corpus/jobs/`: 26 Python files and 4,800 net Python lines, 44
  files overall, against limits of 45 and 4,800; the repairs were compacted
  into the branch rather than raising the limit.
- [x] (2026-10-31) CodeRabbit's pre-merge table on `d86f8a7` raised two error
  rows and one warning row that the inline dispositions did not cover; all
  three were verified against source and are valid, and all three are repaired
  in `eb6cd88`:
  - Testing (Overall): the described-alternative and observation decoders had
    no test that read them from the committed document, so a loader that
    replaced either shape with a default would still pass. The corpus loader
    test now asserts both shapes field by field.
  - Unit Architecture: the report-header hook resolved the awk and probed its
    version inside the pytest hook, so a formatter performed hidden process
    execution. The probe now lives beside `ProcessRunner` as `awk_version`,
    and the header line is built by a pure function the runner tests exercise
    directly; the unused `awk_executable` fixture was removed.
  - Developer Documentation: the developer guide gained a "Contributor
    contract" subsection covering the three development dependencies and their
    roles, collection policy, the pure-domain/adapter split, loader
    diagnostics, the child-process boundary, and `JOB_CORPUS_AWK`.

  Final measurement outside `tests/job_corpus/jobs/`: 26 Python files and 4,798
  net Python lines, 44 files overall, against limits of 45 and 4,800. The
  38-line overrun this round would otherwise have caused was absorbed by
  condensing docstring prose in the touched modules; no Parameters, Returns, or
  Raises section was dropped, and no test was weakened.
- [x] (2026-11-01) The review of `4a90b28` (review `5725316685`) raised two
  inline findings and one warning row; each was verified against the current
  source before repair:
  - The awk probe asked `subprocess.run` for text output, so an awk whose
    banner was not valid UTF-8 raised `UnicodeDecodeError`, which is a
    `ValueError` rather than an `OSError` and so escaped the probe. The probe
    now passes `errors="replace"`, the failure tuple is named
    `_PROBE_FAILURES`, and a test drives an undecodable banner and asserts the
    `errors` option, so a future edit cannot silently drop it.
  - The suggestion that `ty` needs `extra-paths` to resolve the
    `vulture_whitelist` module's `import conftest` is not reproducible:
    `ty check tests/job_corpus/vulture_whitelist.py` reports all checks
    passed, while a control probe with a bogus import does report an
    unresolved import, so the finding was answered with that evidence rather
    than a configuration change.
  - Developer Documentation: this plan gained this entry, the interface
    inventory now names `AwkFacts`, `collect_awk_facts`, `report_header_line`,
    `awk_version`, and the `tests/data/` tables, and the raised file limit is
    recorded under Tolerances.
- [x] (2026-11-01) Large inline case tables moved out of Python into
  `tests/data/`: the mutation triples to `malformed_jobs.json` and the
  carriage-return sources to `carriage_return_sources.json`, each expanded with
  `pytest.param`, so a new case is a data edit. The contract they encode is
  unchanged; only their storage is. The freed lines were returned to the budget
  rather than spent, and the modules that own them were left with their
  docstring contracts intact.
- [x] (2026-11-01) Final measurement outside `tests/job_corpus/jobs/`: 26
  Python files and 4,797 net Python lines, against limits of 92 files and 4,800
  net lines. The file limit was raised by the project owner on this date to
  accommodate the data files; the net-line limit is unchanged and this
  candidate sits three lines inside it.
- [x] (2026-11-01) The review of `7a6285b` (review `5726675170`) raised two
  inline findings and one warning row; each was verified against the current
  source before repair:
  - The `toml_values` module docstring read as if every multiline `text` input
    had to be written as `hex`. It now states the rule the scanner actually
    applies: a multiline `text` is valid unless it holds a physical carriage
    return, which `toml_source` rejects before parsing because `tomllib`
    normalizes `\r\n` inside such a value.
  - `_corpus_path` joined a job's `path` to the job directory without checking
    it, so an absolute path discarded the directory and a `..` component
    climbed out of it; either let a job execute a foreign script. It now
    refuses both before joining, reporting the same corpus-relative file and
    dotted key (`alternatives.path`, `program.path`) as every other loader
    failure. Three mutations were added to `tests/data/malformed_jobs.json`
    first, so the harness failed before the guard and passes after it. The
    refusal is stated in the function's summary rather than a `Raises` section
    because the module routes every diagnostic through `_fail`, and Ruff's
    DOC502 cannot see that indirect raise.
  - Testing (Property / Proof): the sorted-line comparison had only example
    cases. Two Hypothesis tests now cover it: every permutation of a generated
    record list agrees under `Comparison.SORTED_LINES`, and each of a changed
    record's bytes, an added record, a missing final newline, a differing exit
    status, and a timeout is rejected. Records are generated with newlines
    mapped to carriage returns, so the "split on `\n` only" rule is exercised
    by the same strategy, and the existing example tests are unchanged.
  - Budget: the repairs pushed the candidate to 4,859 net Python lines, 59 over
    the cap. Condensing docstring prose in eleven touched modules recovered the
    overrun without dropping a section header, a parameter, a return, or a
    raises entry, and without weakening a test. Final measurement: 26 Python
    files, 4,792 net Python lines, and 51 files overall, against limits of 92
    and 4,800.
- [x] (2026-11-01) A diff review of that condensation found prose it had
  dropped rather than merely shortened, so four repairs were restored on top of
  `7a7cd92`: why `awk_version` closes standard input, the worked example in
  `ProcessRunner.run`, that method's description of the observed triple, and the
  `OBS-010` example in `find_undocumented_observations`. The deletions of the
  repeated Returns sentence "The findings for the supplied evidence." were
  kept, since the return type and the function name already carry it. The added
  lines are offset by rendering the `test_outcome_comparison` table through
  `_Observed` and `_Mode` shorthands, which keeps each row on one line;
  `pytest` over the comparison, TOML, and boundary modules reports 97 passed.
  The candidate measures 26 Python files and 4,797 net Python lines.

## Surprises & discoveries

- Observation (2026-10-30, coverage baseline bootstrap): the stored baseline
  is not visible in the repository. The 98.88% figure lives only in the
  action's cache archive, seeded by run 38051324846 when `main` was a
  near-empty scaffold. Because the action keys the cache version by the
  configured baseline paths, the committed value is consulted only when the
  path changes; editing a committed file at the same path would have left the
  cached figure authoritative. The versioned-path convention therefore carries
  the reset, and the contract test's retired-path assertion stops a future
  workflow from silently restoring the old archive. The hosted artefact from
  run 40975626864 (head `d2542aa`) confirms the scale: its `coverage.xml`
  contains exactly the 32 first-party classes at 2245/2290 lines (98.0349%). A
  local `uv run --with slipcover` run additionally reports an existing project
  `.venv`, whose 73182 lines swamp the ratio at 49.8947%; the action's own
  `.venv-coverage` is absent from its report. Filter to first-party classes
  when reproducing the ratchet figure locally.

- Observation (2026-10-30, EP-M1 coverage repair): a successful SlipCover
  command does not prove the CI ratchet. Filtering its JSON to the same
  first-party paths (`pokie/`, `scripts/`, `tests/`) reproduces the hosted
  92.75% failure exactly. Most missed test lines were multi-line assertion
  messages, evaluated only on failure; the remaining adapter gaps needed public
  boundary controls. Attempt 19 measures 2245/2290 lines (98.0349%) and 188
  passing tests, with no baseline or coverage configuration changes. Production
  and corpus modules cover 915/926 lines (98.8121%); remaining misses include
  typing-only imports and pre-existing scaffold/tool paths. Attempts 16–18
  stopped at lint for empty-sequence style, a missing assertion message, and
  duplicated positive/negative boundary controls; the combined parameter table
  preserves every import case and attempt 19 passes lint. Scope is 4320 net
  Python lines and 38 files outside job directories. Logs:
  `/tmp/pokie-m1-r19-*.out`; numerical evidence:
  `/tmp/pokie-m1-r19-coverage.json`. The existing Git-only audit limitation
  remains. The held review retry must inspect the repaired committed head.

- (2026-10-30, EP-M1 alias conformance) The first normalization repair
  exposed an existing false positive: a pure path's `parent` property was
  treated as another pathlib module member. A permanent positive control
  reproduced it. The checker now inspects direct imported-module members,
  permitting pure path properties while still rejecting the `Path` member in
  `pl.Path.cwd()`. Its source parser is still invoked once per module.

- (2026-10-29, EP-M1 conformance) The coverage property now permanently pins
  the complete inventory and the one-job category boundary, alongside the empty
  corpus example, as INV-COV-1 specifies. Its named filtering example also
  removes the corresponding obsolete Vulture exemption.

- (2026-10-29, EP-M1 review) CodeRabbit CLI 0.9.1 completed review of
  `416b7b9..9a6f14b` and found one repeated reference-declaration diagnostic,
  two architecture-test gaps, and a nested conditional in the independent
  failure/status table. Four red controls reproduced the diagnostic duplicate,
  missing-module vacuity, and two relative-adapter import bypasses. The
  repaired checker resolves relative domain imports, rejecting adapters while
  permitting pure relative imports; it requires every implemented domain
  module. The independent status table now uses a `match` helper.

- (2026-10-29, EP-M1 audit) The current advisory feed rejected the existing
  lockfile versions `certifi 2026.7.22` and `filelock 4.1.1`. The parent agent
  narrowly refreshed these existing transitive dependencies to `2026.10.23` and
  `4.2.4` respectively; no manifest or dependency-set change was needed. The
  lock format revision advanced from 3 to 5 with the installed uv. The
  Git-sourced `df12-python-lints` is separately reported as unauditable through
  PyPI; it is not one of the vulnerable packages. All other gates, including
  134 tests and the coverage command, passed before that dependency repair.

- (2026-10-29, EP-M1 validation) Four sequential full-gate attempts passed
  formatting and type checking. Lint progressed through argument-count,
  assertion-message, and custom-style repairs, then reported two duplicated
  test families in `tests/test_job_corpus_comparison.py` (lines 59–72 and
  78–92). The three-repair iteration tolerance was escalated. The subsequent
  continuation instruction authorized the bounded repair: fold timeout cases
  into the existing parameterized agreement table, preserving the timeout
  control and removing repeated setup. No suppression was added.

- (2026-10-29, EP-M1) Leta has no workspace registered for this linked
  checkout (`No workspace found for current directory`). Bounded source reads
  supplied the model and caller context. The dead-code guard correctly caught
  21 obsolete whitelist entries after policy consumers landed; removing only
  those entries restored its exact-set invariant.

- Observation: Firecrawl research first failed with "Insufficient credits",
  so prior-art pages were read with WebFetch. After credits were restored the
  same day, Firecrawl re-verified the load-bearing sources. Evidence and impact:
  - The POSIX awk specification says input not ending in a newline is read
    as if it did, so it still forms a final record, and that `for (key in
    array)` order is unspecified. It also lets implementations accept
    hexadecimal, infinity, and NaN spellings as numeric strings. This
    confirms the `sorted-lines` comparison and the rule that awk
    alternatives validate numbers with explicit regular expressions.
  - The installed-software list for runner image `ubuntu-24.04` version
    20261004.327.1 has no gawk entry, so CI's `awk` is Ubuntu's default,
    mawk.
  - The pytest-bdd 9.0.0 documentation confirms the `bdd_features_base_dir`
    option, `scenarios()`, Scenario Outline substitution, and
    `target_fixture`.
  - syrupy's README still states "Pytest >=5.1, <9", but the 6.1.1 PyPI
    metadata requires only `pytest>=8.0.0`, and the testing reviewer's
    experiment passed on pytest 9.1.1. The README also describes advisory
    file locks under xdist; the plan keeps the more conservative
    `-n 0` rule for `--snapshot-update` because 6.1.1 warned about it in
    practice.
- Observation: Python's `int(s, 10)` accepts Arabic-Indic digits, digit
  separators, and signs (`٤٢`, `1_000`, `+7`), so the design's `int` adapter
  accepts all three while an awk validator accepts only `+7`. Evidence:
  prototype printed `3 0` (reference) and `1 2` (awk). Impact: the first
  declared divergence and direct Q6 evidence (OBS-05).
- Observation: Python's native `match` statement leaks bindings from a case
  whose guard fails. Evidence: prototype printed `native match leak: -1`.
  Impact: the reference implementation must model the proposed binding
  transaction explicitly; lowering in task 2.1.2 inherits the same obligation
  (OBS-08).
- Observation: a Python script iterating a text-mode file decodes in chunks,
  so an invalid byte on line 2 fails before line 1 is printed. The design says
  only that the reader "yields decoded lines". Impact: the expected output of
  `filter-error-lines/invalid-utf8` rests on a reading the design does not fix;
  recorded as ambiguity OBS-02 for task 1.1.2.
- Observation: `$3.isascii()` is lexically ambiguous because `3.` is a Python
  float literal. Impact: programs write `($9).isascii()`; recorded as OBS-03.
- Observation: CI uses mawk. Evidence: `ubuntu:24.04` resolves `awk` to
  `/usr/bin/mawk` (mawk 1.3.4 20240123); every awk alternative produced the
  same output as GNU Awk 5.3.0.
- Observation: `.gitignore` ignores `*.log`. Impact: corpus inputs are inline
  in `job.toml`; input names such as `app.log` exist only in the temporary
  directory the runner creates.
- Observation: `tomllib` converts `\r\n` to `\n` inside multi-line strings.
  Impact: inputs use single-line escaped strings or hexadecimal.
- Observation: pytest-bdd 9.0.0, syrupy 6.1.1, and Hypothesis 6.169.4 work
  with pytest 9.1.1 on CPython 3.14 under `-n auto`; `bdd_features_base_dir`
  resolves against the root directory, and `target_fixture` works on `given` and
  `when`. syrupy warns that `--snapshot-update` under xdist can corrupt
  snapshot files. Vulture at 60% confidence reports every pytest-bdd step
  function as unused. Evidence: scratch experiment by the testing reviewer.
- Observation: `coverage-main.yml` and `audit.yml` declare
  `python-version: '3.13'` in their `actions/setup-python` step, while
  `pyproject.toml` requires `>=3.14` and `ci.yml` and `act-validation.yml`
  declare `'3.14'`. The coverage workflow's Python is only the default on
  `PATH`; `uv` reads `requires-python` and provisions its own 3.14 interpreter,
  so the test run is 3.14 in every workflow and the corpus's interpreter-
  dependent expectations (the `int` adapter, per-record decoding) are exercised
  on one version. Impact: none for this task, which is why it is recorded as an
  observation and not raised as a blocker. `coverage-main.yml` still runs the
  same `uv run python -m slipcover` command this plan verifies locally.
- **Falsified: the "Ruff 3.14 formatter and Pylint on PyPy 3.12 agree"
  toolchain hypothesis.** Stage A asks for one
  `except (ValueError, TypeError):` handler "to prove the Ruff 3.14 formatter
  and Pylint on PyPy 3.12 agree on its syntax". They do not agree, and the
  disagreement is an exact inversion. Evidence: with the parentheses written,
  `ruff format --check` reports "File would be reformatted" and its proposed
  edit is to *delete* them, because `target-version = "py314"` enables the PEP
  758 rewrite; `pylint` pinned to `pypy@3.12` (`Makefile:37`) then reports
  `E0001: Parsing failed: 'multiple exception types must be parenthesized'`.
  With the parentheses omitted, the reverse holds: pylint rates 10.00/10 and
  Ruff rewrites them back. The two tools cannot both be satisfied by the bare
  form. `PYTHON_TARGETS` is
  `git ls-files --cached --others --exclude-standard '*.py' '*.pyi'`
  (`Makefile:25`), so the oracle is in scope for both gates and cannot be
  excused by path. Impact and resolution: the parenthesized form is pinned with
  a trailing `# fmt: skip` and a comment giving both reasons, which is the
  narrowest escape hatch that satisfies each tool. This is the first such
  suppression in the repository, so it is recorded here rather than passed over
  silently. The underlying cause is the pinned pylint interpreter, not the
  handler: the corpus keeps the parenthesized form because `except` clauses
  with multiple types are ordinary Python, and the PEP 758 shorthand buys
  nothing here. A future change that moves pylint off PyPy 3.12 could adopt the
  shorthand directly and delete the `# fmt: skip`; recorded so that whoever
  does it knows why the comment exists.
- Observation: two lint gates the plan does not name are load-bearing. First,
  `make lint` runs `interrogate --fail-under 100` over every Python target
  (`Makefile:123`), so every function in the harness, including every private
  helper and every dunder, needs a docstring; `RUF067` is ignored only for
  `__init__.py`. Second, the same target runs `DF12_PYLINT`, `AMBRLEAKS`, the
  shared Skylos dead-code and duplication checks, and `lint-actions` in one
  recipe, so any earlier sub-gate that aborts leaves the rest unverified rather
  than passing. Evidence: the first full `make lint` failed at pylint and
  reported five later sub-gates as never having run. Impact: a lint failure
  must be recorded as "these sub-gates are unverified", never as a pass, and
  the gate must be re-run to completion after a fix.
- Observation: `ruff format` under `target-version = "py314"` rewrites
  `except (A, B):` to the PEP 758 `except A, B:`, while `DOC502`
  (`docstring-extraneous-exception`) counts only an exception raised *directly*
  in a function body, so a helper that raises via another function cannot
  document `Raises` at the call site. Evidence: both reproduced in isolation.
  Impact: the loader documents `EvidenceFormatError` once, on `_fail`, and
  describes the malformed values it reports inside each loader's `Returns`
  section instead — the same shape `scripts/action_workflow.py` uses for its
  propagated errors.
- Observation: `pytest-bdd` resolves each step function's annotations eagerly
  through `inspect.signature` when it collects the feature file, so a type-only
  annotation on a step function is evaluated at runtime and its import cannot
  be deferred into `if typ.TYPE_CHECKING:`. Evidence: deferring the import in
  `tests/test_job_corpus_scenarios.py` raised
  `NameError: name 'process_runner' is not defined` from a scenario that had
  otherwise passed. Quoting the annotation is not available either, because
  Ruff's `UP` rules flag it as `quoted-annotation`. Impact: the one deferred
  import in the step module carries a targeted
  `# ruff: ignore[typing-only-third-party-import]` with the reason inline.
- Observation: `ty` reports 15 diagnostics against the first `toml_jobs.py`
  draft, of which 13 stem from two causes: `_fail` lacked a `NoReturn`
  annotation, so the checker could not see that the `isinstance` guards
  terminate, and the `_member`/`_members` type parameter was bounded by
  `model.Failure` while the functions are also called with `QuestionId`,
  `CaseTag`, `JobCategory`, `Comparison`, `ObservationKind`, and
  `EvidenceStatus`. Bounding it by `enum.StrEnum`, the shared supertype,
  removes the nine-member union that had been written to fix it. Impact:
  recorded because a reviewer reading only the final code cannot see that the
  narrow bound was ever wrong, and the same mistake is easy to repeat.
- **Falsified: the mitigation this plan's own Risk entry relies on.** The
  `Risks` entry for the strict lint stack rejected "unread model fields" on the
  grounds that "every model field is read by policy or the report". That is
  untrue in two different ways, and the `dead-code` gate reports 69 findings
  once Ruff, Interrogate, Pylint, and DF12_PYLINT pass. (a) The 47 `StrEnum`
  members are a *wire format*: a member is reached when a `job.toml` string
  names it, through `toml_values._member`, which calls `enum_type(text)`.
  Constructing a member from text is a runtime lookup, so no consumer that
  EP-M1 through EP-M5 adds can ever make Vulture see it. (b) The 19 dataclass
  fields and the `RegisterEntry` class are genuinely premature: `policy.py` and
  `report.py` read fields by attribute, which does clear Vulture, so those
  findings would have resolved on their own. Evidence: `Failures.RED`-style
  probes showed that a literal `Colour.RED` expression clears a member, while
  construction, keyword construction, and iteration all leave it reported; a
  `Thing(title=..., reason=...)` construction leaves every field reported,
  while an attribute read clears them. Impact and resolution: the permanent
  cases cannot be fixed by waiting, so the plan needs a mechanism the model
  cannot provide. Two candidate mechanisms were tested and rejected: dotted
  `ignore_names` entries (`"Colour.RED"`) match nothing, and bare names
  (`"RED"`) would exempt every same-named symbol repository-wide. The
  resolution is Vulture's own documented mechanism, a scanned whitelist module
  at `tests/job_corpus/vulture_whitelist.py`, written as tuple assignments of
  real attribute access so that `ty` fails the build if a whitelisted name is
  renamed or deleted. A stale whitelist would silently exempt dead code, so
  `tests/test_job_corpus_dead_code.py` closes the loop: it re-runs Vulture with
  the whitelist excluded and asserts the two name sets are *equal*, failing on
  an entry Vulture no longer reports as well as on a reported name the
  whitelist omits. That makes the list self-clearing as later milestones land
  their consumers. Both directions were falsification-tested: adding
  `model.Failure.NONE` and deleting `model.Failure.GUARD` each fail the guard
  with the offending name printed. A third hazard was found while writing the
  guard: Vulture matches by *name*, not by scope, so the guard's own local
  variable `owner` masked `RegisterEntry.owner` and made the entry look stale;
  the locals are now named `declaring` and `classes` to keep the scan honest.
- **The strict pylint budget bounds how many fixtures a test can take.**
  `pyproject.toml` sets `max-args = 4` and `max-positional-arguments = 4`, and
  pytest fixtures cannot be keyword-only without the fixture name changing, so
  a test can take at most two injected fixtures on top of its `parametrize`
  values. Resolving the review finding that
  `tests/test_job_corpus_alternatives.py` duplicated the shared session
  fixtures pushed `test_alternative_agrees_or_declares_divergence` to five
  parameters and failed the `pylint` sub-gate with `R0913`/`R0917` at 9.98/10,
  aborting the lint recipe and leaving seven later sub-gates unrun. The
  resolution was not to bundle the fixtures into a composite or a dataclass:
  `process_runner_instance` is *constructed from* the `awk_executable` fixture
  in `tests/conftest.py`, so the runner already carries the resolved
  interpreter as the documented ``awk_executable`` attribute. Reading it there
  satisfies the review, keeps the test at four parameters, and makes the skip
  precondition provably consistent with the run it guards, because both come
  from one object. Impact for later milestones: when a test seems to need more
  fixtures than the budget allows, first check whether one of them already
  carries the value in question before introducing an abstraction to bundle
  them. The same constraint applies to any helper added to `tests/`.
- **The CI coverage command is deliberately not statically resolvable.**
  `slipcover` is not declared in `pyproject.toml` — the command is
  `uv run --with 'slipcover' python -m slipcover ...`, so the dependency is
  supplied at invocation time and `uv run --no-sync` suppresses exactly that
  provisioning, failing with `No module named slipcover`. Recorded because the
  failure looks like a missing repository dependency and invites the wrong fix
  (adding `slipcover` to the `dev` group); the plan's own concrete-steps
  section already states the correct form and explains why `uv tool run` also
  fails (its isolated environment cannot import `pytest`).
- **A runner bug that no committed case could expose.** The second review round
  found that `_materialize` selected its standard-input bytes with
  `if resolved == ["-"]`, which fires only for a lone `-` operand. Two silent
  paths followed from that. A case naming *no* operand (`operands = []`) — the
  convention `reference.py`'s own docstring documents, since it reads
  `sys.stdin` when given nothing — fed the program empty input, so the oracle
  reported `0 0` for a one-record input instead of `1 0`: a plausible count
  that a reader would attribute to the input rather than to the harness. A case
  combining `-` with file operands fed the first input and silently ignored the
  rest. Neither was reachable from the committed corpus, because
  `validate-user-records` names its operand and nothing yet uses
  `operands = ["-"]` — the plan's first stdin case arrives in EP-M3. Impact:
  this is the failure mode the harness exists to prevent, a wrong result that
  looks like a finding about pokie. The rule now lives in `_materialize`: no
  operands or a lone `-` means standard input and requires exactly one input,
  `-` mixed with file operands is refused, and any other operand must name a
  listed input. `tests/test_job_corpus_runner.py` pins all of it against the
  real oracle, red-first — the two failing cases were observed before the fix
  (`0 0` and no exception where one was required) and pass after it. The
  general lesson, recorded because EP-M3 adds the stdin cases: a case added
  later can exercise a runner path that no earlier case does, so the runner's
  operand rules deserve direct unit tests rather than coverage that arrives
  only when a job happens to need them.
- **Three silent-wrong-answer classes in one function, none found by a gate.**
  The round-3 review found two more instances in `_materialize`, beside the
  stdin bug above, and all three share a shape: the runner does something
  plausible instead of refusing, and the corpus reports it as a result. An
  input name that is a path rather than a bare file name would write outside
  the run's temporary directory — `pathlib`'s `/` discards the left operand
  when the right is absolute, so `name = "/etc/passwd"` writes exactly there,
  and that is the constraint the plan states in `Constraints`. A name used
  twice collapsed in the name-to-bytes mapping, the dict comprehension keeping
  the last, so an operand could be fed bytes the case never selected for it.
  Both are unreachable from today's corpus, which declares one input per case
  with a plain name, which is precisely why no gate could have caught them.
  Impact for the remaining milestones: reachability from the committed corpus
  is not evidence that a harness rule is sound, because EP-M3 adds cases and
  the corpus is the input. The runner now refuses both through
  `_inputs_by_name`, with `INV-RUNNER-1` making the refusals an obligation
  rather than incidental behaviour. The cost of refusing is that a genuinely
  useful future capability — a case selecting a file in a subdirectory — needs
  a deliberate change here rather than happening by accident; that trade is
  taken knowingly, since a nested file can be given a flat name just as well,
  while a silent escape cannot be recovered from.
- **A guard is only a guard if it survives its own invocation.** The round-4
  review found the dead-code guard resolving Vulture's printed paths against
  the caller's directory. Vulture runs with `cwd=REPO_ROOT` and therefore
  reports `tests/job_corpus/model.py`, so `cd tests && pytest` died with
  `FileNotFoundError` instead of reporting whitelist disagreement. Nothing in
  the repository invokes pytest that way — `make test` and every workflow run
  from the root — so this was latent rather than broken, and it is recorded as
  latent rather than dressed up as an incident. It is still worth fixing on its
  own terms: the failure a reader would meet is a missing file, which points
  away from the whitelist the guard exists to check, and this plan's own
  obligations are the reason the guard runs at all. The one-line anchor is
  pinned by a test that changes directory and requires the same findings, so
  the property is stated rather than incidental. The broader lesson for EP-M1
  onward, where the domain modules are pure and cwd-independent by
  construction: an adapter or test that reads a repository path holds an
  implicit assumption about where it was started, and that assumption is
  cheapest to state in a test at the moment it is noticed.

- **A type-blind comparison is not a type check, and Python's numeric equality
  hides the difference.** The round-5 review found `schema != SCHEMA_VERSION`
  admitting `schema = true` and `schema = 1.0`. The severity is easy to
  underrate because both spellings are "almost right" and the loader looks
  strict: it does reject `"1"` and `2`, so the two coercible spellings were the
  *only* malformed ones it let through, which is worse than admitting several —
  a reader seeing three rejections concludes the check works. `True == 1` and
  `1.0 == 1` are the whole mechanism, and they make a `==` against an integer
  constant a value comparison that silently loses the type. The general rule
  for the rest of this task: where the schema names an integer, the loader must
  establish the type before comparing, because every constant it compares
  against is itself a number. The inverse also holds and is why this was not
  caught earlier — the plan's own `exit_status` field never exposed it, since
  `_load_expected` already routed through a helper that checks
  `isinstance(value, bool)` explicitly; only the schema version took the
  shortcut. That helper was named `_status` after its first caller, so a second
  caller reading a version number made the name read wrong at the call site; it
  is now `_integer`, which is what it returns, and its docstring states why the
  shape of the check is the substance rather than a formality.

- **A gate list is ordered, and a fixing step cannot come after the check it
  fixes.** The round-6 review found the `Concrete steps` block running
  `make check-fmt` and then `make fmt`. It reads as a harmless pair — both are
  formatting gates, so surely the order does not matter — but `make fmt`
  rewrites tracked files, so the logged `check-fmt` result describes the tree
  *before* the rewrite, and the tree that gets committed is one nothing has
  checked. Anyone following the plan would either log a result that does not
  apply or re-run the check to find out, which is exactly what the block exists
  to spare them. The same shape appears whenever a documented sequence mixes a
  mutating target with its verifying twin: `fmt` before `check-fmt`, and by the
  same argument any future "generate then diff" pair needs the generator first.
  This is the second finding about the plan's own verifiability rather than the
  code, after the round-1 stale line citation, and both were invisible to every
  gate — no gate reads `docs/execplans/`, which this task's gate inventory
  confirms by grep. The obligation that follows: since the plan cannot be
  checked by CI, its commands have to be right by review, and a reviewer
  reading a sequence should ask what each step does to the tree rather than
  only whether the target passes.

- Observation (2026-10-31, rebase onto `main`): `main` had advanced to
  `f4f4278` and had repinned the shared coverage action from `18bed1ca` to
  `5a99aed7`. The new revision still accepts `baseline-python-file`, still
  hashes the configured baseline paths into the cache version, and adds the
  Python major.minor to the key (`ratchet-baseline-<os>-py<major.minor>-...`),
  so the bootstrap reset still works. `main` also deleted
  `.github/scripts/update_codescene_sha.js` and its Node integration test, so
  the rebase drops that test; the merge otherwise keeps both sides' additions to
  `tests/test_workflow_contracts.py`. The reviewed tree and the merged tree
  therefore differ only in documentation, workflow pins, and that deleted test,
  and the first-party coverage figure moved from 2245/2290 to 2249/2294 lines
  (98.0384%) because the removed test was fully covered.

- Observation (2026-10-31, hosted assessment): two independent normalizations
  were hiding the same prohibited representation. TOML itself normalizes
  physical CRLF to LF inside a multiline string, so a `text` input authored
  that way reaches `_contents` as clean text; and `Path.read_text` opens in
  universal-newline mode, so `load_jobs` had erased the CR before `tomllib`
  ever saw the document. Either alone would have defeated the check, which is
  why the repair needed both a raw-source scan and a `newline=""` read. The
  general lesson for evidence loaders: a check on decoded values cannot police
  an encoding rule that decoding destroys; the last representation that still
  holds the distinction is the bytes on disk.

- Observation (2026-10-31, hosted assessment): the repository carried two
  comparison policies. `comparison.evaluate_agreement` already rejected
  timeouts and honoured `implementation.comparison`, but the end-to-end sweep
  re-implemented the judgement with exact-byte equality, so the pure policy's
  unit tests could pass while the sweep enforced something weaker. A duplicate
  policy is not a harmless copy when the copy is the one that runs against the
  corpus.

## Decision log

- Decision (2026-10-30, coverage baseline bootstrap): re-base the Python
  coverage ratchet to this branch's measured coverage instead of holding the
  scaffold-era 98.88%. The owner requested this explicitly: the old baseline
  was measured on a near-empty `main`, so it never described the harness, and
  the ratchet never lowers itself. This is a baseline re-base through the
  shared action's supported cache-reset path (a new versioned baseline path),
  not a tolerance change: `RATCHET_TOLERANCE_PP` stays at 1.0, no coverage
  setting changed, and the harness branch coverage was repaired first. The new
  figure is the achieved measurement, not a relaxation that hides gaps.

- Decision (2026-10-30, EP-M1 coverage repair): preserve the coverage baseline
  and include every first-party Python file. Precompute assertion diagnostic
  strings without changing their predicates, so passing tests execute the
  diagnostics too. Bring forward bounded EP-M2 loader and runner rejection
  controls through their public interfaces: malformed documents retain exact
  path/key diagnostics; byte inputs retain their representation; real child
  processes exercise environment, shell arguments, timeout, and unsupported
  implementation handling. EP-M2's remaining report and scenario work stays
  open. The owner authorized these meaningful controls within the 4800-line
  tolerance. No dependency, coverage setting, or product code changes.

- Decision (2026-10-30, EP-M1 sixth review): normalize pathlib module aliases
  during attribute inspection. The review's alias-rejection alternative would
  also reject valid `PurePosixPath` usage, so the owner selected normalization
  after considering both conflicting suggestions. Controls demonstrate that
  `pl.Path.cwd()` is rejected and `pl.PurePosixPath('example')` is accepted.

- Decision (2026-10-29, EP-M1 third review): divergence findings consistently
  use `str(script.path)` as their subject. The loader's `_corpus_path` already
  yields paths such as `jobs/example/reference.py`, so prepending `job_id`
  would duplicate the job component. This resolves the overlapping review
  suggestions while retaining unambiguous, corpus-relative script identity.

- Decision (2026-10-29, EP-M1 second review): the owner approved splitting
  register and evidence validation into the pure `register_policy.py` feature
  module. `policy.py` preserves the approved public API by re-exporting those
  functions. The split accommodates complete public parameter documentation
  within the 400-line limit. The developers' guide records scope and reuse; the
  architecture test requires the new module and checks its imports.

- Decision (2026-10-29, EP-M1): findings use a stable kind, corpus-relative
  subject, and diagnostic message. `AuditReport` keeps its contract verdict
  separate from evidence defects: missing coverage does not manufacture a
  contract contradiction. These types and policy helpers are internal to the
  corpus harness and are not reusable product validation APIs. A timeout is
  always an unexpected difference, including on a declared divergence, because
  it supplies no evidence of a language difference.

- Decision: represent each job as a directory under `tests/job_corpus/jobs/`
  holding `job.toml`, `program.pokie`, `reference.py`, and, where useful,
  `alternative.awk` and `alternative.sh`. Rationale: `tomllib` needs no new
  dependency; separate script files keep Python, awk, and shell readable and
  let Ruff, `ty`, and Interrogate check the reference scripts as real code;
  `docs/repository-layout.md` reserves `tests/` for language fixtures.
  Date/Author: 2026-10-15, planning agent.
- Decision: the Python script that defines expected outcomes is a
  `reference` implementation that deliberately models proposed pokie semantics
  (per-record decoding, binding transactions, failure prefixes), not an
  "ordinary user script". Awk and shell alternatives are independent
  implementations whose disagreements must be declared. Rationale: two
  implementations in different languages make a wrong expectation hard to hide,
  while separating the oracle from user-facing alternatives keeps roadmap task
  5.2.2's comparison honest (panel finding). Date/Author: 2026-10-15, planning
  agent after panel review.
- Decision: keep a pure domain core and a single port, `ProgramRunner`,
  instead of separate source ports, a service layer, and three adapters.
  Loading uses plain functions composed in `tests/conftest.py`. Rationale: the
  panel showed the extra ports had one adapter each and no stand-in
  implementation, which is the over-abstraction that
  `docs/complexity-antipatterns-and-refactoring-strategies.md` warns about. The
  runner is a real seam: task 2.1.3 adds a pokie runner. Date/Author:
  2026-10-15, planning agent after panel review.
- Decision: failure categories mirror `docs/design-contracts.md` §4 Table 2
  (`none`, `static`, `initialization`, `input`, `guard`, `adapter`, `action`,
  `end`, `broken-pipe`), with the invariant that `none` implies status 0,
  `static` implies status 2, and every other category implies status 1.
  Rationale: tasks 2.2.2 and 2.2.3 need targets for every row. Date/Author:
  2026-10-15, planning agent after panel review.
- Decision: record contract tensions as typed `observations`
  (`contradiction`, `ambiguity`, `ergonomic-smell`, `host-divergence`) in
  `job.toml`. The audit derives a verdict (`proceed` or `revise-contracts`), and
  `docs/job-corpus.md` must mention every observation identifier. Rationale:
  the phase 1 idea needs an explicit go/no-go output to task 1.1.2, not notes
  buried in data. Date/Author: 2026-10-15, planning agent after panel review.
- Decision: the decision register is a Markdown table in
  `docs/decision-register.md` between HTML comment markers, parsed by a test
  loader. Rationale: it is a governance document the project owner edits, so
  one authoritative copy belongs in `docs/`. Date/Author: 2026-10-15, planning
  agent.
- Decision: every question's decision owner is the project owner, `@leynos`,
  following the MADR split between decision-makers and those who produce
  evidence. The register adds "decide before" and an interim default so an
  owner of everything still conveys when and what. Q1 and Q8 carry an explicit
  `gap` where no roadmap task produces the evidence. Rationale: the project
  owner is the only established role; Q8 itself asks who else should hold
  authority. Requires confirmation at plan approval. Date/Author: 2026-10-15,
  planning agent after panel review.
- Decision: ADR 0004 records only the corpus schema and the reference and
  divergence model; the register format and module boundaries go in the
  developers' guide. Rationale: the documentation style guide asks for one
  decision per ADR, and later tasks depend on the schema. Date/Author:
  2026-10-15, planning agent after panel review.
- Decision: reject the "executable Markdown corpus" alternative (fenced
  program, input, and expected-output blocks in `docs/job-corpus.md`).
  Rationale: it removes duplication and would serve 5.2.2's requirement that
  published examples execute from Markdown, but it loses Ruff, `ty`, and
  Interrogate coverage of reference scripts and cannot represent invalid UTF-8
  or unterminated lines without sidecar files. Revisit at 2.2.3, when runnable
  guides become a requirement. Date/Author: 2026-10-15, planning agent after
  panel review.
- Decision: `dead-code` findings that the corpus cannot resolve are handled by
  a scanned whitelist module, `tests/job_corpus/vulture_whitelist.py`, rather
  than by Vulture `ignore_names` entries or inline `# noqa: vulture` comments.
  Rationale: dotted `ignore_names` entries (`"Colour.RED"`) match nothing, and
  bare ones (`"RED"`) would exempt every same-named symbol repository-wide,
  which the `Constraints` section's stance against weakening gates rules out.
  The whitelist is ordinary source that `ty` type-checks, so a renamed or
  deleted model member breaks the build rather than silently rotting the
  exemption, and `tests/test_job_corpus_dead_code.py` asserts the whitelist and
  Vulture's own findings are equal sets so an entry is deleted the moment its
  consumer lands. Date/Author: 2026-10-15, implementation agent at EP-M0.
- Decision: the three added development dependencies gain upper bounds —
  `pytest-bdd>=9.0.0,<10`, `syrupy>=6.1.1,<7`, `hypothesis>=6.169.4,<7` — and
  the three places in this plan that named the bare lower bounds are updated
  with them. Rationale: every other entry in the `dev` group is either exactly
  pinned (`ruff`, `pylint`, `ty`, `vulture`, `yamllint`, `cyclopts`) or
  lower-bounded (`pyyaml`), and `docs/developers-guide.md` states that pinned
  tools are bumped deliberately with all locations updated together. A bare
  lower bound on a test-framework dependency lets a future major release change
  the harness between two otherwise identical runs, and the `syrupy` case is
  concrete: its README still declares `Pytest >=5.1, <9` while 6.1.1's metadata
  allows `pytest>=8.0.0`, so the ecosystem's own compatibility statements are
  not a reliable guide. Deviation note: this refines a version string the plan
  specified, it does not change scope, dependency choice, or any constraint —
  `Constraints` already names exactly these three packages as the only
  permitted additions. `uv lock` changed three specifier lines and no locked
  version, so today's environment is unaffected. Date/Author: 2026-10-16,
  implementation agent after CodeRabbit review round 2.
- Decision: an input name must be a bare file name and must be unique within
  its case; both are refused with `EvidenceFormatError` rather than handled.
  Rationale: the name is the key mapping an operand to bytes and the path
  component inside the run directory, so a path-like name escapes the temporary
  directory and a duplicate silently makes the mapping ambiguous. Neither is
  reachable from the current one-input-per-case corpus, so the rules bind
  future evidence, not today's. The alternative — accepting a nested name and
  flattening it for the run — was rejected because the operand and the file
  would then disagree about which file the case selected, which is the same
  class of silent wrong answer. Deviation note: this narrows what `job.toml`
  may express relative to the plan's `Corpus specification`, which does not
  discuss input names; no committed case is affected, and a case needing a
  nested file can use a flat name. Date/Author: 2026-10-16, implementation
  agent after CodeRabbit review round 3.
- Decision: every integer the `job.toml` schema reads is checked for type
  before it is compared, through one shared `_integer` helper that rejects
  booleans and non-integers; no call site compares a raw TOML value against an
  integer constant. Rationale: Python makes `True == 1` and `1.0 == 1`, so a
  bare `!=` against an integer constant accepts a boolean or float spelling of
  the same value — the loader's strictness is then a property of which types
  happen to be compared rather than of the check. The helper's earlier name,
  `_status`, described its first caller (`exit_status`) rather than its job, so
  the schema version's arrival as a second caller made the name read wrong
  where it is used; it is `_integer` now. `_fail`'s location for the version
  check is unchanged, so the diagnostic a malformed file produces still names
  the file and the `schema` key. Date/Author: 2026-10-16, implementation agent
  after CodeRabbit review round 5.
- Decision: on the 2026-10-31 rebase, adopt `main`'s newer dependency pins
  (`filelock` 4.2.5 and the `certifi` bump) and workflow shape
  (`generate-coverage` at `5a99aed7`, `UV_PYTHON: '3.14'`,
  `publish-artefact: 'false'`, and the CV-005 contract step) rather than
  replaying the branch's superseded bumps, and add only `baseline-python-file`
  to both ratchet steps. Rationale: the branch's security bumps are subsumed by
  `main`, and the CV-005 check compares the two coverage selections field for
  field, so both workflows must carry the same inputs. The baseline reset is
  unaffected because the new action revision still keys its cache version on
  the configured baseline paths. The reduced test count is the CodeScene helper
  test that `main` deleted with the helper; no corpus test was removed.
  Date/Author: 2026-10-31, implementation agent after the integration rebase.
- Decision (2026-10-31, repair-round gates): record the loader's two
  single-call sites as a reasoned duplication exception instead of extracting a
  helper. The shared gate flags `tests/conftest.py` and
  `tests/test_job_corpus_toml.py` for one identical expression,
  `toml_jobs.load_jobs(...)`: the session fixture every corpus test consumes,
  and the test proving an unreadable document is reported. No logic is shared,
  and a helper wrapping a single call would add an indirection that names
  nothing the loader's public API does not already say. The entry in
  `[[tool.duplication_gate.allow]]` names both files and the reason; it
  silences a family only when every location in that family lies in those two
  files, so a copy elsewhere still blocks. Date/Author: 2026-10-31,
  implementation agent after the scrutineer's gate run.
- Decision (2026-12-19, declared divergence outcomes): a declared divergence
  states the alternative outcome it expects, encoded as `stdout` or `hex` and
  `exit_status`, and `comparison.evaluate_agreement` accepts only that outcome
  on a declared case. Rationale: accepting any non-timeout difference let an
  awk crash with empty output and status 2 satisfy a `python-int-spellings`
  declaration that specifies `1 2` and status 0. Timeouts, crashes, unrelated
  outputs, and stale agreement now all fail, and each mismatch names the
  declared outcome in its diagnostic. Date/Author: 2026-12-19, implementation
  agent after hosted assessment `PLAN-1-1-1-20261219-02`.
- Decision (2026-12-19, user-record oracle input failures): the
  `validate-user-records` reference catches `UnicodeDecodeError` and reports
  `input error: invalid UTF-8` with status 1, matching the other ten reference
  oracles and the developer guide's reference convention. Rationale: an invalid
  byte after valid records otherwise escaped as a traceback, which is neither
  the documented prefix nor a classified input failure; a synthetic subprocess
  control covers `user=ada uid=42\n\xff\n` without adding a corpus case.
  Date/Author: 2026-12-19, implementation agent after hosted assessment
  `PLAN-1-1-1-20261219-02`.
- Decision (2026-12-19, shell pipeline failure propagation): the
  `aggregate-status-counts` shell alternative captures each stage's output and
  checks its status separately instead of relying on a pipeline's final status.
  Rationale: POSIX `sh` has no `pipefail`, so a first `awk` that printed `200`
  and exited 2 could be turned by later stages into the declared `200 1`
  aggregate with status 0; the new control exercises that partial output
  failure. Date/Author: 2026-12-19, implementation agent after hosted assessment
  `PLAN-1-1-1-20261219-03`.
- Decision (2026-12-19, POSIX byte filter): the `filter-error-lines` shell
  alternative reads operands through POSIX `od` and rebuilds matching records
  with POSIX `printf` octal escapes instead of using `grep -a`, `mktemp`, or
  `sed`. Rationale: shell variables cannot retain NUL bytes, and non-POSIX
  binary options plus a temporary file conflicted with the POSIX-only
  convention and the runner's containment boundary. The byte filter keeps NUL
  bytes, needs no temporary file, and propagates `od` and `printf` failures.
  Date/Author: 2026-12-19, implementation agent after hosted assessment
  `PLAN-1-1-1-20261219-11`.
- Decision (2026-12-19, reference oracle opening failures): all eleven
  reference oracles catch `OSError` while opening or reading operands and
  report it as an `input error:` diagnostic with status 1 before printing a
  final aggregate. Rationale: a missing or unreadable operand otherwise escaped
  as a traceback, contrary to the developers' guide's failure-category
  convention; the control supplies a valid then a missing operand so no final
  aggregate may be printed. Date/Author: 2026-12-19, implementation agent after
  hosted assessment `PLAN-1-1-1-20261219-03`.
- Decision (2026-12-19, owner adjudication and compensating controls): the
  project owner accepted the EP-M2 and EP-M3 red-first process deviation and
  the compensating verification recorded under `Artefacts and notes`. The
  original red-first executions remain unrecorded and are not reconstructed;
  the controls establish current test sensitivity to the stubbed renderer,
  absent register markers, and stub reference output.
- Decision (2026-12-19, OBS-03 reconciliation): assign OBS-03 to Q6, matching
  `tests/job_corpus/jobs/filter-server-errors/job.toml`, `docs/job-corpus.md`,
  and the authoritative Q5/Q6 rows of `docs/decision-register.md`, and
  confirmed by the project owner. The stale Q5 prose in the register and this
  plan's register summary are corrected to remove OBS-03 from Q5 and include it
  under Q6. Date/Author: 2026-12-19, implementation agent after hosted
  assessment `PLAN-1-1-1-20261219-01`.

## Outcomes & retrospective

EP-M2 through EP-M5 completed the corpus on 2026-12-18, and the formal-review
repairs of 2026-12-19 superseded its inventory. The ten remaining jobs now sit
beside `validate-user-records`, giving eleven jobs and twenty-three cases with
exact expected outcomes, seven declared job/case divergence pairs, and
OBS-01–OBS-09. The repository audit reports `proceed` with no findings across
the register and roadmap checks, and the Phase 1 findings document states the
hand-off to task 1.1.2. The committed snapshot tests pin both report variants.

The full sequential gate set passed on the final assessed-incomplete candidate
and again after each assessment repair round, including the latest assessment's
shell-pipeline and opening-failure repairs, the formal-review repairs, the
assessment-11 POSIX byte-filter repair, the pre-merge repairs for explicit
shell inspection outcomes and the missing-operand control, and the
assessment-13 substitution-masking repair, the assessment-14 module-size
repair, the formal-review word-boundary, step-module split, and documentation
repairs, and the property-test repair for the refreshed CodeRabbit pre-merge
check: `make fmt`, `make check-fmt`, `make lint` (all ten sub-gates, Pylint
10.00/10, Interrogate 100%, duplication gate 37 allowed families),
`make typecheck`, `make test` (509 passed, 2 snapshots), `make markdownlint`
(including `make spelling`), `make nixie`, `make audit`, `make validate`,
`make test-workflow-contracts`, `make build`,
`cs delta 3b351d5 --error-on-warnings`, and the CI coverage command:

```bash
uv run --with slipcover python -m slipcover --branch --xml --out coverage.xml \
  -m pytest -q -n auto
```

The coverage run passed 509 tests; first-party lines 4716/4833 = 97.58%, within
the one-point tolerance of the 98.04% baseline. The mawk container runs
reported 30 passed and 26 deselected for the alternatives file, 76 passed for
the controls, normalization, and shell filter controls files, and the
normalization and substitution files pass under the same mawk environment. The
candidate changes 97 files in total; outside `tests/job_corpus/jobs/` it
changes 52 files, including 32 Python files with 4,157 net Python lines, inside
the 92-file and 9,600-line ceiling.

EP-M1 supplies the pure validation and comparison core with independent
property models, exhaustive failure/status controls, reference diagnostic
checks, and an AST architecture test. Full-gate attempt 15 passed with 155
tests, but hosted CI subsequently exposed a 92.75% coverage result below the
unchanged ratchet. The repair adds public loader and runner boundary controls
and executes existing assertion diagnostics on passing paths. Its intermediate
187-test diagnostic reached 97.85%; full sequential attempt 19 now passes 188
tests and measures 2245/2290 project lines (98.0349%), above the unchanged
97.88% floor. The local CodeRabbit CLI review completed on 2026-10-31 and
reported two docstyle findings, both fixed; EP-M1 is accepted. The merge
candidate rebases onto `main` `f4f4278`, where the full gate set and the CI
coverage command pass again with 194 tests and 2249/2294 first-party lines
(98.0384%). That plateau was superseded on 2026-12-18 when EP-M2 through EP-M5
delivered the remaining corpus content, document adapters and scenarios,
reports, and the decision register; roadmap 1.1.1 is now checked.

The ratchet baseline is now bootstrapped from this branch: the committed
`.coverage-baseline-v2.python` holds `98.04`, re-measured on the rebased
candidate (it held `98.07` before integration), replacing a scaffold-era 98.88%
figure that lived only in the shared action's cache, and both ratchet workflows
name it. The value matches the branch measurement of 2249/2294 first-party
lines (98.0384%) with 194 passing tests, and the hosted ratchet computes the
same figure from the same command.

### Current validation record

The 2026-12-19 candidate completes EP-M2–EP-M5, its assessment repairs, the
owner-accepted red-first deviation record, the OBS-03 reconciliation, declared
divergence outcomes, the user-record input-failure classification, shell
pipeline failure propagation, reference opening-failure classification, the
formal-review repairs, the assessment-06 CRLF-normalization and
quoted-substitution repairs, the assessment-07 comment-in-substitution repair,
the assessment-08 CRLF-control parameterization, the probe-marker collision
fix, the assessment-11 POSIX byte-filter repair, the pre-merge repairs for
explicit shell inspection outcomes and the missing-operand control, the
assessment-13 substitution-masking repair, the assessment-14 module-size
repair, the formal-review word-boundary, step-module split, and documentation
repairs, and the property-test repair for the refreshed CodeRabbit pre-merge
check, with **509 passed** tests and two passing snapshots, and first-party
coverage of 4,716/4,833 lines (97.58%). The sequential gate logs are under
`/tmp/fmt-pokie-1-1-1-complete-job-corpus.out`,
`/tmp/check-fmt-pokie-1-1-1-complete-job-corpus.out`,
`/tmp/markdownlint-pokie-1-1-1-complete-job-corpus.out`,
`/tmp/lint-pokie-1-1-1-complete-job-corpus.out`,
`/tmp/typecheck-pokie-1-1-1-complete-job-corpus.out`,
`/tmp/nixie-pokie-1-1-1-complete-job-corpus.out`,
`/tmp/audit-pokie-1-1-1-complete-job-corpus.out`,
`/tmp/validate-pokie-1-1-1-complete-job-corpus.out`,
`/tmp/test-workflow-contracts-pokie-1-1-1-complete-job-corpus.out`,
`/tmp/build-pokie-1-1-1-complete-job-corpus.out`,
`/tmp/coverage-pokie-1-1-1-complete-job-corpus.out`,
`/tmp/test-pokie-1-1-1-complete-job-corpus.out`,
`/tmp/mawk-pokie-1-1-1-complete-job-corpus.out`,
`/tmp/mawk-shell-pokie-1-1-1-complete-job-corpus.out`, and
`/tmp/cs-pokie-1-1-1-complete-job-corpus.out`. The duplication gate passed with
37 allowed families: the existing `tests/conftest.py` /
`tests/test_job_corpus_toml.py` loader call, the standalone reference scaffolds'
`iterate_records` helpers, their operand loops, a lazy multi-file operand
reader shared in shape by three updated references and `validate-request-ids`,
their `-I` import headers, and their repeated `OSError` and
`UnicodeDecodeError` input-failure handling. The reference scripts are
independent oracles launched with `python -I`; sharing a harness module would
let the oracle and the implementation under test diverge from the same edit.
The mawk command needed `git` installed in the disposable container
(`apt-get update -qq && apt-get install -y -qq git`) because the uv image has
none and project dev dependencies resolve from GitHub; the test invocation was
otherwise exactly the plan's command.

The 194-test measurement below is the historical acceptance evidence for the
rebase onto `f4f4278` and is retained as history; it is not a claim about the
current candidate. The candidate reviewed on 2026-11-01 is `7a6285b`, and the
tree that records its repairs is gated as one candidate: all ten sequential
gates pass (`check-fmt`, `lint`, `typecheck`, `test`, `markdownlint` including
spelling, `nixie`, `audit`, `validate`, `test-workflow-contracts`, and
`build`), with `make test` reporting **237 passed** in 8.08 seconds, and with
`lint` reporting `interrogate` at 100%, `pylint` at 10.00/10, and clean
`skylos`, duplication, `actionlint`, and `yamllint` results. Evidence: the
scrutineer's per-target logs under
`/tmp/GATE7-<target>-1-1-1-establish-the-representative-job-corpus-and-decision-register.out`.
The earlier evidence for `06291f3` (232 passed, `/tmp/GATE2-*`) and the
Markdown re-runs for its plan edits (`/tmp/GATE4-*`) are retained as history
for those candidates, not as claims about this one. The Markdown gates were
re-run after the plan edits below and are green.

The file-count and net-line budget was re-measured on this tree with
`git diff --numstat f4f4278 -- '*.py' ':!tests/job_corpus/jobs/**'`: 26 Python
files and 4,797 net Python lines, against limits of 92 files and 4,800 lines.
The five lines gained over `7a7cd92` restore prose the docstring condensation
had dropped without replacing: why `awk_version` closes standard input, the
worked example in `ProcessRunner.run`, that method's `ObservedOutcome`
description, and the `OBS-010` example in `find_undocumented_observations`.
Those gains are offset by rendering the `test_outcome_comparison` table through
`_Observed` and `_Mode` shorthands, which puts every row on one line.

## Context and orientation

The repository is a Python 3.14 project managed by `uv`. The package `pokie/`
holds only a scaffold `hello()` function. The language exists only as documents:

- `docs/terms-of-reference.md` defines goals G1–G5 (§6.1), success criteria
  (§7 Table 3), assumptions (§8.2 Table 4), and open questions Q1–Q8 (§9 Table
  5). §9 states "Owners are unassigned unless stated. Roadmap task 1.1.1
  assigns decision owners".
- `docs/pokie-design.md` is the proposed technical design: §3 syntax and
  lexing, §4 records, fields, lifecycle, and control transfer, §5 captures and
  cases, §6 adapters, §9 failures, §10 verification, §11 deferred scope.
- `docs/design-contracts.md` is canonical where it disagrees with the design.
  §1 holds the only worked example (the user-record program printing `1 2`), §3
  the adapter catalogue (`digits`, `hexstr`, `int`, `float`), and §4 the
  command-line interface (CLI) contract with exit statuses in Table 2.
- `docs/context.md` defines vocabulary (record, field, capture, rule, case,
  guard, adapter, binding) and the evidence statuses `Established`,
  `Agreed basis`, `Assumption`, `Proposed contract`, `Open question`, and
  `Deferred`.
- ADRs 0001–0003 (`docs/adrs/adr-000n-*.md`) are all `Proposed`.
- `docs/roadmap.md` lists tasks as `- [ ] N.N.N.` checkboxes.

Terms used in this plan:

- A *job* is one text-processing task a user wants done, such as "count
  accepted and rejected user records".
- A *case* is one concrete run of a job: named inputs, command-line operands,
  and the expected outcome.
- An *expected outcome* is the exact standard output bytes, the exit status,
  and a failure category.
- The *reference implementation* is a Python script that computes what the
  proposed pokie program should do, by following the design's contracts.
- An *alternative* is another way to do the job today: an awk program, a
  shell pipeline, prior art such as PAWK, or the *status quo* (keeping the
  user's existing approach, which terms-of-reference §5 calls valid).
- A *declared divergence* is a case on which a job states that one
  alternative legitimately produces a different outcome, with a reason.
- An *observation* is a recorded contract tension exposed by a job.
- The *decision register* is the table assigning owners to Q1–Q8.
- *Ports and adapters* (hexagonal architecture): the domain defines the
  interfaces (ports) it needs, and adapter modules implement them with real
  I/O. Here the domain is corpus policy; the single port runs programs.

Test conventions in `tests/`: flat `test_*.py` modules with a module docstring,
a docstring and `-> None` on every test, assertion messages held in a `why`
variable. Ruff requires `import typing as typ`,
`import collections.abc as cabc`, `import dataclasses`, and `import enum`
rather than `from` imports. Ruff's relaxed test rules apply only to
`**/test_*.py`; the harness package gets the full rule set, so magic numbers
become named constants. Tests run as `pytest -v -n auto` with a 30-second
per-test timeout.

## Conformance basis

Upstream revisions are those at commit `ccbf884` ("Apply Episodic lint
standards (#12)"):

- Terms of reference: `docs/terms-of-reference.md`, draft v0.1, revised
  2026-10-09. Traced items: TOR-JTBD (§5), TOR-G1–TOR-G5 (§6.1), TOR-SC-G1 and
  TOR-SC-G2G3 (§7 Table 3 rows "User-facing, G1" and "User-facing, G2/G3"),
  TOR-ALT (§3 Table 1 alternatives), TOR-A4 (§8.2 "Capture cases reduce parsing
  glue"), TOR-Q1–TOR-Q8 (§9 Table 5).
- Technical design: `docs/pokie-design.md`, proposed v0.1, updated
  2026-10-10. Traced items: DES-3.2 (lexical boundaries), DES-4.1 (input and
  fields), DES-4.2 (lifecycle), DES-4.3 (control transfer), DES-5 (captures and
  cases), DES-9 (failure model), DES-10 (verification evidence).
- Contracts: `docs/design-contracts.md` DC-1 (user-record example), DC-3
  (adapter catalogue), DC-4 (CLI outcomes, Table 2).
- ADRs: ADR-0002 (execution scope and lifecycle, Proposed), ADR-0003 (pattern
  adapter resolution, Proposed). ADR-0001 is context only.
- Roadmap: RM-1.1.1 success criterion "filtering, capture validation, and
  aggregation jobs have inputs, expected outcomes, alternatives, and assigned
  decision owners for Q1–Q8", and the phase 1 falsification clause.
- Standards: `AGENTS.md`, `.rules/python-*.md`,
  `docs/documentation-style-guide.md`, and `docs/scripting-standards.md` for
  subprocess hygiene (the harness is not a standalone script, so the PEP 723
  and Cyclopts rules do not apply).

Trace chains:

```plaintext
RM-1.1.1 categories -> TOR-G1, TOR-SC-G1 -> EP-M3 -> INV-COV-1 -> test_corpus_is_non_vacuous
RM-1.1.1 inputs and outcomes -> TOR-SC-G1, TOR-SC-G2G3 -> EP-M3 -> INV-ORACLE-1
  -> test_reference_reproduces_expected[*]
RM-1.1.1 alternatives -> TOR-ALT, TOR-JTBD -> EP-M3 -> INV-ORACLE-2
  -> test_alternative_agrees_or_declares_divergence[*]
RM-1.1.1 owners -> TOR-Q1..TOR-Q8 -> EP-M4 -> INV-REG-1, INV-REG-2
  -> test_repository_register_is_complete_and_consistent
RM-1.1.1 phase 1 falsification -> EP-M1, EP-M5 -> INV-VERDICT-1 -> docs/job-corpus.md "Phase 1 findings"
DC-1 -> validate-user-records/design-example -> INV-ORACLE-1
DES-4.1 -> unterminated, empty-field, out-of-range, multiple-files cases -> INV-COV-1
DES-4.2, DES-4.3, ADR-0002 -> filter-first-timeouts, filter-skip-comments, invalid-utf8 cases
DES-5, DC-1 binding transaction -> validate-last-good-uid -> OBS-08
DC-3 -> declared divergences on python-int-spellings and float-spellings -> OBS-05, OBS-09 -> TOR-Q6
DC-4 Table 2 -> Failure enum -> INV-FAIL-1
```

## Verification plan

The change introduces validation policy over data and an oracle relationship
between data and executable implementations. The obligations below make "the
corpus is correct" falsifiable.

Axioms (trusted, not verified here):

- AXIOM-1: CPython 3.14's `re.search`, `int(s, 10)`, `float(s)`,
  `str.split`, and `bytes.decode("utf-8")` behave as documented. The design
  defines its adapters by these functions (DC-3).
- AXIOM-2: `tomllib` conforms to TOML 1.0, preserving escape sequences in
  single-line basic strings exactly.
- AXIOM-3: the `awk` on `PATH` implements the POSIX features the alternatives
  use (`match`, `substr`, `split`, regular-expression matching, `next`, `exit`
  running `END`). Local evidence: GNU Awk 5.3.0 and mawk 1.3.4. POSIX lets
  implementations differ on hexadecimal, infinity, and NaN numeric strings, so
  alternatives must not depend on numeric-string coercion.
- AXIOM-4: `subprocess.run` reports the child's exit status and captures its
  output bytes faithfully.

Obligations:

- Obligation INV-ORACLE-1: for every case, the reference implementation run
  on the case's operands produces exactly the expected standard output bytes
  and exit status; its standard error is empty when the expected failure is
  `none`, and otherwise starts with `<failure> error:`.
  - Method: parameterized end-to-end tests over the real corpus.
  - Rationale: the corpus is a finite, enumerated specification of named
    examples.
  - Domain: all twenty-three cases.
  - Artefact:
    `tests/test_job_corpus_alternatives.py::test_reference_reproduces_expected`.
  - Evidence: `make test`. Red: a stub `reference.py` that prints nothing
    fails with "expected b'1 2\n', observed b''".
  - Non-vacuity: parameters are loaded at import time from a sorted glob with
    stable identifiers; `empty_parameter_set_mark = "fail_at_collect"` turns
    an empty corpus into a collection error; `test_corpus_is_non_vacuous`
    asserts exactly twenty-three cases, five filtering, four
    capture-validation, and two aggregation jobs. Negative controls: the
    behavioural scenario expecting `1 3`, and the failure-prefix check,
    which rejects a crash (`NameError`) on a case expecting an `input`
    failure.
- Obligation INV-ORACLE-2: for every executable non-reference alternative,
  the outcome (stdout and exit status, under the alternative's `comparison`,
  `exact` or `sorted-lines`) equals the expected outcome on every case not
  listed in its `divergences`, and equals the declared alternative outcome on
  every case that is listed. Agreement with the oracle on a listed case is
  stale, and a timeout, crash, or unrelated difference is an unexpected
  difference.
  - Method: parameterized end-to-end tests.
  - Rationale: the second clause catches stale declarations, while the
    expected alternative outcome rejects crashes and unrelated failures that
    would otherwise satisfy a declaration vacuously.
  - Domain: every `(job, case, alternative)` triple with an awk or shell
    script.
  - Artefact:
    `tests/test_job_corpus_alternatives.py::test_alternative_agrees_or_declares_divergence`.
  - Evidence: `make test` locally (GNU Awk) and in CI (mawk). A missing
    `awk` skips only when `CI` is unset.
  - Non-vacuity: declared divergences exist on seven job/case pairs
    (`filter-error-lines/invalid-utf8`,
    `filter-error-lines/unicode-boundary`,
    `validate-user-records/python-int-spellings`,
    `validate-last-good-uid/python-int-spellings`,
    `validate-optional-unit/unicode-unit`,
    `aggregate-status-counts/invalid-utf8`, and
    `aggregate-endpoint-latency/float-spellings`); unit tests of
    `comparison.evaluate_agreement` cover all agreement classes, plus
    timeout, signal-termination, crash, and unrelated-difference controls; a
    behavioural scenario shows a stale declaration is reported.
- Obligation INV-COV-1: the corpus has at least two jobs in each category
  and every tag in the `CaseTag` vocabulary appears on at least one case.
  - Method: Hypothesis property of `policy.find_coverage_gaps` plus the
    concrete repository test.
  - Domain: generated tuples of minimal valid jobs with arbitrary categories
    and tag subsets, including the empty tuple.
  - Artefacts:
    `tests/test_job_corpus_properties.py::test_coverage_gaps_match_model`
    and `tests/test_job_corpus_policy.py::test_corpus_is_non_vacuous`.
  - Evidence: the property asserts that missing categories are exactly those
    with zero jobs, under-populated categories exactly those with one, and
    missing tags exactly the vocabulary minus the tags present.
  - Non-vacuity: pinned examples for the empty corpus, a complete corpus, and
    a corpus with exactly one job in one category. Red: a stub returning `()`
    fails the empty-corpus example with an assertion difference.
- Obligation INV-REG-1: the register has exactly one row for each of Q1–Q8
  and no other identifiers; each owner is non-blank and not a placeholder
  (`TBD`, `unassigned`, `-`); every evidence task, "decide before" task, and
  gate is either a task number in `docs/roadmap.md` or the token `gap`
  (evidence tasks only); and "decide before" does not come after the earliest
  gate in roadmap order.
  - Method: Hypothesis property of `policy.find_register_gaps` plus the
    concrete repository test.
  - Domain: generated multisets of rows drawn from Q1–Q9 with valid, blank,
    or placeholder owners and task identifiers drawn from a generated
    roadmap.
  - Artefacts:
    `tests/test_job_corpus_properties.py::test_register_gaps_match_model`
    and `tests/test_job_corpus_register.py::test_repository_register_is_complete_and_consistent`.
  - Non-vacuity: pinned examples for the valid register, an empty register, a
    duplicated Q5, an unknown Q9, and a deadline after a gate. Negative
    controls: behavioural scenarios removing Q5 and naming task `9.9.9`.
- Obligation INV-REG-2: for every question, the register's corpus evidence
  equals the set of jobs whose `decisions` include it (the token `all` means
  every job; `none` means the empty set); each observation's questions are a
  subset of its job's `decisions`.
  - Method: parameterized unit tests of `policy.find_evidence_mismatches`.
  - Non-vacuity: cases for a job missing from the register, a register
    naming an unknown job, an exact match, and `all`.
- Obligation INV-FAIL-1: every expected outcome's failure category agrees
  with its exit status as DC-4 Table 2 requires.
  - Method: exhaustive parameterized test over the nine `Failure` members and
    statuses 0, 1, and 2, plus the repository audit.
  - Non-vacuity: the table includes every mismatching pair and asserts each
    is reported.
- Obligation INV-VERDICT-1: the audit verdict is `revise-contracts` if and
  only if any job has an observation of kind `contradiction`; every observation
  identifier appears in `docs/job-corpus.md`.
  - Method: Hypothesis property over generated observation lists plus the
    concrete repository test, and a behavioural scenario.
  - Non-vacuity: pinned examples with zero observations, only ambiguities,
    and one contradiction.
- Obligation LEM-LOAD-1: the TOML loader maps a job file to domain values
  without altering input bytes, and rejects malformed files with the file path
  relative to the corpus root and the TOML key.
  - Method: parameterized loader tests using `tmp_path`.
  - Domain: `text` inputs with and without a final `\n`, `hex` inputs with
    invalid UTF-8, empty `text`, a multi-line string containing `\r\n`
    (rejected), missing required keys, wrong types, unknown enum values,
    unknown keys, and a schema version other than 1. "Wrong types" includes
    values Python would otherwise coerce to an expected integer: `True == 1`
    and `1.0 == 1`, so a boolean or float spelling of the schema version is a
    wrong type the loader must refuse rather than read as version 1.
  - Artefact: `tests/test_job_corpus_toml.py`.
  - Non-vacuity: assertions compare bytes, so a loader that appends or
    strips a final newline fails the unterminated example.
  - Progress: the schema-version part of the domain has landed (see the
    Progress entry for EP-M0 review round 5); the input-encoding and
    key-shape parts land with EP-M2. The multiline-CRLF rejection is checked
    on the raw source (`adapters/toml_source.py`) before parsing, because both
    `tomllib` and universal-newline decoding erase the carriage return the rule
    exists to refuse.
- Obligation INV-ORDER-1: for `filter-error-lines`, the reference output is
  exactly the input records matching `\bERROR\b`, in input order, each followed
  by a newline.
  - Method: Hypothesis property executing the real subprocess through
    standard input (`operands = ["-"]`), compared against an in-test model.
  - Rationale: G1 requires ordered records; a model check covers order and
    completeness, so an alternative that prints nothing cannot pass.
  - Domain: lists of 0–20 records of printable text excluding every Python
    line separator (`\n`, `\r`, `\x0b`, `\x0c`, `\x1c`–`\x1e`, `\x85`,
    ` `, ` `) and surrogates, with roughly half containing
    `ERROR`; output is split only on `b"\n"`. Settings: `max_examples=25`,
    `deadline=None`.
  - Artefact:
    `tests/test_job_corpus_alternatives.py::test_filter_reference_matches_ordered_model`.
  - Non-vacuity: a permanent unit test feeds the model checker a sorted
    output for a pinned out-of-order input and asserts it is rejected.
- Obligation INV-REPORT-1: the audit report renders every finding kind in a
  stable, ordered, corpus-relative format.
  - Method: two `syrupy` snapshots (every finding kind; a clean report),
    each paired with assertions on finding count and kinds.
  - Rationale: the report is the multivariant output a developer reads when
    a gate fails.
  - Artefact: `tests/test_job_corpus_report.py` and
    `tests/__snapshots__/test_job_corpus_report.ambr`.
  - Non-vacuity: paths are corpus-relative inside the domain, so nothing
    needs redaction; environment-specific data such as the awk version is
    kept out of the report and appears only in assertion messages.

- Obligation INV-DEADCODE-1: the Vulture whitelist exempts only names Vulture
  still reports, so it can never become a blanket exemption.
  - Method: `tests/test_job_corpus_dead_code.py` re-runs Vulture with the
    whitelist excluded by path, resolves each finding to a dotted
    `Class.member` name through `ast`, and asserts set equality with the
    whitelist's declarations. Both directions were falsification-tested: a
    stale entry and a missing entry each fail with the offending name.
  - Rationale: the whitelist exists because `StrEnum` members resolved from
    TOML text are invisible to Vulture however much consuming code exists, and
    an unguarded exemption list decays into "ignore all dead code".
  - Artefact: `tests/test_job_corpus_dead_code.py` and
    `tests/job_corpus/vulture_whitelist.py`.
  - Non-vacuity: the guard fails if Vulture cannot run, so an environment
    without `vulture` reports an error rather than passing.
  - Invocation independence: Vulture prints the path relative to the directory
    it ran in, while the guard reads each file by that printed path, so the
    path is anchored to the repository root rather than to the caller's
    directory. Without the anchor, `cd tests && pytest` failed with
    `FileNotFoundError: 'tests/job_corpus/model.py'` — a real invocation, and a
    failure that would send the reader after a path bug rather than the
    exemption the guard exists to check. Pinned by
    `test_reporting_does_not_depend_on_the_callers_directory`, which gathers
    the findings, changes to a temporary directory, and requires the same
    result; the whole suite now passes from both the root and `tests/`.

- Obligation INV-RUNNER-1: a case whose operands or input names the runner
  cannot interpret is refused with `EvidenceFormatError` naming the offending
  key, never resolved by a guess or by writing outside the run directory.
  - Method: unit tests over the real runner and the real oracle, each
    constructed case differing from a committed one only in the property under
    test, so the runner is exercised through its public `run`.
  - Rationale: this is the harness's worst failure mode, because it does not
    look like one. A case whose bytes never reach the program yields the same
    plausible count that an uninteresting input yields, so the run reports a
    finding about pokie rather than a defect in the evidence. Three instances
    of that class were found in review, not by a failing gate: operand-less and
    mixed stdin cases fed the wrong bytes or none, an absolute or relative
    input name would have written outside the temporary directory (`pathlib`
    discards the left operand of `/` when the right is absolute), and two
    inputs sharing a name collapsed in the name-to-bytes mapping. Each was
    fixed with a red-first unit test that observed the silent behaviour before
    the fix.
  - Domain: every documented route an operand can take — a bare named operand,
    `-`, no operand, `-` mixed with file operands, an operand naming no listed
    input, several inputs with standard input, an input name that is not a bare
    file name, and a duplicated input name.
  - Artefact: `tests/test_job_corpus_runner.py`.
  - Evidence: `make test`. Red before the fix, for the four cases a committed
    job could not reach: `b'0 0\n'` where `b'1 0\n'` was required, and
    `DID NOT RAISE` for the three refusals, two of them in a first red run of
    this round and two in a second.
  - Non-vacuity: the committed corpus obeys every rule, which is exactly why
    these cases are synthetic — they are the only cases that can show what the
    runner does when a case does not. `INV-ORACLE-1` and `INV-ORACLE-2` bind
    the committed cases; this obligation binds the runner's refusals.

No obligation needs symbolic execution or a proof: the domain logic is set
arithmetic, ordering, and byte comparison, which enumerated examples and
properties cover at proportionate cost. The residual gap is that no test can
show the corpus represents real users; the register assigns that gap to Q1.

## Corpus specification

This is the content EP-M3 creates. Every job records
`evidence_status = "Assumption"`. Expected outputs are exact byte strings in
Python escape notation. Every outcome below was reproduced on 2026-10-15 by
scratch prototypes under CPython 3.14, GNU Awk 5.3.0, and mawk 1.3.4.
`earliest_task` names the roadmap task that first executes a case through pokie.

Required tags (the whole `CaseTag` vocabulary): `empty-input`,
`unterminated-final-line`, `empty-field`, `out-of-range-field`,
`malformed-record`, `multiple-files`, `stdin`, `early-exit`, `next-record`,
`multiple-rules`, `input-failure`, `optional-capture`, `guard-rejection`,
`adapter-rejection`, `binding-isolation`, `preserved-text`, `unicode`.

Common Log Format (CLF) records follow the Apache documentation, for example
`127.0.0.1 - frank [10/Oct/2000:13:55:36 -0700] "GET /apache_pb.gif
HTTP/1.0" 200 2326`.
Under default whitespace splitting, `$7` is the path and `$9` the status.

### Filtering jobs

`filter-error-lines` (G1, G5; Q1, Q5; provenance: Pement, "print only lines
which match regular expression"). Program:

```plaintext
when /\bERROR\b/:
    print($0)
```

- Case `mixed-levels` (tags `unterminated-final-line`; earliest 2.1.3):
  records `2026-10-01T10:00:00 INFO started`,
  `2026-10-01T10:00:01 ERROR disk full`, `2026-10-01T10:00:02 WARN retrying`,
  and `2026-10-01T10:00:03 ERROR disk still full` without a final newline.
  Expected the two `ERROR` records, each newline-terminated; status 0.
- Case `empty-input` (tags `empty-input`; earliest 2.1.3): one empty input;
  expected empty output, status 0.
- Case `invalid-utf8` (tags `input-failure`; earliest 2.2.2): `hex` input
  encoding `ok ERROR one\n`, `\xff\xfe ERROR\n`, `later ERROR\n`. Expected
  `ok ERROR one\n`, status 1, failure `input`.
- Case `unicode-boundary` (tags `unicode`; earliest 2.1.3): `hex` input
  `éERROR\n`. Expected empty output, status 0: Python's Unicode word boundary
  rejects the record.
- Alternatives: awk `/(^|[^A-Za-z0-9_])ERROR([^A-Za-z0-9_]|$)/` and a
  byte-oriented POSIX shell filter using the same ASCII word-boundary
  approximation, both declaring divergences on `invalid-utf8` (neither
  validates encodings) with hex stdout
  `ok ERROR one\n\xff\xfe ERROR\nlater ERROR\n` and status 0, and on
  `unicode-boundary` with hex stdout `éERROR\n` and status 0 (the C-locale
  ASCII word class treats the bytes of `é` as a boundary). The shell
  alternative reads each operand with POSIX `od` and rebuilds matching records
  with `printf` octal escapes, preserving NUL bytes without temporary files;
  status quo `grep -w ERROR`.
- Observations: OBS-01 (ambiguity, DES-4.1): "normalizing standard text line
  endings" does not say whether a lone `\r` or `U+2028` ends a record; corpus
  inputs avoid both until 1.1.2 decides. OBS-02 (ambiguity, DES-4.1 and DES-9):
  the design does not fix decoding granularity, so whether `ok ERROR one` is
  printed before the failure depends on per-record decoding; the expected
  outcome assumes per-record decoding.

`filter-server-errors` (G1; Q1, Q4, Q6; provenance: Pement `awk '$NF > 4'`
pattern and Apache CLF). Program:

```plaintext
when NF >= 9 and ($9).isascii() and ($9).isdigit() and int($9) >= 500:
    print($7)
```

- Case `access-log` (tags `malformed-record`, `unterminated-final-line`;
  earliest 2.1.3): six records: statuses `200`, `503` (path `/upload`), `500`
  (`/health`), a record `truncated record`, a record with status `abc`, and a
  final unterminated record with status `502` (`/report`). Expected
  `/upload\n/health\n/report\n`, status 0.
- Alternatives: awk `NF >= 9 && $9 ~ /^[0-9]+$/ && $9 + 0 >= 500 { print $7 }`;
  status quo, a Python loop with `split()` and `int()`.
- Observations: OBS-03 (ambiguity, DES-3.2): `$9.isascii()` is ambiguous
  because `9.` lexes as a float, so parentheses are needed. OBS-04 (ergonomic
  smell, DC-3): adapters work only in pattern position, so an expression
  predicate rebuilds `digits` by hand (`isascii() and isdigit()`;
  `"²".isdigit()` is true). Questions Q4, Q6.

`filter-missing-email` (G1; Q1, Q3; provenance: synthetic). Program:

```plaintext
start:
    FS = ","

when $3 == "":
    print($1)
```

- Case `team-roster` (tags `empty-field`, `out-of-range-field`; earliest
  2.1.3): records `1,Ada,ada@example.com`, `2,Lin,`, `3,"Smith, J",`, `4,,`, and
  `5`. Expected `2\n4\n5\n`, status 0. Record 3 has an empty email but its
  quoted comma shifts the fields, so it is not printed.
- Case `crlf-roster` (tags `empty-field`, `out-of-range-field`; earliest
  2.1.3): the same roster with CRLF line endings, encoded as hex. Expected
  `2\n4\n5\n`, status 0. The awk alternative strips trailing carriage returns
  before splitting so the CR does not become part of `$3`.
- Alternatives: awk `-F,`; status quo, Python's `csv` module, which would
  print 3.
- Observations: OBS-07 (ergonomic smell, DES-4.1): a literal separator
  silently misreads quoted CSV fields; users needing CSV must own structured
  input, which is Q3.

`filter-first-timeouts` (G1; Q1, Q5; provenance: Pement head emulation
`awk 'NR>1{exit};1'`). Program:

```plaintext
start:
    shown = 0

when /timeout/:
    print($0)
    shown += 1
    if shown == 2:
        exit

end:
    print(f"read {NR}")
```

- Case `stops-after-two` (tags `early-exit`; earliest 2.2.1): records `a`,
  `timeout 1`, `b`, `timeout 2`, `timeout 3`. Expected
  `timeout 1\ntimeout 2\nread 4\n`, status 0: `exit` still runs `end:` and `NR`
  counts delivered records only (ADR-0002).
- Case `crlf-timeouts` (tags `early-exit`; earliest 2.2.1): the same records
  with CRLF endings, encoded as hex. Expected the same output and status; the
  awk alternative strips trailing carriage returns before matching and printing.
- Alternatives: awk; status quo, a Python loop with `break` and a counter.

`filter-skip-comments` (G1; Q1, Q5; provenance: synthetic). Program:

```plaintext
when /^#/:
    next

when /ERROR/:
    print("error:", $0)

when NF > 2:
    print("long:", NR)
```

- Case `comments-and-rules` (tags `stdin`, `next-record`, `multiple-rules`;
  operands `["-"]`; earliest 2.2.1): records `# ERROR in comment a b c`,
  `ERROR disk full now`, `ok`, `x y z`. Expected
  `error: ERROR disk full now\nlong: 2\nlong: 4\n`, status 0: `next` skips
  later rules, and two rules fire on record 2.
- Alternatives: awk (same three rules); status quo, a Python loop with
  `continue`.

### Capture-validation jobs

`validate-user-records` (G2, G3; Q1, Q5, Q6; provenance:
`docs/design-contracts.md` §1, copied verbatim).

- Case `design-example` (tags `malformed-record`, `guard-rejection`,
  `adapter-rejection`; earliest 4.1.2): records `user=ada uid=42`,
  `user=lin uid=no`, `user=sam uid=-1`. Expected `1 2\n`, status 0.
- Case `python-int-spellings` (tags `unicode`; earliest 4.1.2): records
  `user=ravi uid=٤٢`, `user=kim uid=1_000`, `user=lee uid=+7`. Expected
  `3 0\n`. The awk alternative prints `1 2` with status 0 and declares that
  divergence: its explicit regular expression accepts only ASCII signed
  decimals.
- Alternatives: awk using `match` and `substr`; prior art, PAWK
  (`pawk -B 'users = {}' ...` with the capture tuple `m`, text only); status
  quo, a Python loop with `re.search`, `try`/`except ValueError`, and a
  `Counter`.
- Observations: OBS-05 (ergonomic smell, DC-3): `int` accepts non-ASCII
  digits, digit separators, signs, and surrounding whitespace, which is broader
  than many users expect from "uid is an integer". Question Q6.

`validate-request-ids` (G2, G3; Q1, Q4, Q6; provenance: synthetic). Program:

```plaintext
start:
    malformed = 0

when /req=(\S+) ms=(\S+)/:
    case hexstr(rid), digits(ms):
        print(rid, ms)
    case _:
        malformed += 1

end:
    print(f"malformed {malformed}")
```

- Case `mixed-ids` (tags `malformed-record`, `preserved-text`; earliest
  4.1.2): records `req=00ff ms=12`, `req=zz01 ms=5`, `req=ABC ms=0x1`,
  `req=1a2b ms=007`, `no request here`. Expected
  `00ff 12\n1a2b 007\nmalformed 2\n`, status 0: preserving adapters keep
  leading zeros, and the last record does not match the regex, so it is not
  counted.
- Alternatives: awk; prior art, PAWK (text only); status quo.
- Notes: a stricter identifier rule (for example, even length) would need a
  custom adapter, which is Q4 evidence.

`validate-optional-unit` (G2, G3; Q1, Q5, Q6; provenance: synthetic). Program:

```plaintext
when /size=(?P<n>\d+)(?: unit=(?P<unit>\w+))?/:
    case {"n": int(n), "unit": None}:
        print(n, "bytes")
    case {"n": int(n), "unit": "KiB"}:
        print(n * 1024, "bytes")
    case {"n": n, "unit": unit}:
        print("unknown unit", unit)
```

- Case `units` (tags `optional-capture`; earliest 4.1.2): records `size=10`,
  `size=2 unit=KiB`, `size=3 unit=parsec`, `size=4 unit=`. Expected
  `10 bytes\n2048 bytes\nunknown unit parsec\n4 bytes\n`, status 0.
- Case `empty-input` (tags `empty-input`; earliest 4.1.2): expected empty
  output, status 0.
- Case `unicode-unit` (tags `unicode`, `optional-capture`; earliest 4.1.2):
  record `size=10 unit=é`. Expected `unknown unit é\n`, status 0: Python's
  Unicode `\w+` captures `é`. The awk alternative prints `10 bytes\n` with
  status 0 and declares that divergence because its C-locale pattern captures
  only ASCII unit characters.
- A reference whose integer conversion rejects a capture (for example a
  4301-digit decimal under CPython's digit limit) falls through to the final
  case and prints `unknown unit None` or `unknown unit KiB`, covered by a
  synthetic oversized-digit control rather than a corpus case.
- Alternatives: awk; prior art, PAWK (text only); status quo.
- Observations: OBS-06 (ergonomic smell, DES-5): because `\w+` cannot match
  an empty string, `size=4 unit=` leaves the optional group unmatched and is
  silently treated as bytes; the pattern cannot tell a missing unit from an
  empty one.

`validate-last-good-uid` (G2, G3; Q1, Q5; provenance: synthetic, derived from
DC-1's binding rule). Program:

```plaintext
start:
    uid = None
    accepted = 0

when /uid=(\S+)/:
    case (int(uid),) if uid >= 0:
        accepted += 1

end:
    print(uid, accepted)
```

- Case `rejections-keep-last-good` (tags `binding-isolation`,
  `guard-rejection`, `adapter-rejection`; earliest 3.2.1): records `uid=42`,
  `uid=-1`, `uid=x`. Expected `42 1\n`, status 0: the false guard on `-1` must
  not publish its candidate binding.
- Case `python-int-spellings` (tags `unicode`; earliest 4.1.2): records
  `uid=42`, `uid=+7`, `uid=1_000`, `uid=٤٢`. Expected `42 4\n`, status 0. The
  awk alternative accepts ASCII signed decimals and prints `7 2\n` with status
  0, declaring that divergence because it rejects digit separators and
  non-ASCII digits. An unset binding prints `None 0`, distinct from an accepted
  UID of zero; synthetic controls cover both.
- Alternatives: awk (natural, because awk has no pattern bindings); status
  quo.
- Observations: OBS-08 (host divergence, DES-5 and ADR-0002): Python's own
  `match` statement leaves `uid` as `-1` here, so the reference implementation,
  and later the lowering in task 2.1.2, must implement the binding transaction
  explicitly rather than relying on native `match`.

### Aggregation jobs

`aggregate-status-counts` (G1, G4; Q1, Q7; provenance: Apache CLF and Pement's
counting idioms). Program:

```plaintext
from collections import Counter

start:
    counts = Counter()

when NF >= 9:
    counts[$9] += 1

end:
    for status, total in sorted(counts.items()):
        print(status, total)
```

- Case `access-log` (tags `malformed-record`; earliest 2.1.3): five CLF
  records with statuses `200`, `503`, `200`, `404`, `200` and one record
  `truncated record`. Expected `200 3\n404 1\n503 1\n`, status 0.
- Case `empty-input` (tags `empty-input`; earliest 2.1.3): empty output,
  status 0.
- Case `invalid-utf8` (tags `input-failure`; earliest 2.2.2): one valid CLF
  record then a record containing `\xff`. Expected empty output, status 1,
  failure `input`: `end:` does not run after an input failure (ADR-0002), so no
  partial aggregate is printed.
- Alternatives: awk with `comparison = "sorted-lines"` (POSIX leaves
  `for (key in array)` order unspecified); shell
  `awk 'NF >= 9 { print $9 }' "$@" | sort | uniq -c | awk '{ print $2, $1 }'`
  run with `LC_ALL=C`. Both declare a divergence on `invalid-utf8` with stdout
  `200 1\n` and status 0.
- Notes: this is the named non-accumulating-per-record workload for roadmap
  task 5.2.1.

`aggregate-endpoint-latency` (G1, G3, G4; Q1, Q3, Q6, Q7; provenance:
synthetic). Program:

```plaintext
import math
from collections import defaultdict
from statistics import fmean

start:
    samples = defaultdict(list)
    rejected = 0

when /^(\S+) (\S+)$/:
    case endpoint, float(ms) if ms >= 0 and math.isfinite(ms):
        samples[endpoint].append(ms)
    case _:
        rejected += 1

end:
    for endpoint in sorted(samples):
        print(f"{endpoint} {fmean(samples[endpoint]):.2f}")
    print(f"rejected {rejected} of {NR}")
```

- Case `two-files` (tags `multiple-files`, `unterminated-final-line`;
  earliest 4.1.2): `a.log` holds `/a 10`, `/b 3.5`, `/a 20` without a final
  newline; `b.log` holds `/b nan`, `/a 30`, `/b 4.5`, `/c -1` without a final
  newline. Expected `/a 20.00\n/b 4.00\nrejected 2 of 7\n`, status 0. Both
  files are unterminated, so a reader that concatenates files would join
  `/a 20` and `/b nan` and fail this case.
- Case `float-spellings` (earliest 4.1.2): `c.log` holds `/d 1e3` and
  `/d inf`. Expected `/d 1000.00\nrejected 1 of 2\n`. The awk alternative prints
  `rejected 2 of 2\n` with status 0 and declares that divergence: its explicit
  decimal regular expression rejects exponent notation, whereas `float` follows
  Python's `float()`.
- Alternatives: awk with `sorted-lines`; status quo.
- Observations: OBS-09 (ergonomic smell, DC-3): `float` accepts `nan` and
  `inf`, so the program needs a `math.isfinite` guard; DC-3 already states that
  `float` is not a finite-number validator. Question Q6.

### Phase 1 verdict input

No planned case contradicts a proposed contract. OBS-01, OBS-02, and OBS-03 are
ambiguities for task 1.1.2 to resolve; OBS-04 to OBS-07 and OBS-09 are
ergonomic smells for Q4 and Q6; OBS-08 is a lowering obligation. The audit
verdict is therefore expected to be `proceed`. If an implementer finds a
contradiction while writing reference scripts, the verdict must flip and the
plan must be set to `BLOCKED`.

## Plan of work

### Stage A: toolchain proof on realistic code (EP-M0)

Add `pytest-bdd`, `syrupy`, and `hypothesis` to the `dev` group with
`uv add --dev`. In `pyproject.toml` add to `[tool.pytest.ini_options]`:
`bdd_features_base_dir = "tests/features"`, `pythonpath = ["tests"]`, and
`empty_parameter_set_mark = "fail_at_collect"`; add `"docs/"` to
`[tool.mutmut] also_copy`; add
`ignore_decorators = ["@given", "@when", "@then"]` to `[tool.vulture]` (not
`@pytest.fixture`, which would hide dead fixtures); add
`[tool.ty.environment] extra-paths = ["tests"]` only if `ty` cannot resolve
`job_corpus` without it.

Create `tests/conftest.py` with the Hypothesis profiles. Create the complete
`tests/job_corpus/model.py` (every type in `Interfaces and dependencies`), the
first job `tests/job_corpus/jobs/validate-user-records/` with its
`reference.py` and `alternative.awk`, a minimal runner and one test that runs
the reference on `design-example`, and one scenario in
`tests/features/job_corpus.feature` with its step module. Include one
`except (ValueError, TypeError):` handler to prove the Ruff 3.14 formatter and
Pylint on PyPy 3.12 agree on its syntax.

Run every gate, then the CI coverage command
(`uv run python -m slipcover --branch -m pytest -n auto`). Record the
interpreter used by `coverage-main.yml`. Fix any gate here, before more code
exists.

### Stage B: domain policy (EP-M1)

Red: write `tests/test_job_corpus_policy.py`,
`tests/test_job_corpus_comparison.py`, and
`tests/test_job_corpus_properties.py` against stubs with the final signatures
that return `()` or a fixed wrong value, so tests fail on assertion differences
rather than import errors. Mark red tests
`@pytest.mark.xfail(strict=True, reason="EP-M1 red")` if they must be committed
before green; remove the markers in the green commit.

Green: implement `tests/job_corpus/findings.py` (finding and verdict types),
`policy.py` (`find_coverage_gaps`, `find_identity_errors`,
`find_failure_mismatches`, `find_register_gaps`, `find_evidence_mismatches`,
`find_undocumented_observations`, `derive_verdict`), `comparison.py`
(`compare_outcome`, `evaluate_agreement`), and `audit.py` (`audit_corpus`, a
pure function over loaded values). Add `tests/test_job_corpus_boundaries.py`,
which parses each domain module's abstract syntax tree and fails if it imports
a forbidden module or anything from `job_corpus.adapters`.

### Stage C: adapters, runner, and report (EP-M2)

Implement `tests/job_corpus/ports.py` (`ProgramRunner`), `adapters/toml_jobs.py`
(`load_jobs`), `adapters/markdown_docs.py` (`load_register`,
`load_roadmap_task_ids`), `adapters/process_runner.py` (`ProcessRunner`), and
`report.py` (`render_report`). Compose them in `tests/conftest.py` fixtures
(`corpus_root`, `repository_jobs`, `process_runner`, `awk_executable`). Red
first in `tests/test_job_corpus_toml.py`, `tests/test_job_corpus_runner.py`,
`tests/test_job_corpus_register.py` (against `tmp_path` documents), and
`tests/test_job_corpus_report.py`. Add the unhappy behavioural scenarios.

The runner materializes inputs in a `tempfile.TemporaryDirectory`, replaces
each operand name with its path (or passes `-` and feeds the single input on
standard input), and runs:

- reference: `[sys.executable, "-I", script, *args, *operands]` with
  environment `{"PATH": <inherited PATH>, "LC_ALL": "C.UTF-8"}`;
- awk: `[awk, *args, "-f", script, *operands]` with
  `{"PATH": <inherited PATH>, "LC_ALL": "C"}`;
- shell: `["sh", script, *operands]` with the awk environment plus
  `"JOB_CORPUS_AWK": <selected awk>` when an awk executable is selected, so
  shell pipelines invoke the validated executable rather than `PATH`'s `awk`.

It uses `capture_output=True` and an injectable timeout (default 10 seconds);
`subprocess.TimeoutExpired` becomes an `ObservedOutcome` with `timed_out=True`
rather than an exception. A missing script becomes an `EvidenceFormatError` for
that case only, never a collection error. A unit test asserts each
environment's exact keys.

### Stage D: corpus content (EP-M3)

For each job in `Corpus specification`, in category order: write `job.toml` and
`program.pokie`, then a stub `reference.py` that prints nothing, and run the
focused test, which must fail with an expected-versus-observed message whose
observed output is `b''` (red). Write the real reference (green), then the awk
and shell alternatives, observing agreement or the declared divergence. Commit
after each category. Run the alternative tests once under mawk, using uv's
Debian image (Debian installs mawk as a required package) and a container-only
environment so the host `.venv` is untouched:

```bash
podman run --rm -v "$PWD":/w:Z -w /w -e UV_PROJECT_ENVIRONMENT=/tmp/venv \
  -e JOB_CORPUS_AWK=mawk ghcr.io/astral-sh/uv:python3.14-bookworm-slim \
  uv run pytest -q -n 0 tests/test_job_corpus_alternatives.py -k alternative_agrees
```

Record the transcript in `Artefacts and notes`. If the image cannot be pulled,
run each `alternative.awk` by hand in `docker.io/library/ubuntu:24.04` against
the case inputs, as the planning prototypes did. Add the happy-path Scenario
Outline.

### Stage E: decision register (EP-M4)

Write `test_repository_register_is_complete_and_consistent` first; it fails
with "register markers not found". Write `docs/decision-register.md`, run
`make fmt`, then run the test (green). Add the register scenarios.

### Stage F: documentation and completion (EP-M5)

Write the documentation in `Documentation changes`, including the "Phase 1
findings" section, run every gate, and mark roadmap 1.1.1 done.

## Decision register specification

`docs/decision-register.md` opens with its purpose, the status vocabulary from
`docs/context.md` §1, and the meaning of each column. The authoritative table
sits between `<!-- decision-register:start -->` and
`<!-- decision-register:end -->`, each surrounded by blank lines, with the
caption outside the markers. Columns: `ID`, `Decision owner`, `Evidence tasks`,
`Decide before`, `Gates`, `Corpus evidence`, `Status`. Proposed rows (every
owner is `@leynos (project owner)`; every status is `Open question`):

```plaintext
Q1 | 1.1.1, gap | 5.2.2 | 5.2.2                          | all
Q2 | 5.1.1      | 5.1.2 | 5.1.2, 5.1.3                   | none
Q3 | 1.1.2, 6.1.1 | 2.1.3 | 2.1.3                        | filter-missing-email, aggregate-endpoint-latency
Q4 | 4.2.1      | 4.2.2 | 4.2.2, 4.2.3                   | filter-server-errors, validate-request-ids
Q5 | 1.1.2      | 2.1.2 | 2.1.2, 2.2.1, 2.2.2, 3.2.1, 3.2.2 |
     filter-error-lines, filter-first-timeouts, filter-skip-comments,
     validate-user-records, validate-optional-unit, validate-last-good-uid
Q6 | 1.1.1, 4.1.1 | 4.1.2 | 4.1.2, 6.1.2                 |
     filter-server-errors, validate-user-records, validate-request-ids,
     validate-optional-unit, aggregate-endpoint-latency
Q7 | gap        | 5.2.1 | 5.2.1, 5.2.2                   | aggregate-status-counts, aggregate-endpoint-latency
Q8 | gap        | 5.2.2 | 5.2.2                          | none
```

Below the table, one subsection per question gives the interim default that
applies until the decision is made, the options on the table (from
terms-of-reference §9 "Suggested path" and design §11), the corpus cases and
observations that bear on it, and what would close it:

- Q1: interim, the corpus is a candidate, not the "agreed corpus" its
  resolution criterion requires; `gap`, no roadmap task observes users.
- Q2: interim, CPython 3.14 on Linux, matching the scaffold (design §3.2).
- Q3: interim, read-only fields and one reader (design §4.1); 1.1.2 ratifies
  this for v1 and gates 2.1.3, while 6.1.1 decides any expansion separately and
  does not gate 2.1.3; OBS-07.
- Q4: interim, built-in catalogue only; OBS-04.
- Q5: interim, ADR-0002 as proposed; OBS-01, OBS-02, OBS-06, OBS-08.
- Q6: interim, `digits`, `hexstr`, `int`, `float` as DC-3; OBS-03, OBS-04,
  OBS-05, OBS-06, OBS-09.
- Q7: interim, no thresholds and no speed claims; thresholds must be agreed
  before 5.2.1 measures, so they cannot be fitted to results. Task 5.2.1 only
  checks those pre-agreed thresholds and supplies no evidence for this
  decision, so the evidence column records `gap`.
- Q8: interim, the project owner acts as sponsor and release approver pending
  elicitation; `gap`, no roadmap task elicits this. To be confirmed by
  `@leynos`, not by the implementer.

## Behavioural specification

`tests/features/job_corpus.feature`:

```gherkin
Feature: Representative job corpus and decision register
  Pokie's first release must demonstrate filtering, capture validation, and
  aggregation jobs whose outcomes are specified before any interpreter exists.

  Scenario Outline: A representative job's reference reproduces its outcomes
    Given the repository job "<job>"
    When the job's reference implementation runs against every case
    Then every observed outcome matches its expected outcome

    Examples:
      | job                     |
      | filter-error-lines      |
      | validate-user-records   |
      | aggregate-status-counts |

  Scenario: The repository corpus audit recommends proceeding
    Given the repository job corpus
    And the decision register in docs/decision-register.md
    When the corpus is audited
    Then the audit reports no findings
    And the verdict is "proceed"

  Scenario: A contradiction observation blocks ratification
    Given a temporary copy of the job "validate-user-records"
    And the job records an observation of kind "contradiction"
    When the corpus is audited
    Then the verdict is "revise-contracts"

  Scenario: A job whose expected output is wrong is rejected
    Given a temporary copy of the job "validate-user-records"
    And its "design-example" case expects standard output "1 3" and a newline
    When the job's reference implementation runs against every case
    Then the case "design-example" reports expected "1 3" and observed "1 2"

  Scenario: A stale divergence declaration is reported
    Given a temporary copy of the job "validate-user-records"
    And its awk alternative declares a divergence on "design-example"
    When the job's awk alternative runs against every case
    Then the case "design-example" reports a stale divergence

  Scenario: An alternative that exceeds the time limit is reported
    Given a temporary copy of the job "filter-error-lines"
    And its reference implementation never terminates
    When the job's reference implementation runs with a 0.5 second limit
    Then the case "mixed-levels" reports a timeout

  Scenario: A register missing a question is rejected
    Given the repository job corpus
    And a decision register without the row for "Q5"
    When the corpus is audited
    Then the audit reports that "Q5" has no owner

  Scenario: A register gate naming an unknown roadmap task is rejected
    Given the repository job corpus
    And a decision register whose "Q4" gates include "9.9.9"
    When the corpus is audited
    Then the audit reports that "9.9.9" is not a roadmap task

  Scenario: A malformed job file is rejected with its location
    Given a temporary job file that lacks the key "expected"
    When the corpus is loaded
    Then loading fails naming the job file and the key "expected"
```

Step definitions live in `tests/test_job_corpus_scenarios.py`, which calls
`pytest_bdd.scenarios("job_corpus.feature")` and uses `parsers.parse` for
quoted values. The full case sweep stays in the parameterized tests; the
outline uses one job per category to keep runtime and failure noise low.

## Milestones and plateaus

- EP-M0: development dependencies and configuration in place; the model,
  one complete job, one runner path, and one scenario pass every gate and the
  CI coverage command.
  - Requirements: de-risks every later milestone.
  - Acceptance: `make check-fmt`, `make typecheck`, `make lint`, and
    `make test` succeed in sequence.
  - Conformance check:
    - No product code touched.
    - Only the three approved development dependencies added.
    - Trace links unchanged.
  - Recovery: revert the commit; `uv sync` restores the previous lock.
  - Remaining gaps: policy, adapters, remaining jobs, register, documents.
  - Compatibility decision: none.
- EP-M1: pure policy, comparison, and audit with passing unit, boundary, and
  property tests.
  - Requirements: INV-COV-1, INV-REG-1, INV-REG-2, INV-FAIL-1,
    INV-VERDICT-1 at policy level.
  - Acceptance: focused tests then all four gates pass.
  - Conformance check:
    - The boundary test proves domain purity.
    - No public interface or dependency change.
    - Trace links current.
  - Recovery: revert the milestone commit.
  - Remaining gaps: loaders, runner, report, content.
  - Compatibility decision: none.
- EP-M2: loaders, runner, report, and unhappy scenarios pass against
  temporary corpora.
  - Requirements: LEM-LOAD-1, INV-REPORT-1, and the runner half of
    INV-ORACLE-1 and INV-ORACLE-2.
  - Acceptance: all four gates and the CI coverage command pass.
  - Conformance check:
    - Adapters depend only on the domain and the port; no adapter imports
      another.
    - Subprocess use follows `Constraints`, including environment allowlists.
  - Recovery: revert the milestone commit.
  - Remaining gaps: real corpus content and register.
  - Compatibility decision: none.
- EP-M3: eleven jobs and twenty-three cases; references reproduce every
  outcome; awk and shell agree or declare divergences under GNU Awk and mawk;
  the coverage audit is clean.
  - Requirements: RM-1.1.1 categories, inputs, expected outcomes, and
    alternatives; INV-ORACLE-1, INV-ORACLE-2, INV-COV-1, INV-ORDER-1.
  - Acceptance: `make test` shows twenty-three passing
    `test_reference_reproduces_expected` parameters.
  - Conformance check:
    - Every outcome is consistent with DES-4.1, DES-4.2, DES-4.3, DES-5,
      DES-9, DC-1, DC-3, and DC-4, or a `contradiction` observation exists
      and the plan is `BLOCKED`.
    - Proposed programs are labelled not executable.
  - Recovery: one commit per category; revert the failing one.
  - Remaining gaps: register and documentation.
  - Compatibility decision: none.
- EP-M4: `docs/decision-register.md` passes the register tests and
  scenarios.
  - Requirements: RM-1.1.1 owners; INV-REG-1; INV-REG-2.
  - Acceptance: all gates, including `make markdownlint` and `make nixie`.
  - Conformance check:
    - Owners name only established roles; interim defaults match the design.
    - Gates and deadlines exist in `docs/roadmap.md`.
  - Recovery: revert the commit.
  - Remaining gaps: documentation.
  - Compatibility decision: none.
- EP-M5: documentation, ADR 0004, Phase 1 findings, and roadmap updated; plan
  `COMPLETE`.
  - Requirements: AGENTS.md documentation duties; INV-VERDICT-1 at document
    level.
  - Acceptance: every gate in `Validation and acceptance` passes; the
    verdict line in `docs/job-corpus.md` matches the audit.
  - Conformance check:
    - Terms of reference §9 and design §10 and §11 point to the register and
      corpus.
    - README makes no new capability claim.
    - Roadmap 1.1.1 checked.
  - Recovery: documentation commits revert independently.
  - Remaining gaps: Q1–Q8 stay open by design; task 1.1.2 works through the
    observations.
  - Compatibility decision: none.

## Documentation changes

- `docs/adrs/adr-0004-define-the-job-corpus-schema-and-reference-oracle.md`
  (new, title "Define the job corpus schema and reference oracle", status
  `Proposed`): context (no interpreter; RM-1.1.1), decision drivers, options
  considered (executable Markdown corpus; TOML corpus with a reference oracle
  and declared divergences; YAML corpus; Gherkin-only examples), chosen option,
  schema versioning (`schema = 1`; unknown keys rejected; any incompatible
  change bumps the version), consequences (reference scripts are maintained
  code; awk portability discipline; reference scripts are not user-effort
  evidence), and outstanding decisions (OBS-01 and OBS-02 for 1.1.2).
- `docs/job-corpus.md` (new): purpose and evidence status; how to read a job
  directory; a list of jobs linking to their directories (no copied data);
  "Phase 1 findings", listing OBS-01 to OBS-09 with their classification,
  affected contracts, questions, and recommendation, ending in a verdict line
  ("Verdict: proceed to 1.1.2 with OBS-01, OBS-02, and OBS-03 as its agenda");
  and how the corpus feeds tasks 1.1.2, 2.1.3, 2.2.2, 2.2.3, 3.2.2, 4.2.3,
  5.1.2, 5.2.1, and 5.2.2.
- `docs/decision-register.md` (new): as specified above.
- `docs/context.md` §2: add job, case, reference implementation, alternative,
  declared divergence, observation, and decision owner.
- `docs/design-contracts.md`: a short section naming the corpus schema as the
  evidence contract for later tasks and linking ADR 0004.
- `docs/pokie-design.md` §10: one paragraph naming the corpus as the input to
  differential checks, linking ADR 0004; §11: link the register.
- `docs/terms-of-reference.md` §9: replace "Owners are unassigned unless
  stated. Roadmap task 1.1.1 assigns decision owners" with a pointer to
  `docs/decision-register.md`; §7 Table 3: link the corpus from "Filtering and
  aggregation corpus".
- `docs/developers-guide.md`: section "Job corpus and decision register"
  covering layout, the red-first procedure for adding a job (including a
  user-sourced job with `provenance`), reference conventions (per-record
  decoding, failure prefixes, explicit binding transactions, no native `match`
  with guards, deterministic ordering), awk and shell conventions (POSIX only,
  explicit regular-expression validation, `LC_ALL=C`), declaring divergences
  and observations, maintaining the register and its parser constraints, module
  boundaries and their reuse policy, snapshot updates with `-n 0`, the `awk`
  requirement and `JOB_CORPUS_AWK`, and the Linux-only scope.
- `docs/users-guide.md`: short section "Representative jobs" explaining that
  the corpus shows what pokie is intended to do, that its programs are proposed
  and not executable, and where to read expected outcomes. The section links to
  the corpus instead of embedding fenced programs, because the documentation
  style guide requires every fenced example in a user-facing document to be
  executable and tested, and no pokie program can run yet.
- `docs/contents.md`: add the job corpus and register documents, and ADR 0004
  under "Proposed decision records".
- `docs/repository-layout.md`: add `tests/job_corpus/`, `tests/features/`,
  and `tests/__snapshots__/`.
- `README.md`: add `docs/job-corpus.md` to "Learn more" and point the
  Contributing paragraph at it; no capability claim changes.
- `typos.local.toml`: add only exact tokens the spelling gate flags, citing
  this plan; never exclude `tests/job_corpus/**`.
- `docs/roadmap.md`: change `- [ ] 1.1.1.` to `- [x] 1.1.1.` only after
  every gate passes.

## Concrete steps

Run all commands from the repository root, sequentially, never in parallel,
logging with `tee`:

```bash
BRANCH=$(git branch --show-current)
make fmt 2>&1 | tee /tmp/fmt-pokie-$BRANCH.out
make check-fmt 2>&1 | tee /tmp/check-fmt-pokie-$BRANCH.out
make typecheck 2>&1 | tee /tmp/typecheck-pokie-$BRANCH.out
make lint 2>&1 | tee /tmp/lint-pokie-$BRANCH.out
make test 2>&1 | tee /tmp/test-pokie-$BRANCH.out
make markdownlint 2>&1 | tee /tmp/markdownlint-pokie-$BRANCH.out
make spelling 2>&1 | tee /tmp/spelling-pokie-$BRANCH.out
make nixie 2>&1 | tee /tmp/nixie-pokie-$BRANCH.out
make audit 2>&1 | tee /tmp/audit-pokie-$BRANCH.out
make validate 2>&1 | tee /tmp/validate-pokie-$BRANCH.out
uv run --with 'slipcover' python -m slipcover --branch -m pytest -n auto \
  2>&1 | tee /tmp/coverage-pokie-$BRANCH.out
```

`make fmt` is listed because the ExecPlan itself is a Markdown target: editing
it can leave a table that `mdtablefix` re-pads, which `make check-fmt` reports
and only `make fmt` fixes. It runs **before** `make check-fmt` rather than
after it, because `make fmt` rewrites tracked files: a sequence that checks
first and formats second cannot log a passing `check-fmt` for the tree it
leaves behind, so a reader would have to re-run the check to learn whether the
formatted tree still passes. Formatting first makes every later gate —
`check-fmt` included — describe one fixed tree, which is also the tree that
gets committed. `make validate` is a separate target, while `make markdownlint`
also runs `make spelling`; `make audit` is the `pip-audit` gate named in
`AGENTS.md`. The coverage command must be run through
`uv run --with 'slipcover'`: `uv tool run` installs an isolated environment in
which `pytest` is not importable, so that form fails before collecting tests
rather than reporting coverage.

EP-M0 dependency step:

```bash
uv add --dev "pytest-bdd>=9.0.0,<10" "syrupy>=6.1.1,<7" "hypothesis>=6.169.4,<7"
```

Focused runs during EP-M1 to EP-M3:

```bash
uv run pytest tests/test_job_corpus_policy.py -v
uv run pytest tests/test_job_corpus_alternatives.py -v -k validate-user-records
```

Expected red transcript for a stub reference (abridged):

```plaintext
AssertionError: validate-user-records/design-example: expected b'1 2\n', observed b''
```

Expected green transcript at the end of EP-M3 (abridged):

```plaintext
test_reference_reproduces_expected[validate-user-records/design-example] PASSED
test_alternative_agrees_or_declares_divergence[validate-user-records/python-int-spellings/awk] PASSED
```

Commit after each milestone, and after each job category in EP-M3, with an
imperative subject under 50 characters.

## Validation and acceptance

Acceptance is behavioural:

1. `make test` passes with twenty-three passing reference parameters; awk and
   shell parameters pass, or skip with "awk not on PATH" only outside CI.
2. Changing `validate-user-records/design-example` to expect `1 3` fails
   with a message containing `expected b'1 3\n'` and `observed b'1 2\n'`;
   reverting restores green.
3. Removing the Q5 row from the register fails
   `test_repository_register_is_complete_and_consistent` with a report line
   naming `Q5`; reverting restores green.
4. Adding an observation of kind `contradiction` to any job makes the audit
   verdict `revise-contracts` and fails the repository audit test; reverting
   restores green.
5. `docs/job-corpus.md` and `docs/decision-register.md` pass
   `make markdownlint` and `make nixie`.

Red-Green-Refactor evidence for each milestone (red command and failure, green
command and pass, refactor rerun) is recorded in `Artefacts and notes`.

Quality criteria:

- Tests: `make test` passes; the CI coverage command passes.
- Verification: INV-ORACLE-1, INV-ORACLE-2, INV-COV-1, INV-REG-1,
  INV-REG-2, INV-FAIL-1, INV-VERDICT-1, LEM-LOAD-1, INV-ORDER-1, and
  INV-REPORT-1 discharged as described.
- Lint and type checking: `make check-fmt`, `make typecheck`, and
  `make lint` pass after each milestone.
- Documentation: `make markdownlint` (including spelling) and `make nixie`
  pass.

## Idempotence and recovery

Every step is repeatable. `uv add` is idempotent. Tests write inputs only to
temporary directories. Update snapshots without xdist, because concurrent
workers can corrupt the shared snapshot file:
`uv run pytest -n 0 tests/test_job_corpus_report.py --snapshot-update`. Review
every snapshot change in the diff, and delete obsolete snapshots, which syrupy
otherwise reports as unused. If a milestone fails midway, revert to the last
milestone commit with `git revert`.

## Artefacts and notes

These entries record observations at their individual checkpoints. `Progress`
and `Outcomes & retrospective` state the current milestone status.

- Owner decision and compensating red controls (2026-12-19): the project owner
  accepted the EP-M2 and EP-M3 red-first process deviation on 2026-12-19 and
  accepted the compensating verification below. The original red-first
  executions were not recorded and are not reconstructed. Each control made a
  temporary tracked edit, ran one focused command, and reverted the edit:
  - a stub `report.render_report` returning `""` made `uv run pytest -q -n 0
    tests/test_job_corpus_report.py` report `2 failed`;
  - an empty `docs/decision-register.md` made `uv run pytest -q -n 0
    tests/test_job_corpus_register.py::test_repository_register_is_complete_and_consistent`
    error with `EvidenceFormatError: docs/decision-register.md: : register
    markers not found`;
  - a stub `tests/job_corpus/jobs/aggregate-status-counts/reference.py`
    printing nothing made `uv run pytest -q -n 0
    tests/test_job_corpus_alternatives.py -k 'reference_reproduces_expected and
    aggregate-status-counts'` report `2 failed, 1 passed, 42 deselected`, the
    failures naming `aggregate-status-counts/access-log` and
    `aggregate-status-counts/invalid-utf8`.

EP-M2–EP-M5 were executed in sequence on 2026-12-18 and landed together in
commit `dc36b71`; the entries below preserve the command outcomes in milestone
order and state where a separate red or refactor transcript was not recorded.

- EP-M5 red–green–refactor (2026-12-18, committed as `dc36b71`): red:
  `make test` failed with `4 failed, 315 passed` in 6.33 seconds, the four
  scenario failures reporting
  `NameError: name 'RepositoryEvidence' is not defined` before the runtime
  import was added for pytest-bdd annotation resolution. Green: `make test`
  passed 319 tests with two snapshots in 5.87 seconds; `make lint` passed all
  ten sub-gates (Pylint 10.00/10, Interrogate 100%, four reasoned duplication
  exceptions); `make typecheck`, `make markdownlint`, `make spelling`,
  `make nixie`, `make audit`, `make validate`, `make test-workflow-contracts`,
  and `make build` passed; the container mawk alternative run passed 24 and
  deselected 21; the SlipCover command passed 319 tests with one warning and
  measured first-party coverage 3312/3407 = 97.21%, within the one-point
  tolerance of the 98.04% baseline. Refactor: `make fmt` after the
  documentation edits rewrote formatting, and `make test` was rerun afterwards,
  passing 319 tests with two snapshots in 29.33 seconds. No separate
  refactor-only failure was recorded.

- EP-M4 red–green–refactor (2026-12-18, committed as `dc36b71`): red:
  `uv run pytest -q -n 0 tests/test_job_corpus_register.py
  tests/test_job_corpus_scenarios.py -v`
  reported `4 failed, 20 passed, 4 errors` in 2.52 seconds; all four failures
  and four errors were `FileNotFoundError` for `docs/job-corpus.md` during the
  intermediate file move. Green: after the scenario support module and
  documents were in place, the same focused run passed 28 tests in 1.88 seconds;
  `uv run ty check tests/test_job_corpus_scenarios.py
  tests/steps/job_corpus_support.py`
  passed; the focused register, scenario, alternative, report, boundary, and
  dead-code suite passed 93 tests with two snapshots in 4.52 seconds. Refactor:
  no separate refactor-only rerun was recorded for this milestone; the 93-test
  run followed formatting and lint repairs to the same files.

- EP-M3 red–green–refactor (2026-12-18, committed as `dc36b71`): red: the
  per-category stub-reference red runs specified in Stage D were not separately
  captured in the transcript or logs, because each job's manifest, reference,
  and alternatives were written before the first focused execution; that
  failure output is not recoverable. The first retained failing run after the
  corpus content was added was the dead-code guard once the new jobs consumed
  previously whitelisted tags:
  `uv run pytest -q -n 0 tests/test_job_corpus_dead_code.py -v` reported
  `1 failed, 1 passed` in 0.72 seconds with
  `AssertionError: stale whitelist entries`. Green:
  `uv run pytest -q -n 0 tests/test_job_corpus_alternatives.py` passed 45 tests
  in 1.69 seconds; after removing the stale whitelist entries, the dead-code
  guard passed 2 tests in 0.74 seconds; the container mawk command (with `git`
  installed for the uv dependency fetch) passed 24 and deselected 21. Refactor:
  no standalone refactor-only rerun was recorded for the corpus content; the
  dead-code cleanup rerun is recorded above, and later full runs are recorded
  under EP-M5.

- EP-M2 red–green–refactor (2026-12-18, committed as `dc36b71`): red: no
  failing pre-implementation run for the report renderer, Markdown evidence
  adapter, or register/report tests survives; the adapters and tests were
  written together and first ran green, so a red transcript cannot be
  recovered. The baseline before that work was
  `uv run pytest -q
  tests/test_job_corpus_toml.py tests/test_job_corpus_policy.py
  tests/test_job_corpus_audit.py --timeout=30`,
  which passed 127 tests in 1.03 seconds. Green:
  `uv run pytest -q -n 0 tests/test_job_corpus_report.py --snapshot-update`
  generated two snapshots and passed 2 tests in 0.04 seconds;
  `uv run pytest -q -n 0 tests/test_job_corpus_register.py
  tests/test_job_corpus_report.py`
  passed 14 tests with two snapshots in 0.14 seconds. Refactor: no separate
  EP-M2 refactor rerun was recorded; later scenario and full-suite reruns are
  recorded under EP-M4 and EP-M5.

- EP-M1 full-gate attempt 15 (2026-10-30): all required formatting, type,
  lint, test, documentation, spelling, diagram, audit, Makefile, and coverage
  checks passed sequentially. Tests and coverage each passed 155 tests. Audit
  found no known vulnerabilities, retaining the documented Git-package
  limitation. Logs: `/tmp/pokie-m1-r15-*.out`.

- EP-M1 full-gate attempt 14 (2026-10-30): all required gates, audit,
  Makefile validation, and coverage passed sequentially; tests and coverage
  each passed 154 tests (`/tmp/pokie-m1-r14-*.out`). A later positive
  pure-property control exposed a false positive beyond those checks.
- EP-M1 pure-property refinement: all 71 policy/boundary checks pass
  (`/tmp/pokie-m1-review6-pure-green.out`); full gates and reassessment of this
  refined candidate are pending.

- EP-M1 review round 6: CLI 0.9.1 completed `416b7b9..faba0a6`, exit 0,
  with three findings (`/tmp/pokie-m1-coderabbit-r6.out`). The two alias
  suggestions were reconciled by preserving the permitted pure-path exception
  through normalization. The reserved `gap` token now produces one placement
  finding when misplaced, independently of its presence in evidence cells. Red:
  three expected assertion failures (`/tmp/pokie-m1-review6-red.out`); green:
  70 policy/boundary checks passed (`/tmp/pokie-m1-review6-green.out`). Full
  gates and follow-up review are pending.

- EP-M1 full-gate attempt 13 (2026-10-29): all required formatting, type,
  lint, test, documentation, spelling, diagram, audit, Makefile, and coverage
  checks passed sequentially. Tests and coverage each passed 148 tests. Audit
  found no known vulnerabilities, retaining the documented Git-package
  limitation. Logs: `/tmp/pokie-m1-r13-*.out`.

- EP-M1 review round 5: CLI 0.9.1 completed `416b7b9..ce82f37`, exit 0,
  with one boundary-refactor finding (`/tmp/pokie-m1-coderabbit-r5.out`).
  Import and attribute checks now share one parsed tree, and attribute
  extraction uses a pattern-matching generator. Direct measurement reduced
  parsing from 12 calls to six for the six implemented domain modules
  (`/tmp/pokie-m1-review5-parse-control.out`); all 13 boundary controls passed
  (`/tmp/pokie-m1-review5-green.out`). The unchanged behavioural controls
  verify this refactor; full gates and reassessment were pending at this
  checkpoint.

- EP-M1 full-gate attempt 12 (2026-10-29): all required formatting, type,
  lint, test, documentation, spelling, diagram, audit, Makefile, and coverage
  checks passed sequentially. Tests and coverage each passed 148 tests. Audit
  found no known vulnerabilities, retaining the documented Git-package
  limitation. Logs: `/tmp/pokie-m1-r12-*.out`.

- EP-M1 review round 4: CLI 0.9.1 completed `416b7b9..f888a4f`, exit 0,
  with two test-maintenance findings (`/tmp/pokie-m1-coderabbit-r4.out`).
  Policy assertions now name their specific conditions, and the duplicate
  identity test synthesizes its own observation. Directly invoking that test
  with an observation-free template failed before the repair
  (`/tmp/pokie-m1-review4-red.out`) and passed afterwards
  (`/tmp/pokie-m1-review4-green-control.out`). Policy and property checks
  passed 54 tests (`/tmp/pokie-m1-review4-green.out`). Conformance controls
  also cover zero/multiple references and evidence-only `gap` tokens. Full
  gates and follow-up review were pending at this checkpoint.

- EP-M1 full-gate attempt 11 (2026-10-29): all required formatting, type,
  lint, test, documentation, spelling, diagram, audit, Makefile, and coverage
  checks passed sequentially. Tests and coverage each passed 144 tests. Audit
  found no known vulnerabilities, retaining the documented Git-package
  limitation. Logs: `/tmp/pokie-m1-r11-*.out`.

- EP-M1 review round 3: CLI 0.9.1 completed `416b7b9..083439b`, exit 0,
  and emitted seven findings covering five concerns
  (`/tmp/pokie-m1-coderabbit-r3.out`). Repeated requests about retrospective
  wording and script identity share one repair each. Boundary diagnostics now
  include offending values; audit assertions describe each contract; shared
  reference selection is a session fixture. A two-script control failed on
  ambiguous divergence subjects (`/tmp/pokie-m1-review3-red.out`) before the
  subject fix. The focused policy, comparison, audit, property, boundary, and
  whitelist checks then passed (85 tests, `/tmp/pokie-m1-review3-green.out`).
  Full gates and follow-up review are pending.

- EP-M1 full-gate attempt 10 (2026-10-29): `make fmt`, `make check-fmt`,
  `make typecheck`, `make lint`, `make test`, `make markdownlint`,
  `make spelling`, `make nixie`, `make audit`, `make validate`, and the
  SlipCover command all passed. Tests and coverage each passed 144 tests;
  coverage emitted the documented pytest assertion-rewrite warning. Audit found
  no known vulnerabilities, with the Git-only lint package outside the PyPI
  advisory check. Logs: `/tmp/pokie-m1-r10-*.out`.

- EP-M1 property falsification control (2026-10-29): in one disposable
  interpreter, coverage and register policy returned fixed empty tuples, and
  verdict policy returned fixed `proceed`. All three property models failed on
  assertion differences; the XML receipt confirmed exactly those three failures
  and no execution errors. No tracked source was changed. Evidence:
  `/tmp/pokie-m1-property-negative-controls.out` and matching `.xml`.
  Subsequent full candidate gates use the restored, unmodified policy functions.

- EP-M1 full-gate attempt 9 (2026-10-29): all required targets, including
  audit, Makefile validation, and the coverage command, passed. Tests and
  coverage each passed 141 tests (`/tmp/pokie-m1-r9-*.out`; the completed
  standalone spelling log is `/tmp/pokie-m1-r9-spelling-2.out`). This is the
  record of the 141-test result for full-gate attempt 9.
- EP-M1 review round 2: CLI 0.9.1 reviewed `416b7b9..93f2934`, completed
  with exit 0, and emitted 12 findings covering eight underlying concerns
  (`/tmp/pokie-m1-coderabbit-r2.out`). Repeated requests for parameter docs,
  fixture independence, and divergence causes share one repair each. The later
  full-gate attempt 10 superseded this checkpoint with 144 tests. Public
  parameters are documented; match-based script selection and separate
  divergence causes are implemented. Tests derive metadata and outputs from
  their inputs and construct their own observation values. Red: the combined
  divergence-defect control failed (`/tmp/pokie-m1-review2-red.out`). Green: 83
  focused checks passed (`/tmp/pokie-m1-review2-green.out`). Full gates and
  follow-up review were pending at this checkpoint.

- EP-M1 review round 1:
  `coderabbit review --agent --committed --base-commit 416b7b91f9ab99811d88b628dcbe6e6debf8a255`
  completed, exit 0, CLI 0.9.1 (`/tmp/pokie-m1-coderabbit.out`). All four
  findings were verified and repaired. Red: four assertion failures
  (`/tmp/pokie-m1-review-red.out`); green: 57 policy/boundary tests passed
  (`/tmp/pokie-m1-review-green.out`). Full gates and follow-up review were
  pending at this checkpoint.

- EP-M1 full-gate attempt 6 (2026-10-29): the fixed candidate passed
  `make fmt`, `make check-fmt`, `make typecheck`, `make lint`, `make test` (134
  passed), `make markdownlint`, `make spelling`, `make nixie`, `make audit`,
  `make validate`, and the SlipCover command (134 passed, one pytest
  assertion-rewrite warning). Logs: `/tmp/pokie-m1-r6-*.out`. Audit found no
  known vulnerabilities; the Git-only lint package remains outside the PyPI
  advisory check. Local milestone review remains pending.

- EP-M1 full-gate attempt 5: formatting, type checking, lint, tests (134
  passed), Markdown lint, spelling, Nixie, Makefile validation, and the
  coverage command passed (`/tmp/pokie-m1-r5-*.out`). Audit failed on two
  unchanged transitive dependencies (`/tmp/pokie-m1-r5-audit.out`). Full
  candidate gates are being repeated after the narrow lockfile repair.

- EP-M1 full-gate attempt 4: `make fmt`, `make check-fmt`, and
  `make typecheck` passed. `make lint` passed Ruff, Interrogate, both Pylint
  tiers, Skylos, and Vulture, then failed the duplication sub-gate on two
  similar test families (`/tmp/pokie-m1-r4-lint.out`). Tests and subsequent
  gates were not run for this candidate. No M1 commit or review was made.

- EP-M1 red (2026-10-29): `uv run pytest -q -n 0` on the policy and
  comparison tests produced six assertion failures against deliberate fixed
  stubs, without import failures (`/tmp/pokie-m1-red.out`). Green plus
  boundary, audit, property, and whitelist checks: 70 passed in 0.70 seconds
  (`/tmp/pokie-m1-focused2.out`). Full milestone acceptance remains pending.

Planning prototypes (2026-10-15; CPython 3.14, GNU Awk 5.3.0, and mawk 1.3.4
20240123 in `ubuntu:24.04`; mawk and GNU Awk agreed on every case):

```plaintext
filter-server-errors      /upload /health /report
filter-missing-email      2 4 5
filter-first-timeouts     timeout 1 / timeout 2 / read 4
filter-skip-comments      error: ERROR disk full now / long: 2 / long: 4
validate-user-records     reference 1 2 (int spellings: 3 0); awk 1 2 (int spellings: 1 2)
validate-request-ids      00ff 12 / 1a2b 007 / malformed 2
validate-optional-unit    10 bytes / 2048 bytes / unknown unit parsec / 4 bytes
validate-last-good-uid    awk 42 1; native Python match leaks uid = -1
aggregate-status-counts   200 3 / 404 1 / 503 1 (awk and shell pipeline)
aggregate-endpoint-latency /a 20.00 / /b 4.00 / rejected 2 of 7; float spellings: reference 1 of 2, awk 2 of 2
filter-error-lines invalid ok ERROR one, then UnicodeDecodeError, status 1
```

## Interfaces and dependencies

Development dependencies (group `dev`): `pytest-bdd>=9.0.0,<10`,
`syrupy>=6.1.1,<7`, and `hypothesis>=6.169.4,<7`. Standard library: `tomllib`,
`subprocess`, `tempfile`, `dataclasses`, `enum`, `typing`, `ast` (boundary test
only).

Layout (all under `tests/`, imported as `job_corpus` via
`pythonpath = ["tests"]`):

```plaintext
tests/job_corpus/__init__.py          package docstring: scope and reuse policy
tests/job_corpus/model.py             corpus domain types
tests/job_corpus/findings.py          Finding, FindingKind, Agreement, Verdict, CaseResult, AuditReport
tests/job_corpus/policy.py            pure validation policy
tests/job_corpus/register_policy.py   register and evidence policy
tests/job_corpus/comparison.py        compare_outcome, evaluate_agreement
tests/job_corpus/audit.py             audit_corpus, verify_case
tests/job_corpus/report.py            render_report
tests/job_corpus/ports.py             ProgramRunner
tests/job_corpus/vulture_whitelist.py names Vulture cannot see through TOML text
tests/job_corpus/adapters/toml_jobs.py       load_jobs, EvidenceFormatError
tests/job_corpus/adapters/markdown_docs.py   load_register, load_roadmap_task_ids
tests/job_corpus/adapters/process_runner.py  ProcessRunner, awk_version
tests/job_corpus/jobs/<job-id>/       job.toml, program.pokie, reference.py, alternative.awk, alternative.sh
tests/data/                           sample_job.toml, malformed_jobs.json, carriage_return_sources.json
tests/steps/job_corpus_support.py     scenario state, job selection, replacement builders
tests/steps/job_corpus_policy.py      CI and missing-awk guard policy
tests/steps/job_corpus_execution.py   case execution and recorded-result accessors
tests/steps/shell_awk.py              shell command-position inspection for the awk guard
tests/steps/shell_substitutions.py    command-substitution extraction and masking
tests/conftest.py                     Hypothesis profiles; AwkFacts, collect_awk_facts, report_header_line; session fixtures
tests/features/job_corpus.feature
```

Every entry in that layout exists in this candidate. The report renderer
(`report.py`) was delivered in EP-M2 and the register and roadmap document
parsers (`adapters/markdown_docs.py`) in EP-M4, so the layout describes the
implemented boundary rather than a planned one. The shell inspection moved to
`tests/steps/shell_awk.py` during the formal-review repairs so unquoted
newlines are command separators while quoted newlines and continuations keep
their shell meaning.

The awk the corpus runs is resolved once, at `pytest_configure`, and stored on
the session stash under `AWK_FACTS_KEY` as an `AwkFacts` record.
`collect_awk_facts` resolves `JOB_CORPUS_AWK` ahead of `PATH` and probes only
the executable it resolved; `report_header_line` renders the stored facts, so
the report header never probes a second time. Shell children receive that
selected executable as `JOB_CORPUS_AWK`, and the shell guard recognizes both a
literal `awk` command and a `JOB_CORPUS_AWK` expansion, so a pipeline uses the
validated executable even when `PATH` provides a different awk or none. Both
the discovery and the probe are injectable parameters, which is what lets the
tests exercise an absent, pinned, or misbehaving awk without depending on the
host's. The session fixtures are `corpus_root`, `repository_jobs`,
`process_runner_instance`, and `reference_implementation`; the last selects a
reference and its job together, so a test never depends on the order
alternatives happen to be declared in.

`tests/data/` holds the case tables that would otherwise be long inline
literals: `sample_job.toml` is the known-valid job each mutation is derived
from, `malformed_jobs.json` holds the mutation triples, and
`carriage_return_sources.json` holds the sources the carriage-return scan must
refuse and accept, including divergence `stdout` sources. Each table is
expanded with `pytest.param`, so adding a case is a data edit rather than a
Python edit.

Domain types (frozen, slotted dataclasses and `enum.StrEnum` members, as
`.rules/python-00.md` prefers):

```python
type Alternative = ScriptImplementation | DescribedAlternative


class Failure(enum.StrEnum):
    NONE = "none"
    STATIC = "static"
    INITIALIZATION = "initialization"
    INPUT = "input"
    GUARD = "guard"
    ADAPTER = "adapter"
    ACTION = "action"
    END = "end"
    BROKEN_PIPE = "broken-pipe"


@dataclasses.dataclass(frozen=True, slots=True)
class InputFile:
    name: str
    content: bytes


@dataclasses.dataclass(frozen=True, slots=True)
class ExpectedOutcome:
    stdout: bytes
    exit_status: int
    failure: Failure


@dataclasses.dataclass(frozen=True, slots=True)
class ScriptImplementation:
    kind: ScriptKind  # reference, awk, shell; pokie is added by task 2.1.3
    path: PurePosixPath  # relative to the corpus root
    args: tuple[str, ...]
    comparison: Comparison
    divergences: tuple[Divergence, ...]


class ProgramRunner(typ.Protocol):
    def run(self, implementation: ScriptImplementation, case: JobCase) -> ObservedOutcome: ...


def verify_case(
    job: CorpusJob, implementation: ScriptImplementation, case: JobCase, runner: ProgramRunner
) -> CaseResult: ...


def audit_corpus(
    jobs: cabc.Sequence[CorpusJob],
    register: cabc.Sequence[RegisterEntry],
    task_ids: cabc.Sequence[str],
    findings_text: str,
) -> AuditReport: ...
```

The remaining types follow the same pattern: `JobCategory`, `QuestionId`,
`CaseTag`, `ScriptKind`, `DescribedKind` (`status-quo`, `prior-art`),
`Comparison` (`exact`, `sorted-lines`), `ObservationKind`, `EvidenceStatus`;
`ObservedOutcome(stdout, stderr, exit_status, timed_out)`,
`JobCase(case_id, tags, operands, inputs, expected, earliest_task)`,
`Divergence(case_id, reason, stdout, exit_status)`,
`DescribedAlternative(kind, tool, description)`, `ProposedProgram(path, args)`,
`Observation(observation_id, kind, contracts, questions, summary)`,
`CorpusJob(job_id, title, category,
goals, decisions, contracts, evidence_status, provenance, program,
alternatives, cases, observations)`,
and
`RegisterEntry(question, owner,
evidence_tasks, decide_before, gates, corpus_evidence)`.
`task_ids` is an ordered sequence so deadline ordering can be checked. Fields
whose only consumer is a later milestone, and the `StrEnum` members that TOML
text resolves at runtime, are declared in
`tests/job_corpus/vulture_whitelist.py` and checked against Vulture by
`tests/test_job_corpus_dead_code.py`; see `Surprises & discoveries`.

`job.toml` schema (version 1):

```toml
schema = 1
id = "validate-user-records"
title = "Count accepted and rejected user records"
category = "capture-validation"
goals = ["G2", "G3"]
decisions = ["Q1", "Q5", "Q6"]
contracts = ["DC-1", "DC-3", "DES-5"]
evidence_status = "Assumption"
provenance = ["docs/design-contracts.md §1"]
program = { path = "program.pokie", args = [] }

[[alternatives]]
kind = "reference"
path = "reference.py"

[[alternatives]]
kind = "awk"
path = "alternative.awk"
comparison = "exact"
divergences = [
  { case = "python-int-spellings", reason = "awk accepts only ASCII decimals.", stdout = "1 2\n", exit_status = 0 },
]

[[alternatives]]
kind = "prior-art"
tool = "PAWK"
description = "pawk -B with a regex filter and the capture tuple m; conversion errors need try/except."

[[alternatives]]
kind = "status-quo"
description = "A Python loop combining re.search, try/except ValueError, and a Counter."

[[cases]]
id = "design-example"
tags = ["malformed-record", "guard-rejection", "adapter-rejection"]
operands = ["users.log"]
inputs = [{ name = "users.log", text = "user=ada uid=42\nuser=lin uid=no\nuser=sam uid=-1\n" }]
expected = { stdout = "1 2\n", exit_status = 0, failure = "none" }
earliest_task = "4.1.2"

[[observations]]
id = "OBS-05"
kind = "ergonomic-smell"
contracts = ["DC-3"]
questions = ["Q6"]
summary = "int accepts non-ASCII digits, digit separators, and signs."
```

Signposted skills for the implementer: `execplans` (keep this plan current),
`hexagonal-architecture` (keep the single port and pure core), `python-router`,
then `python-data-shapes` (frozen dataclasses and tagged unions),
`python-types-and-apis` (protocols), `python-testing` (fixtures,
parameterization, syrupy), `hypothesis` (properties),
`python-errors-and-logging` (`EvidenceFormatError`), `leta` (navigation),
`en-gb-oxendict-style` (documentation), and `commit-message`.

Signposted documents: `docs/terms-of-reference.md` §§3–9,
`docs/pokie-design.md` §§1–6, 9–11, `docs/design-contracts.md` §§1, 3–4,
`docs/context.md`, ADRs 0001–0003, `docs/developers-guide.md`,
`docs/documentation-style-guide.md` (ADR naming convention and template),
`docs/scripting-standards.md` (subprocess hygiene), and
`docs/complexity-antipatterns-and-refactoring-strategies.md` (guard clauses,
dispatch tables, extract method, and the warning against speculative layering;
the repository's cyclomatic-complexity limit is 8).

## Revision note

- 2026-10-15: initial draft.
- 2026-10-15: revised after a five-reviewer expert panel. Changes: separated
  the reference oracle from user-facing alternatives and dropped line counts;
  reduced the architecture to a pure core plus one `ProgramRunner` port;
  aligned failure categories with design-contracts §4 Table 2; added typed
  observations, an audit verdict, and the "Phase 1 findings" section as the
  go/no-go output to 1.1.2; added `validate-last-good-uid` (binding isolation)
  and `filter-skip-comments` (`next`, several rules, standard input), an
  `invalid-utf8` aggregation case, digit-separator and empty-unit cases, CLF
  inputs, and public provenance; fixed lexing, divergence reasons, and vacuous
  tags; moved inputs inline to avoid `*.log` ignores; added shell and prior-art
  alternatives; corrected register gates and added deadlines, gaps, and interim
  defaults; added environment allowlists, mawk verification, CI-aware awk
  skipping, Hypothesis profiles, coverage-ratchet checks, Vulture
  configuration, and a model-checked order property. Effect: eleven jobs and
  eighteen cases; the milestones keep their order, and EP-M0 now proves the
  toolchain on realistic code.
- 2026-10-15: re-verified the load-bearing external sources with Firecrawl
  once credits were restored (POSIX awk, runner image contents, pytest-bdd
  9.0.0, syrupy 6.1.1). No conclusion changed; evidence citations in `Risks`,
  `Surprises & discoveries`, and AXIOM-3 were strengthened.
- 2026-10-15: adopted the repository's new decision-record naming
  convention (`docs/adrs/adr-nnnn-title-slug.md`,
  `docs/rfcs/rfc-nnnn-title-slug.md`) and the refreshed documentation style
  guide. ADR citations and trace identifiers now use four digits (ADR-0002,
  ADR-0003), and the planned record is
  `docs/adrs/adr-0004-define-the-job-corpus-schema-and-reference-oracle.md`.
  The users' guide change now avoids fenced programs, following the refreshed
  guide's tested-example rule. No milestone, obligation, or acceptance
  criterion changed.
- 2026-11-01: reviewed `4a90b28` and repaired its findings. The awk probe now
  decodes with `errors="replace"`, so a banner that is not valid UTF-8 is read
  with replacement characters rather than raising out of `pytest_configure`; a
  probe that raises `UnicodeDecodeError` anyway is covered by the named failure
  tuple and reports no banner. The `ty` configuration request was answered with
  evidence instead of a change, because the whitelist module already resolves;
  and this plan records the review, the raised file limit, the `tests/data/`
  case tables, and the interface names the developer guide now relies on.
  Effect: same corpus and same contracts, one fewer way for a host awk to break
  collection.
- 2026-11-01: reviewed `7a6285b` and repaired its findings. The `toml_values`
  module docstring now states the scanner's actual multiline `text` rule;
  `_corpus_path` refuses an absolute path or a `..` component before joining,
  so a job can only execute its own scripts; and two Hypothesis tests cover the
  sorted-line comparison, both directions (permutations agree; changed bytes,
  counts, terminator, status, and timeout are rejected). The developer guide
  records the path rule. The docstring prose in eleven touched modules was
  condensed to bring the candidate back inside the net-line budget. Effect:
  same corpus, same acceptance criteria, and a loader that cannot run a foreign
  script.
- 2026-12-18: repaired the two findings of hosted assessment
  `PLAN-1-1-1-20261218-02`. Shell pipelines now receive the selected awk as
  `JOB_CORPUS_AWK` rather than resolving `awk` from `PATH`, and
  `Artefacts and notes` records the available EP-M2–EP-M5 red–green–refactor
  evidence while naming the transcripts that were not captured. Effect: the
  same corpus and contracts, with shell awk selection independent of `PATH` and
  complete milestone evidence.
