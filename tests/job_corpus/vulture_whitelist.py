"""Names that are live but invisible to static analysis.

Vulture runs over `tests/`, but this harness relies on names no Python
expression mentions. The `StrEnum` vocabularies are a *wire format*: a member
is reached when a `job.toml` string names it through `toml_values._member`,
which calls `enum_type(text)`, so `Failure.GUARD` stays unreported until an
expression spells it. Some descriptive fields are read only by later report
and documentation checks.

Each access below is real source, so `ty` fails if a name is renamed or
deleted, and the list cannot drift from the model. Entries are *removed* as
consuming code lands, never added speculatively:
`tests/test_job_corpus_dead_code.py` fails when Vulture no longer reports one.
"""

import conftest
from contract_ratification import model as contract_model
from contract_ratification import ports as contract_ports
from contract_ratification.probes import stdin_owner as probe_stdin

from job_corpus import model

# pytest calls this hook by name, so no Python expression ever mentions it.
_ = (conftest.pytest_configure,)

# The ratification register's TOML strings reach these enum members through
# `_member`, and a later document renderer reads the free-text fields.
_ = (
    contract_model.Disposition.DEFERRED,
    contract_model.Effect.AMENDS,
    contract_model.OwnerVerdict.REJECTED,
    contract_model.ProbeRole.AXIOM,
    contract_model.Decision.rule,
    contract_model.Decision.proposal,
    contract_model.AreaVerdict.decided_in,
    contract_model.AreaVerdict.exceptions,
    contract_model.Counterexample.summary,
)

# The ports are structural types; probes and the loader implement their methods.
_ = (
    contract_ports.RegisterLoader,
    contract_ports.RegisterLoader.load,
    contract_ports.ProbeRunner,
    contract_ports.LifecycleDriver,
    probe_stdin.Guard.fileno,
    probe_stdin.Guard.isatty,
    probe_stdin.Guard.readlines,
)

# Lifecycle scripts are constructed from JSON keys, so Vulture cannot see the
# failure-schedule fields named here.
_ = (
    contract_ports.LifecycleScript.input_fails_at,
    contract_ports.LifecycleScript.broken_pipe_at,
    contract_ports.LifecycleScript.predicate_fails_at,
    contract_ports.LifecycleScript.guard_fails_at,
    contract_ports.LifecycleScript.adapter_fails_at,
    contract_ports.LifecycleScript.action_fails_at,
    contract_ports.LifecycleScript.suppresses_at,
    contract_ports.LifecycleScript.unwinds_at,
)

# Failure categories other than `NONE`, which the oracle tests name directly.
_ = (
    model.Failure.INITIALIZATION,
    model.Failure.GUARD,
    model.Failure.ADAPTER,
    model.Failure.ACTION,
    model.Failure.END,
    model.Failure.BROKEN_PIPE,
)

# Categories and case tags exercised by jobs EP-M3 adds; only the
# capture-validation tags are named in Python today.
_ = (
    model.JobCategory.AGGREGATION,
    model.CaseTag.PRESERVED_TEXT,
    model.CaseTag.OPTIONAL_CAPTURE,
    model.CaseTag.BINDING_ISOLATION,
    model.CaseTag.EMPTY_INPUT,
    model.CaseTag.EMPTY_FIELD,
    model.CaseTag.OUT_OF_RANGE_FIELD,
    model.CaseTag.UNTERMINATED_FINAL_LINE,
    model.CaseTag.INPUT_FAILURE,
    model.CaseTag.EARLY_EXIT,
    model.CaseTag.STDIN,
    model.CaseTag.NEXT_RECORD,
    model.CaseTag.MULTIPLE_RULES,
    model.CaseTag.MULTIPLE_FILES,
)

# The open questions the register rows are keyed by, and the observation
# vocabulary that decides the phase 1 verdict.
_ = (
    model.QuestionId.Q2,
    model.QuestionId.Q4,
    model.QuestionId.Q5,
    model.QuestionId.Q7,
    model.ObservationKind.HOST_DIVERGENCE,
    model.EvidenceStatus.ESTABLISHED,
    model.EvidenceStatus.AGREED_BASIS,
    model.EvidenceStatus.PROPOSED_CONTRACT,
    model.EvidenceStatus.OPEN_QUESTION,
    model.EvidenceStatus.DEFERRED,
)

# Read by the report checks of EP-M2.
_ = (model.Observation.summary,)
