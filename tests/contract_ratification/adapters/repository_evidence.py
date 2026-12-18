"""Assemble the repository evidence index from checked-in artefacts.

This adapter reads the corpus jobs, the roadmap, the contract tests, and the
documentation anchors, and runs every declared probe, so the domain policy
receives only loaded identifiers and observed outcomes.
"""

import pathlib
import typing as typ

from job_corpus.adapters import toml_jobs
from job_corpus.ports import EvidenceFormatError

from contract_ratification import model
from contract_ratification.adapters import document_trace, probe_runner

if typ.TYPE_CHECKING:  # pragma: no cover - type-checking imports only.
    import collections.abc as cabc

    from job_corpus import model as corpus_model

_CORPUS_ROOT = pathlib.PurePosixPath("tests/job_corpus")
"""The corpus directory, as a path relative to the repository root."""


def corpus_identifiers(
    jobs: cabc.Sequence[corpus_model.CorpusJob],
) -> tuple[frozenset[str], frozenset[str]]:
    """Return the corpus's case and observation identifiers.

    Parameters
    ----------
    jobs : collections.abc.Sequence[corpus_model.CorpusJob]
        The loaded corpus jobs.

    Returns
    -------
    tuple[frozenset[str], frozenset[str]]
        ``JOB/CASE`` case identifiers and ``OBS-nn`` observation identifiers.
    """
    cases = frozenset(
        f"{job.job_id}/{case.case_id}" for job in jobs for case in job.cases
    )
    observations = frozenset(
        observation.observation_id for job in jobs for observation in job.observations
    )
    return cases, observations


def probe_outcomes(
    probes: cabc.Sequence[model.Probe],
    runner: probe_runner.CorpusProbeRunner,
) -> dict[str, model.ProbeOutcome]:
    """Run every declared probe whose script exists and return its outcome.

    A missing script is left out of the index, so policy reports the probe as
    having no observed outcome rather than the adapter failing. Running a
    probe executes its script through the injected process runner; runner
    failures surface as `EvidenceFormatError`.

    Parameters
    ----------
    probes : collections.abc.Sequence[model.Probe]
        The probes the register declares.
    runner : probe_runner.CorpusProbeRunner
        The adapter that runs one probe.

    Returns
    -------
    dict[str, model.ProbeOutcome]
        Decoded outcomes keyed by probe identifier.
    """
    outcomes: dict[str, model.ProbeOutcome] = {}
    for probe in probes:
        if not (
            runner.runner.corpus_root / pathlib.PurePosixPath(probe.script)
        ).is_file():
            continue
        outcomes[probe.id] = runner.run(probe)
    return outcomes


def build_evidence(
    repository_root: pathlib.Path,
    outcomes: cabc.Mapping[str, model.ProbeOutcome],
) -> model.EvidenceIndex:
    """Build the evidence index from artefacts and precomputed probe outcomes.

    This reads files but starts no processes; use `collect_evidence_with_probes`
    when the declared probes should run.

    Parameters
    ----------
    repository_root : pathlib.Path
        The repository root.
    outcomes : collections.abc.Mapping[str, model.ProbeOutcome]
        Probe outcomes keyed by probe identifier.

    Returns
    -------
    model.EvidenceIndex
        Every resolvable identifier and observed probe outcome.

    Raises
    ------
    EvidenceFormatError
        If the corpus, roadmap, documents, or contract tests cannot be read,
        decoded, or parsed.
    """
    jobs = toml_jobs.load_jobs(repository_root / _CORPUS_ROOT)
    cases, observations = corpus_identifiers(jobs)
    roadmap_path = pathlib.PurePosixPath("docs/roadmap.md")
    try:
        roadmap = (repository_root / roadmap_path).read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as error:
        message = f"cannot read roadmap: {error}"
        raise EvidenceFormatError(message, path=roadmap_path, key="") from error
    return model.EvidenceIndex(
        probe_outcomes=dict(outcomes),
        cases=cases,
        observations=observations,
        tests=document_trace.contract_test_node_ids(repository_root),
        citations=document_trace.collect_citations(repository_root),
        task_ids=document_trace.roadmap_task_ids(roadmap),
    )


def collect_evidence_with_probes(
    repository_root: pathlib.Path,
    register: model.Register,
    runner: probe_runner.CorpusProbeRunner,
) -> model.EvidenceIndex:
    """Collect repository evidence and run every declared probe script.

    Side effects: runs each declared probe through `runner` in a subprocess.
    Artefact and runner failures surface as `EvidenceFormatError`.

    Parameters
    ----------
    repository_root : pathlib.Path
        The repository root.
    register : model.Register
        The register whose declared probes the index runs.
    runner : probe_runner.CorpusProbeRunner
        The adapter that runs one probe.

    Returns
    -------
    model.EvidenceIndex
        Every resolvable identifier and observed probe outcome.
    """
    outcomes = probe_outcomes(register.probes, runner)
    return build_evidence(repository_root, outcomes)
