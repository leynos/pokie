# Developer guide

This guide explains the contributor workflow for pokie's development scaffold.
The interpreter is not implemented. Begin with the
[technical design](pokie-design.md), `docs/pokie-design.md`, the
[design contracts](design-contracts.md), `docs/design-contracts.md`, and the
[repository layout](repository-layout.md), `docs/repository-layout.md`. The
[contents](contents.md) indexes accepted and proposed decision records and the
roadmap.

## Design and interface maintenance

Record semantics and compiler boundaries live in the design and structured
contracts, not in generated scaffold modules. Proposed ADRs require explicit
ratification and evidence; do not describe their capabilities as delivered.
Store architectural decision records as `docs/adrs/adr-nnnn-title-slug.md` and
requests for comments as `docs/rfcs/rfc-nnnn-title-slug.md`, where `nnnn` is
the four-digit, zero-padded sequence number and `title-slug` is the title in
kebab case; the [documentation style guide](documentation-style-guide.md)
defines the required sections. Update the user's guide when a roadmap slice
ships user-visible behaviour.

Before adding runtime helpers, search for existing equivalents. New helpers
must serve a defined compiler or execution feature, with scope and reuse policy
documented in the design/contracts. Keep extension registration interfaces
synchronized with ADR 0003 and this guide when they are selected.

## Local workflow

The public entrypoint for formatting, linting, type checking, tests, Markdown
checks, dependency auditing, and Makefile validation is `make all`. It runs
these targets in sequence. Narrower Make targets may be used while
investigating a failure, then reconcile the changes with the aggregate gate.

The lint standards follow
[`leynos/episodic` at `e43240306dec55437547c8f43cf0c6a5ed040fd2`](https://github.com/leynos/episodic/tree/e43240306dec55437547c8f43cf0c6a5ed040fd2),
using the shared `df12-python-lints` v0.4.0 package and its `df12-skylos` and
`df12-duplication` helper commands. Keep those helpers as shared tools; do not
copy their implementation scripts into this repository. The `df12-duplication`
helper installs the configured Nose 0.20.0 detector before running its
repository checks.

`PYTHON_TARGETS` discovers tracked and non-ignored, untracked `.py` and `.pyi`
files across the repository, including tests, scripts, and local GitHub
actions. Ruff, Interrogate, Pylint, the DF12 Pylint rules, and `ty` cover those
Python files. Interrogate requires 100% docstring coverage across that full
target set. `ambrleaks` checks the test suite.

The shared Skylos command scans the checkout for dead code. Skylos 4.33.2
classifies test paths as entry points, so pinned Vulture 2.16 also checks
`tests/` at its 60% minimum confidence. It exempts only `test_*` and
`pytestmark` names, while still checking their bodies. The shared duplication
command checks supported source files under `pokie/`, `tests/`, `scripts/`, and
`.github/`; documentation is outside its roots. A considered duplication
exception is recorded in `[[tool.duplication_gate.allow]]` in `pyproject.toml`,
naming every location in its family and why the copy stays; add one only when
the repeated call is a public entry point used in genuinely different roles,
never to avoid extracting shared logic. These source tools do not analyse YAML
syntax. `make yamllint` checks every tracked YAML file, `action-validator`
checks local action manifests, and Actionlint checks workflows plus adapted
local actions; Actionlint also checks shell steps through ShellCheck. The local
`scripts/action_workflow.py` adapter projects composite action inputs and steps
into a workflow for Actionlint. The `lint-actions` loop runs `action-validator`
for every action, then pipes the adapter's output to Actionlint only when it
contains a composite workflow; valid Node and Docker actions produce no
projection. The adapter reports file, YAML, and minimal-shape errors with the
manifest path. Its pure projection helper is scoped to this Actionlint bridge,
not a general action schema validator. PEP 723 metadata declares its Cyclopts
and PyYAML dependencies; run it with
`uv run --script scripts/action_workflow.py ACTION` outside the project
environment.

Local runs need `yamllint` on `PATH`, as they already need `actionlint`.
Install the version CI uses with `uv tool install 'yamllint==1.38.0'`.

Ruff and `ty` are pinned to `0.17.8` and `0.0.56`, respectively, in the
Makefile, development dependencies, and Continuous Integration (CI). Bump
either deliberately and update all locations together, then resolve any new
diagnostics in the same change.

Every uv call but the spelling builder's goes through the vendored
`scripts/uv_gate.py` helper (`UV_GATE`), which `make` runs with `python3` 3.9
or newer. It finds `uv` on `PATH` (outside `~/.lody`), uses the global uv cache
and runs offline first with at most one online attempt; there is no `UV`
override. `make build` runs `prepare`, so a stale `uv.lock` fails the build
instead of being rewritten. `scripts/uv_gate.py` is the shared-actions helper
copied byte for byte: update it by copying the canonical file, never by editing
it, and it is excluded from the Python targets and from the duplication gate. A
`uv` that reports only `Git operation failed` for a Git source missing from the
cache is not retried online by the helper: warm the cache once with
`uv tool run` on that source. The helper was verified here with uv 0.13.7,
which names the offline reason for a cold cache; an older uv needs that warm-up
before the first `make` run.

Mutation runs copy `scripts/`, `.github/`, `Makefile`, `pyproject.toml`,
`docs/`, and the committed coverage baseline through `[tool.mutmut] also_copy`
so the tooling-contract tests retain their inputs in the isolated mutation tree.

`make check-fmt` checks Python formatting with Ruff and Markdown formatting with
`mdtablefix` v0.6.1. CI installs that formatter through the shared
`install-mdtablefix` action. Run `make fmt` to apply both formatters.

Run `make audit` as the dependency vulnerability gate. It runs `pip-audit` for
Python dependencies, and Rust-enabled projects also run `cargo audit` from the
`rust_extension` crate directory.

## Corpus harness

The representative corpus harness lives under `tests/job_corpus/`. Its frozen
values and pure policies describe corpus evidence. `policy.py` provides the
validation interface; `register_policy.py` owns decision-register deadlines,
owners, and evidence-set checks, re-exported through `policy.py`. This feature
split keeps the documented interfaces within the code-file size limit.

Reuse these helpers within the corpus harness. Keep document parsing and
process execution in adapters, and supply loaded values to `audit_corpus`. The
domain boundary test includes every implemented policy module, including
`register_policy.py`, and rejects adapter dependencies through absolute or
relative imports. The checker normalizes `pathlib` import aliases before
inspecting access: `pl.PurePosixPath` remains valid after
`import pathlib as pl`, while `pl.Path.cwd()` is rejected under the same
pure-path restriction.

The session-scoped `reference_implementation` fixture selects a loaded job and
its reference by script kind, and shares that pair across policy, comparison,
and audit tests. Keep this fixture within the corpus tests.

Case tables that would otherwise be long inline literals live in `tests/data/`:
`sample_job.toml` is the known-valid job each mutation is derived from,
`malformed_jobs.json` holds the mutation triples, and
`carriage_return_sources.json` holds the sources the carriage-return scan must
refuse and accept, including divergence `stdout` sources. Each table is
expanded with `pytest.param`, so adding a case is a data edit rather than a
Python edit and the modules stay readable.

### Contributor contract

The harness is test-only: it runs corpus implementations as child processes and
never changes the `pokie/` package, so a change here alters proof rather than
product behaviour.

Three development dependencies carry distinct roles:

- `pytest-bdd` drives the behavioural scenarios in `tests/features/`. Scenarios
  are discovered through `bdd_features_base_dir` and bound to step definitions
  by decorator, which is why `pyproject.toml` lists `@given`, `@when`, and
  `@then` under `[tool.vulture] ignore_decorators`.
- `hypothesis` generates the invariant cases in
  `tests/test_job_corpus_properties.py`. `tests/conftest.py` registers a
  `default` profile with no deadline, because the harness runs child processes
  and coverage instrumentation can make a merely slow run miss one, and a `ci`
  profile that derandomizes so a hosted failure is reproducible from its seed.
- `syrupy` is available for snapshot tests of multivariant output. The report
  snapshots live in `tests/__snapshots__/`; add one only for a stable output
  boundary, paired with semantic assertions for the behaviour it represents.

`testpaths` and `pythonpath` both point at `tests/`, so the harness imports as
`job_corpus` and `conftest`. `empty_parameter_set_mark` is `fail_at_collect`: a
corpus yielding no cases is a collection error, not a silently skipped
obligation.

`model.py` and the pure policy modules hold frozen values and decisions and may
not import an adapter. `ports.py` declares the single port, `ProgramRunner`,
whose `run(implementation, case)` returns an `ObservedOutcome` and never
decides correctness, plus `EvidenceFormatError`. Everything that parses a
document or starts a program lives in `tests/job_corpus/adapters/`:
`toml_source.py` scans supplied text for a carriage return that `tomllib` would
normalize away in input `text` and divergence `stdout` fields, `toml_values.py`
and `toml_jobs.py` walk the schema, and `process_runner.py` materializes inputs
and runs a child.

`toml_jobs.load_job(document_text, relative)` decodes one document supplied as
text; `toml_jobs.load_jobs(corpus_root)` is the only function that reads files,
globbing `jobs/<job-id>/job.toml` with `newline=""` so the source scan still
sees a carriage return.

A `path` in `job.toml` is resolved against the job directory that names it, and
is refused if it is absolute or contains a `..` component. Joining either would
run a script from outside the job, so the domain keeps a corpus-relative path
that names exactly one file.

`comparison.compare_outcome` answers whether stdout and exit status agree under
a `Comparison`; `comparison.evaluate_agreement` classifies a case against its
divergence declarations. A declared divergence carries the alternative outcome
it expects (`stdout` or `hex`, plus `exit_status`), so a declaration whose case
now agrees is stale and a timeout, crash, or unrelated output is an unexpected
difference. `audit.verify_case(job, implementation, case, runner)` runs one
case through the port and keeps the observation, the classification, and any
reference diagnostic.
`audit.audit_corpus(jobs, register, task_ids, findings_text)` takes loaded
values only and returns an `AuditReport` of ordered findings with a separate
contract verdict.

Every loader failure is an `EvidenceFormatError` carrying the corpus-relative
path and the dotted TOML key, rendered as `<path>: <key>: <message>`. A defect
in the document as a whole, such as invalid TOML or an unknown root key, keeps
the empty key position, so it reads `job.toml: : invalid TOML: …`. `schema` is
version 1 and is compared against an integer constant: Python makes `True == 1`
and `1.0 == 1`, so a boolean or float version is refused rather than read as
version 1.

`ProcessRunner` always passes an argument list, never a shell, and gives each
child an explicit environment allowlist: a reference runs under
`sys.executable -I`, and the awk and shell alternatives under `LC_ALL=C`. Shell
children also receive the selected awk as `JOB_CORPUS_AWK` when one is
available, and shell pipelines invoke `${JOB_CORPUS_AWK:-awk}` rather than a
literal `awk` from `PATH`. Standard input is supplied explicitly, and each run
has a ten-second default timeout that is reported as a timed-out observation
rather than raised. `awk_version` probes `-W version` and then `--version` with
standard input closed, a ten-second timeout, and the same `PATH`/`LC_ALL`
allowlist; a probe that fails, times out, or prints nothing yields no banner
rather than raising. It accepts an injectable launcher, so every outcome is
testable without a host awk. These two are the only places in the harness that
start another program.

`JOB_CORPUS_AWK` pins the awk the corpus executes; without it the first `awk` on
`PATH` is used. With neither, the shared missing-awk guard skips locally and
fails when `CI` is set, so a hosted run cannot quietly lose its awk coverage.
The guard applies to awk scripts and to shell scripts whose command positions
invoke `awk` or a `JOB_CORPUS_AWK` expansion (for example
`aggregate-status-counts/alternative.sh`), covering both the parameterized
alternative sweep and the behavioural awk scenario step; reference oracles and
shell scripts that do not invoke awk still run. The shell inspection in
`tests/steps/shell_awk.py` treats an unquoted newline as a command boundary,
while keeping quoted newlines and backslash continuations intact. Inspection
reports an explicit `AwkInspection` outcome (`REQUIRED`, `NOT_REQUIRED`, or
`UNINSPECTABLE`); `requires_awk` raises `EvidenceFormatError` rather than
treating an unreadable or unlexable script as not requiring awk. Command
substitutions are replaced with a placeholder before outer tokenization, so an
independently quoted substitution body does not hide the surrounding command
positions or make a valid script uninspectable. `tests/conftest.py` resolves
and probes the awk once in `pytest_configure`, stores the executable, banner,
and pin status in the session stash, and the report header formats those stored
facts: discovery and the probe have a narrow injectable seam, and rendering
runs nothing.

## Job corpus and decision register

The representative jobs live under `tests/job_corpus/jobs/<job-id>/`. Each
directory contains `job.toml`, the proposed `program.pokie`, a pure-Python
`reference.py`, and any executable `alternative.awk` or `alternative.sh`.
`tests/job_corpus/adapters/toml_jobs.py` and `toml_values.py` load the strict
schema, `toml_source.py` refuses a multiline input `text` or divergence
`stdout` carriage return, and `markdown_docs.py` parses the decision register
and roadmap tasks. `tests/features/job_corpus.feature` holds the behavioural
scenarios; the snapshot of the stable report boundary lives in
`tests/__snapshots__/`. `docs/job-corpus.md` lists the jobs and Phase 1
findings, and `docs/decision-register.md` holds the authoritative ownership
table.

### Adding a job red first

1. Create `tests/job_corpus/jobs/<job-id>/` with `job.toml` and
   `program.pokie`. Label the program as proposed; no interpreter exists yet.
2. Record `schema = 1`, an identifier matching the directory name, category,
   goals, decisions, contracts, `evidence_status = "Assumption"`, provenance,
   program path, alternatives, cases, and observations. A job derived from a
   user source names that source in `provenance`; a synthetic job says
   `"synthetic"`.
3. Add a stub `reference.py` that prints nothing, then run the focused test.
   It must fail on the expected-versus-observed output rather than pass
   vacuously.
4. Implement the reference with exact expected bytes, then add alternatives
   and run them. Declare a divergence only where the alternative language
   cannot match the oracle, with the inherent reason and the outcome the
   alternative is expected to produce (`stdout` or `hex`, and `exit_status`).
5. Record any contract tension as an observation with its kind, contracts,
   questions, and summary. A contradiction flips the audit verdict to
   `revise-contracts`; do not hide it.

### Reference and alternative conventions

Reference oracles decode and process records one at a time so output before an
input failure matches the specified outcome, and they prefix failure
diagnostics with the failure category (for example `input error:`). A
`UnicodeDecodeError` is caught and reported as `input error: invalid UTF-8`
with status 1 rather than escaping as a traceback. An `OSError` opening or
reading an operand is caught and reported with the `input error:` prefix and
status 1, before any final aggregate is printed. They emit no standard error on
success. A reference accepting multiple operands reads them through one lazy
iterator, so record numbering, bindings, and any output printed at the end
persist across files, and an early exit stops reading later files. When a guard
or adapter rejects a candidate, implement the binding transaction explicitly:
Python's native `match` does not isolate candidate bindings from rejected cases
(OBS-08). Keep output ordering deterministic; where an alternative cannot, use
the job's `sorted-lines` comparison.

Awk and shell alternatives use only POSIX features, validate encodings
explicitly with regular expressions where applicable, and run under `LC_ALL=C`.
Awk alternatives remove trailing carriage returns before matching, splitting,
or printing, and shell alternatives strip them from filtered records, so CRLF
records follow the reference's normalization without removing carriage returns
inside a record. The `filter-error-lines` shell alternative reads operands with
POSIX `od` and rebuilds matching records with POSIX `printf` octal escapes, so
NUL bytes survive without temporary files or upstream pipeline stages. The
runner sets the locale and environment allowlist for each kind, so alternatives
must not depend on inherited environment variables; a shell pipeline that
invokes awk uses `${JOB_CORPUS_AWK:-awk}` so it runs the selected executable
even when `PATH` has a different awk or none. GNU Awk and mawk are both
exercised; a shell pipeline must be POSIX `sh` and may use `sort` and `uniq`
only where the job declares sorted-line comparison. Because POSIX `sh` has no
`pipefail` and a pipeline reports only its last command's status, a shell
alternative must check each upstream stage explicitly so a failed stage cannot
be hidden by later partial output.

### Register and document maintenance

The authoritative decision-register table sits between
`<!-- decision-register:start -->` and `<!-- decision-register:end -->`, each
marker surrounded by blank lines, with the caption outside the markers. Every
row has seven cells: `ID`, `Decision owner`, `Evidence tasks`, `Decide before`,
`Gates`, `Corpus evidence`, and `Status`. Run `make fmt` after editing so
mdtablefix pads the table; the parser tolerates padding and alignment rows but
requires the exact header, seven cells, a valid question identifier, and a
non-empty status. `Decide before` must name exactly one task; an empty or
multi-task cell is refused during parsing so no task token can be hidden from
the audit. Owners must be real roles rather than placeholders. Every task named
in the register must exist in `docs/roadmap.md`, and a decision deadline must
not follow one of its gates.

When adding an observation, mention its identifier as a whole token in
`docs/job-corpus.md`; the audit reports undocumented observations. Keep the
repository audit clean and the Phase 1 verdict line in `docs/job-corpus.md`
consistent with the audit.

### Module boundaries and snapshots

Pure domain modules (`model.py`, `findings.py`, `policy.py`,
`register_policy.py`, `comparison.py`, `audit.py`, and `report.py`) perform no
I/O and import nothing from `adapters/`, `tomllib`, `subprocess`, `os`, `io`,
`shutil`, or `tempfile`. Adapters depend only on the domain and the
`ProgramRunner` port; no adapter imports another. Reuse the existing loaders,
runner, and policy helpers rather than adding parallel abstractions.

The pytest-bdd step helpers live under `tests/steps/`.
`tests/steps/job_corpus_support.py` owns shared scenario state, job and
implementation lookup, and replacement builders.
`tests/steps/job_corpus_policy.py` owns the CI and missing-awk guards, and
`tests/steps/job_corpus_execution.py` runs cases and reads recorded outcomes.
`tests/steps/shell_awk.py` delegates command-substitution extraction and
masking to `tests/steps/shell_substitutions.py`, then tokenizes command
positions to decide whether an alternative needs awk.

The corpus is Linux-only and requires an awk, selected from `JOB_CORPUS_AWK` or
the first `awk` on `PATH`. Pin a specific awk with `JOB_CORPUS_AWK`; the
session resolves and probes it once at configuration and reports the version in
the pytest header. Update snapshots without xdist to avoid concurrent writers:

```bash
uv run pytest -n 0 tests/test_job_corpus_report.py --snapshot-update
```

Review every snapshot diff and delete obsolete snapshots, which syrupy reports
as unused.

## Contract ratification register

The contract ratification harness lives under `tests/contract_ratification/`.
It records how the 1.1.2 decisions were tested against executable evidence and
keeps the decision index in `docs/design-contracts.md` §6 synchronized with the
register.

### Package layout and ports

The domain modules are `model.py`, `policy.py`, `probe_outcomes.py`,
`render.py`, `completeness.py`, `control_model.py`, `records_model.py`, and
`ports.py`. `probe_outcomes.py` matches declared probes against observed
outcomes and checks observed control/witness pairs; `policy.py` combines those
findings with completeness and owner verdicts. `render.py` projects register
decisions into ordered domain rows without table syntax. The `adapters/`
package holds the TOML register loader (`toml_register.py`), repository
evidence collection (`repository_evidence.py`), document tracing
(`document_trace.py`), index rendering and comparison (`decision_index.py`),
the probe runner (`probe_runner.py`), and the host-evidence adapters
(`host_control.py`, `host_binding.py`, `host_reader.py`, and
`host_lifecycle.py`). The `probes/` directory holds the executable probes cited
by the register. `ports.py` defines the protocols the domain uses:
`RegisterLoader`, `ProbeRunner`, `UnwindSemantics`, `BindingSemantics`,
`RecordSource`, and `LifecycleDriver`.

Domain modules must not import adapters or `tomllib`, `subprocess`, `os`, `io`,
`sys`, `shutil`, `tempfile`, or `codecs`. `pathlib` is limited to
`PurePosixPath` in `ports.py`; the contract model and records model import
neither `pathlib` nor `codecs`, and dynamic-execution builtins are forbidden.
The boundary test `tests/test_job_corpus_boundaries.py` enforces these rules
through `check_contract_domain_modules`,
`test_contract_domain_modules_keep_io_outside_policy`, and the model import
check.

### Register schema

`register.toml` is the repository register. `adapters/toml_register.py` loads
it strictly through the shared `tests/job_corpus/adapters/toml_values.py`
scalar helpers; unknown keys and wrong types fail with the register-relative
path and dotted key. `schema = 1` is the only accepted version. The top-level
tables are `verdicts`, `decisions`, `counterexamples`, and `probes`.

- A **verdict** has `area`, `owner_verdict`, `decided_on`, `decided_in`, and
  `exceptions`. Each of the five ratified areas (`scope`, `input-ownership`,
  `control-transfer`, `binding-visibility`, and `finalization`) must have
  exactly one verdict; the `lexical` area holds routed items and has no area
  verdict.
- A **decision** has `id`, `area`, `rule`, `disposition`, `proposal`,
  `documents`, `counterexamples`, `evidence`, and `discharged_by`. Identifiers
  are `AREA-n` with the area's prefix (`SCOPE`, `INPUT`, `CONTROL`, `BIND`,
  `FINAL`, or `LEX`), unique, and numerically numbered. Each ratified area has
  at least one decision. `disposition` is `ratified`, `amended`, or `deferred`;
  an `amended` decision must cite at least one counterexample. Every
  counterexample must be cited by at least one decision, every decision must
  have non-empty `evidence`, and every `discharged_by` task must exist in
  `docs/roadmap.md`.
- A **counterexample** has `id`, `area`, `summary`, `effect`, and `evidence`.
  Its `effect` is `upholds`, `clarifies`, `amends`, or `falsifies`; a
  `falsifies` effect forces the register-wide verdict to `revise-contracts`.
  Evidence is non-empty, and citation-only evidence (`cite:`) is accepted only
  for `upholds` and `clarifies`.
- A **probe** has `id`, `role`, `script`, `args`, `stdin`, `expected`, and
  optional `pairs_with`, `platform`, and `skip_reason`. Probe identifiers are
  unique. `platform` is `any` (the default) or `posix`; a `posix` probe must
  state why it is skipped on another platform. `expected` has `stdout`,
  `stdout_prefix`, `exit_status`, and optional `stderr`, `stderr_prefix`, and
  `stdout_count_below`. A declared `stderr` is checked exactly, or as a prefix
  when `stderr_prefix` is true; omitting it leaves standard error unchecked.
  `stdout_count_below` requires `stdout_prefix` and accepts only a
  newline-terminated decimal integer below the bound. `script` is resolved
  relative to the register directory and must stay inside it; `role` is
  `witness`, `control`, or `axiom`.

Evidence references use five prefixes: `probe:` names a declared probe, `test:`
a pytest node id in the contract tests, `case:` a corpus `JOB/CASE` identifier,
`obs:` an `OBS-nn` observation, and `cite:` a documentation anchor.
`adapters/repository_evidence.py` provides `build_evidence` for precomputed
probe outcomes and `collect_evidence_with_probes` when the declared probes
should run. `adapters/probe_runner.py` runs declared probe scripts through the
corpus `ProcessRunner`, decodes stdout and stderr into the domain
`ProbeOutcome`, and returns a declared non-POSIX skip for a `posix` probe
instead of running it. `ports.ProbeRunner` therefore exposes no raw bytes or
corpus outcome type. A declared skip is an input to Q2; the audit accepts it
only when the probe's stated skip reason matches. `adapters/document_trace.py`
wraps document, test-module, and roadmap read or parse failures in
`EvidenceFormatError`.

### Adding decisions, counterexamples, probes, and rejected alternatives

1. Add a `decisions` or `counterexamples` row to `register.toml` with every
   required field. Cite the new counterexample from its decision, add a
   resolvable `evidence` reference, and name the `discharged_by` roadmap tasks.
2. Add the decision identifier to a document listed in its `documents` field
   and update the prose in the design, contracts, and ADR that carry the rule.
   `document_trace.missing_decision_mentions` requires every decision ID to
   appear in at least one of its declared documents.
3. For a probe, add its standard-library script under
   `tests/contract_ratification/probes/` (or reuse an existing script with
   different arguments), declare its `expected` outcome, and run the focused
   contract tests. Mark POSIX-only scripts with `platform = "posix"` and a
   stated `skip_reason`. A missing script is reported as
   `probe has no observed outcome` rather than skipped quietly.
4. To add a rejected-alternative adapter, implement the relevant port in the
   matching `adapters/host_*.py` module next to the chosen adapter and wire it
   into the corresponding `tests/test_contract_*.py` test. The chosen adapter
   is the witness implementation; each rejected alternative must fail the same
   witness property with the predicted counterexample. Existing pairs include
   `host_control.BaseExceptionSignals` with `ExceptionSignals` and
   `ContinueLowering`, `host_binding.CommitAfterGuard` with `NativeMatch` and
   `TentativeCommit`, `host_reader.IncrementalReader` with `UniversalNewlines`,
   `SplitLines`, and `PerRecordDecode`, and `host_lifecycle.OrderedDriver` with
   `EndInFinally`. Do not loosen the reference model to accommodate a rejected
   alternative; the failing witness is the evidence that the choice matters.
5. Run `make fmt` and the focused contract tests; regenerate the decision index
   in `docs/design-contracts.md` §6 from the register when decisions change.

### Witness and control rule

Every `witness` probe must have at least one `control` probe whose `pairs_with`
names the witness. The control must expect a different observable outcome from
its witness; if both expect the same full expectation, the audit reports
`control expects the same outcome as its witness`. It also reports
`control observed outcome equals its witness outcome` when the two observed
outcomes are equal, so prefix or range expectations cannot make a pair vacuous.
A control naming no declared witness is also an evidence finding. An `axiom`
records host behaviour with no opposing pair. A witness whose observed outcome
differs from its expectation is a falsification; a control or axiom mismatch is
an evidence defect. `ProbeRole` is `witness`, `control`, or `axiom`.

### Verdicts, precedence, and owner acceptance

`OwnerVerdict` has four values: `pending`, `accepted`, `rejected`, and
`superseded`. Only `accepted` and `superseded` count as an accepted area in the
audit; `pending` and `rejected` produce owner findings. A verdict is recorded
only with a linked owner acceptance: set `decided_on` to the decision date and
`decided_in` to the owner's issue-comment or review permalink. Record
`exceptions` only for owner-approved deviations; the current register has an
empty list for every area. Do not invent an acceptance or backfill a date from
a gate run. A `superseded` verdict is an owner decision that remains accepted
for the audit while its replacement is recorded elsewhere; preserve the
original decision evidence and link the superseding record.

The register-wide `RatificationVerdict` is the first matching condition in this
precedence order:

1. `revise-contracts` when any counterexample has effect `falsifies`;
2. `revise-evidence` when there is a structure or evidence finding;
3. `pending-owner` when an owner verdict is pending or rejected, or any
   ratified area is not accepted;
4. `ratified` when no finding remains and all five areas are accepted.

### Document index and downstream obligations

`docs/design-contracts.md` §6 holds the rendered decision index between
`<!-- ratified-contracts:start -->` and `<!-- ratified-contracts:end -->`, with
the caption outside the markers. The table is rendered from the register by
`decision_index.render_decision_index`; edit the register, regenerate or
transcribe the rows, and keep the normalized rows equal to the rendered table.
`test_contract_index_matches_register` verifies the markers, row equality, and
the decision-mention trace, and deleting a row or changing a disposition must
fail it.

`discharged_by` is the decision's downstream obligation list: each entry is a
roadmap task that implements or closes the rule, validated against
`docs/roadmap.md`. It is not evidence that the work is complete. Use an empty
list only where the ratified rule has no downstream implementer (for example
SCOPE-6 or FINAL-5); otherwise list every task that relies on the decision.
`tests/data/ratified_register.toml` and `render_register.toml` are fixtures,
`tests/data/register_defects.json` drives every seeded finding and the
generated-register Hypothesis properties, `swallow_constructs.json` records
control-transfer constructs, and `lifecycle_outcomes.json` is the table-driven
finalization oracle.

The two register loaders share scalar coercion, TOML parsing, and table-shape
validation through `tests/job_corpus/adapters/toml_values.py`; the register
loader imports the module and walks its own schema. `markdown_docs.py` exports
`split_table_cells` for both Markdown table readers, so the decision index and
job register use one escaping rule.

## Automation scripts

The [Scripting standards](scripting-standards.md) document provides guidance
for adding or updating helper scripts. New and updated scripts are expected to
use `Cyclopts` for command-line interfaces, `cuprum` for typed and
catalogue-bound external command execution, `pathlib` for filesystem paths, and
`cmd-mox` for tests that mock external executables.

Script changes should update the scripting guide when they introduce a new
convention, command catalogue, testing pattern, or operational expectation that
future contributors need to follow.

## GitHub Actions

The generated repository includes GitHub Actions workflows and local composite
actions under `.github/`.

- `.github/workflows/ci.yml` runs on pushes to `main` and on pull requests. It
  sets up Python 3.14, installs `uv`, validates the Makefile with `mbake`, and
  runs the formatting, lint, type-check, Markdown, spelling, and dependency
  audit gates. Ruff 0.17.8 and ty 0.0.56 are pinned in the workflow to match
  the Makefile and development dependencies. Markdown formatting is checked
  with mdtablefix 0.6.1, installed through the shared `install-mdtablefix`
  action. The audit is skipped for Dependabot pull requests via
  `if: github.actor != 'dependabot[bot]'`; a scheduled workflow provides the
  compensating check. Coverage generation is delegated to the shared coverage
  action.
- `.github/workflows/audit.yml` runs `make audit` against the default branch
  weekly as the compensating control for the Dependabot CI bypass.
- `.github/workflows/act-validation.yml` installs `act`, checks Docker
  availability, and runs only the dedicated wheel smoke workflow through
  `make test-act`. `make test WITH_ACT=1` also selects this smoke test locally
  after pytest. Static workflow checks already run in `make lint`, so the act
  workflow does not repeat the CI lint and test suite. `ACT_IMAGE` defaults to
  `ghcr.io/catthehacker/ubuntu:act-24.04` and is passed explicitly to act so
  noninteractive CI never prompts for a runner image.
- `.github/workflows/act-smoke.yml` builds a pure Python wheel using the local
  wheel action and imports the built package. This isolates the behaviour that
  act validates from the rest of CI.

- `.github/workflows/release.yml` publishes wheels when a `v*.*.*` tag is
  pushed. It builds a pure Python wheel, creates a GitHub release with
  generated release notes, downloads wheel artefacts, and uploads them to the
  tag release.
- `.github/workflows/build-wheels.yml` is a reusable workflow for extension
  builds. It accepts a Python version and builds wheels across Linux, Windows,
  and macOS architectures via `.github/actions/build-wheels`.
- `.github/workflows/coverage-main.yml` is the one CodeScene publisher; see
  "CodeScene coverage publication" below.

- `.github/workflows/mutation-testing.yml` runs daily at 09:30 UTC and supports
  manual dispatch. It delegates to reusable workflows from
  `leynos/shared-actions`; stagger the generated cron schedule before adopting
  it alongside other repositories.

  The mutmut job is generated only when the minimum Python version is 3.13 or
  newer because the shared workflow helpers require Python 3.13 or newer.

- `.github/actions/build-wheels` wraps `cibuildwheel` with `uvx` and uploads
  architecture-specific wheel artefacts.
- `.github/actions/pure-python-wheel` builds a pure Python wheel with
  `uv build --wheel` and uploads the resulting artefact.
- `.github/dependabot.yml` enables dependency update pull requests for GitHub
  Actions and Python packages. Rust-enabled projects also receive Cargo updates.

The `CS_ACCESS_TOKEN` secret belongs in the `codescene` environment, whose
deployment policy admits `main` alone. Without it the publisher skips the
upload, writes a warning and still succeeds. If a repository- or
organization-level `CS_ACCESS_TOKEN` also exists, move it into the environment
and delete the broader copy: GitHub makes broader secrets available to
workflows outside the environment, and the publisher falls back to them when
the environment has none.

### Coverage baseline

The coverage ratchet compares each run with a committed, one-line percentage.
`.coverage-baseline-v2.python` records the Python line coverage measured on the
branch that introduced the representative job corpus. The earlier
`.coverage-baseline.python` was seeded at 98.88% by the near-empty scaffold on
`main`, and the harness could not hold that figure once real test code existed.
Both `.github/workflows/ci.yml` and `.github/workflows/coverage-main.yml` pass
the new file as `baseline-python-file`, and `tests/test_workflow_contracts.py`
holds both workflows to that path.

The shared coverage action derives its baseline cache version from the
configured baseline paths, so naming a new path restores no cached archive and
starts the ratchet from the committed figure. That is the supported way to
bootstrap a baseline: add a versioned file (`-v2`, `-v3`, and so on), point
every ratchet workflow at it, and commit the measured value in the same change.
Do not rewrite the previous baseline in place: its cache entry would still
match and would override the committed value. No workflow may name a retired
path again.

Re-measure with the hosted command before committing a new baseline:

```sh
uv run --with slipcover python -m slipcover --branch --xml \
  --out coverage.xml -m pytest -v -n auto
```

Filter the report to the first-party directories before counting. The XML
records every imported file, and an existing project `.venv` can appear because
`uv run --with` adds it to the import path, while the action's private
`.venv-coverage` does not appear in its report. Count `<line>` elements under
`<class>` entries whose `filename` starts with `pokie/`, `scripts/`, or
`tests/`, then quantize the covered-to-total ratio half-up to two decimal
places. The action tolerates a one-point fall, so ordinary runner variation
does not fail a pull request.

### Hosted CI and act diagnostics

The Act validation workflow pins `act` v0.2.89 and checks the release archive's
SHA-256 digest before installation. The upstream
[command-injection advisory](https://github.com/advisories/GHSA-xmgr-9pqc-h5vw)
and
[cache-injection advisory](https://github.com/advisories/GHSA-x34h-54cw-9825)
set v0.2.86 as the minimum fixed release. The wheel smoke workflow uses the
absolute path `${PWD}/smoke-env/bin/python` to normalize the virtual
environment prefix without resolving the interpreter symlink.
`UV_LINK_MODE=copy` lets `uv` use cached files across the container's cache and
target filesystems.

The successful
[CI run 38180404469](https://github.com/leynos/pokie/actions/runs/38180404469)
and
[Act run 38180404428](https://github.com/leynos/pokie/actions/runs/38180404428)
show these diagnostics alongside passing jobs:

- `SlipCover` is imported before pytest loads its assertion-rewrite hook when
  coverage starts pytest through `python -m slipcover`. The resulting rewrite
  warning describes instrumentation order; passing tests remain the test result.
- Node 20 runtime notices, `DEP0040`, and `DEP0169` come from pinned external
  JavaScript actions and their dependencies. Keep the warning visible rather
  than filtering it broadly.
- The pinned
  [shared coverage action](https://github.com/leynos/shared-actions/blob/5a99aed78ce68dcebd3052b75c31e6f173162b1e/.github/actions/generate-coverage/action.yml#L345)
  caches `~/.cache/uv`, while setup-uv supplies a different effective
  `UV_CACHE_DIR`. That mismatch can omit the cache. Its restore and post-job
  save also reserve the same key; an explicit save can succeed before the
  post-job reservation warning. Both are cache issues owned by
  `leynos/shared-actions`. They affect caching, not the coverage ratchet
  result; see the action's
  [restore](https://github.com/leynos/shared-actions/blob/5a99aed78ce68dcebd3052b75c31e6f173162b1e/.github/actions/generate-coverage/action.yml#L246)
  and
  [save](https://github.com/leynos/shared-actions/blob/5a99aed78ce68dcebd3052b75c31e6f173162b1e/.github/actions/generate-coverage/action.yml#L450)
  steps.
- Act may not resolve GitHub's synthetic pull-request merge commit to a branch
  or tag because checkout leaves it detached. Identify the tested candidate
  from workflow run metadata and verified merge parents, not the displayed
  branch name; the warning does not by itself indicate a failed smoke test.

## Shared spelling configuration

Run `make spelling` to enforce en-GB-oxendict spelling in Markdown and code.
The shared `typos-config-builder` v0.1.4 gate regenerates `typos.toml` from the
live estate dictionary and the `typos.local.toml` overlay, then checks the
whole repository with `--scope all`. A word added to the shared dictionary
needs no manual change to the overlay here, and `typos.toml` must never be
drift checked in continuous integration. It is a generated artefact: when a
dictionary change alters it, commit the regenerated file; the local cache that
keeps the gate usable when the authority is temporarily unreachable is ignored
by Git. Add only narrow project-specific terms and exclusions to
`typos.local.toml`; its `markdown_only` patterns apply only to Markdown, so
they do not narrow code checking. Never edit generated `typos.toml` by hand.

## CodeScene coverage publication

Main owns CodeScene (CV-005). Nothing a pull request can start talks to
CodeScene or holds its credential.

- **Pull requests** (`.github/workflows/ci.yml`) run the tests, then measure
  coverage and ratchet it with the shared `generate-coverage` action over the
  whole tree, as it measured before the move. The report is not uploaded
  anywhere.
- **Main** (`.github/workflows/coverage-main.yml`) is the one publisher. It
  runs on each push to `main` and on manual dispatch (which must target `main`:
  the `codescene` environment, whose deployment policy admits `main` alone,
  refuses a dispatch from any other branch before the job runs). It generates
  the same coverage, writes the ratchet baseline that pull requests compare
  against, and uploads through the shared `upload-codescene-coverage` action.
  With no `CS_ACCESS_TOKEN` in the environment, the upload step is skipped and
  a separate step writes a warning, so the run still succeeds and the publisher
  works before a CodeScene project exists.
- **Known exception.** Merges made with `GITHUB_TOKEN`, such as Dependabot
  automerge, fire no push event, so they reach the publisher only through a
  later push or a manual dispatch. A manual dispatch uploads coverage but does
  not save the ratchet baseline, which the shared action writes only on a push
  to `main`; pull requests keep comparing against the older baseline until a
  later push advances it.

The `generate-coverage` selection in both workflows must match field for field
(format and interpreter), and `.github/cv005.toml` names the interpreter.

### The CV-005 contract check

`make test-workflow-contracts` runs the shared `cv005-contracts` checker
against this repository's workflows. `make all` includes it, and CI runs it.
The checker is fetched from the `leynos/shared-actions` commit named by
`CV005_CONTRACTS_REF` in the `Makefile`, so the first run needs network access.
Always pin a full 40-character commit: a fix to the contract arrives as a pin
bump, never as a local copy of the rules. The command exits 0 when every clause
holds, 1 with one `clause: message` line per violation, and 2 when the tree or
the configuration cannot be read.
