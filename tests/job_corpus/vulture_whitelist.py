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

from shlex import shlex as _shell_lexer

import conftest

from job_corpus import model

# Set on a lexer instance before iteration; Vulture sees the write only.
_ = (_shell_lexer.whitespace_split, _shell_lexer.commenters)

# pytest calls this hook by name, so no Python expression ever mentions it.
_ = (conftest.pytest_configure,)

# Failure categories other than `NONE`, which the oracle tests name directly.
_ = (
    model.Failure.INITIALIZATION,
    model.Failure.GUARD,
    model.Failure.ADAPTER,
    model.Failure.ACTION,
    model.Failure.END,
    model.Failure.BROKEN_PIPE,
)

# The open questions the register rows are keyed by, and the observation
# vocabulary that decides the phase 1 verdict.
_ = (
    model.QuestionId.Q2,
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
