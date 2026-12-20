"""Adapter-boundary error and decoding tests for contract evidence."""

import dataclasses
import pathlib

import pytest
from contract_ratification import model
from contract_ratification.adapters import (
    document_trace,
    probe_runner,
    repository_evidence,
)
from contract_ratification.adapters.toml_register import (
    load_register,
    load_register_file,
)
from job_corpus.adapters import process_runner, toml_jobs
from job_corpus.ports import EvidenceFormatError

FIXTURE_RELATIVE = pathlib.PurePosixPath("tests/data/ratified_register.toml")
"""The fixture register's path relative to the checkout root."""


def test_document_trace_reports_undecodable_documents(
    tmp_path: pathlib.Path,
) -> None:
    """Invalid UTF-8 in a document raises EvidenceFormatError with its path."""
    docs = tmp_path / "docs"
    docs.mkdir()
    bad = docs / "bad.md"
    bad.write_bytes(b"\xff\xfe")
    expected_path = pathlib.PurePosixPath("docs/bad.md")
    with pytest.raises(EvidenceFormatError) as cited:
        document_trace.collect_citations(tmp_path)
    assert cited.value.path == expected_path, "collect_citations names the document"
    with pytest.raises(EvidenceFormatError) as read:
        document_trace.read_documents(tmp_path, ["docs/bad.md"])
    assert read.value.path == expected_path, "read_documents names the document"


def test_document_trace_reports_missing_documents(tmp_path: pathlib.Path) -> None:
    """A missing named document raises EvidenceFormatError with its path."""
    with pytest.raises(EvidenceFormatError) as raised:
        document_trace.read_documents(tmp_path, ["docs/missing.md"])
    expected_path = pathlib.PurePosixPath("docs/missing.md")
    assert raised.value.path == expected_path, "missing document path is retained"


def test_contract_test_node_ids_reports_undecodable_and_invalid_sources(
    tmp_path: pathlib.Path,
) -> None:
    """Unreadable or unparsable test modules raise EvidenceFormatError."""
    tests = tmp_path / "tests"
    tests.mkdir()
    bad = tests / "test_contract_bad.py"
    bad.write_bytes(b"\xff")
    with pytest.raises(EvidenceFormatError) as undecodable:
        document_trace.contract_test_node_ids(tmp_path)
    assert undecodable.value.path == pathlib.PurePosixPath(
        "tests/test_contract_bad.py"
    ), "undecodable test path is retained"
    bad.write_text("def broken(:\n", encoding="utf-8")
    with pytest.raises(EvidenceFormatError) as invalid:
        document_trace.contract_test_node_ids(tmp_path)
    assert invalid.value.path == pathlib.PurePosixPath("tests/test_contract_bad.py"), (
        "invalid test path is retained"
    )


def test_build_evidence_reports_unreadable_roadmap(tmp_path: pathlib.Path) -> None:
    """A missing roadmap raises EvidenceFormatError from the evidence builder."""
    with pytest.raises(EvidenceFormatError) as missing:
        repository_evidence.build_evidence(tmp_path, {})
    assert missing.value.path == pathlib.PurePosixPath("docs/roadmap.md"), (
        "missing roadmap path is retained"
    )
    docs = tmp_path / "docs"
    docs.mkdir()
    (docs / "roadmap.md").write_bytes(b"\xff")
    with pytest.raises(EvidenceFormatError) as undecodable:
        repository_evidence.build_evidence(tmp_path, {})
    assert undecodable.value.path == pathlib.PurePosixPath("docs/roadmap.md"), (
        "undecodable roadmap path is retained"
    )


def _probe(
    probe_id: str,
    script: str,
    expected_stdout: str,
) -> model.Probe:
    """Build an axiom probe with minimal metadata.

    Returns
    -------
    model.Probe
    """
    return model.Probe(
        id=probe_id,
        role=model.ProbeRole.AXIOM,
        script=script,
        args=(),
        stdin="",
        expected_stdout=expected_stdout,
        expected_stdout_prefix=False,
        expected_status=0,
        pairs_with="",
    )


def _runner(
    tmp_path: pathlib.Path, *, host_is_posix: bool = True
) -> probe_runner.CorpusProbeRunner:
    """Return a probe runner rooted at a temporary corpus.

    Returns
    -------
    probe_runner.CorpusProbeRunner
    """
    return probe_runner.CorpusProbeRunner(
        process_runner.ProcessRunner(corpus_root=tmp_path),
        host_is_posix=host_is_posix,
    )


def _run_probe_script(
    tmp_path: pathlib.Path,
    name: str,
    body: str,
    probe: model.Probe,
) -> model.ProbeOutcome:
    """Write a probe script under tmp_path and return its observed outcome.

    Returns
    -------
    model.ProbeOutcome
    """
    probes = tmp_path / "probes"
    probes.mkdir()
    (probes / name).write_text(body, encoding="utf-8")
    return _runner(tmp_path).run(probe)


@dataclasses.dataclass(frozen=True, slots=True)
class _InvalidStreamCase:
    """One invalid probe-stream decoding case."""

    name: str
    body: str
    probe: model.Probe
    expected: model.ProbeOutcome


_INVALID_STREAM_CASES = (
    _InvalidStreamCase(
        name="invalid.py",
        body='import sys\nsys.stdout.buffer.write(b"\\xff")\n',
        probe=_probe("PRB-INVALID-UTF8", "probes/invalid.py", "\ufffd"),
        expected=model.ProbeOutcome(stdout="\ufffd", exit_status=0, timed_out=False),
    ),
    _InvalidStreamCase(
        name="stderr_invalid.py",
        body='import sys\nsys.stderr.buffer.write(b"warn \\xff")\n',
        probe=dataclasses.replace(
            _probe("PRB-INVALID-STDERR", "probes/stderr_invalid.py", ""),
            expected_stderr="warn \ufffd",
        ),
        expected=model.ProbeOutcome(
            stdout="", stderr="warn \ufffd", exit_status=0, timed_out=False
        ),
    ),
)


@pytest.mark.parametrize(
    "case", _INVALID_STREAM_CASES, ids=("invalid-stdout", "invalid-stderr")
)
def test_corpus_probe_runner_decodes_invalid_streams(
    tmp_path: pathlib.Path, case: _InvalidStreamCase
) -> None:
    """Invalid probe stream bytes decode with the replacement character."""
    outcome = _run_probe_script(tmp_path, case.name, case.body, case.probe)
    assert outcome == case.expected, f"invalid stream bytes decode: {case.name}"


def test_corpus_probe_runner_skips_a_declared_posix_probe(
    tmp_path: pathlib.Path,
) -> None:
    """A POSIX probe returns its stated skip reason on another platform."""
    probes = tmp_path / "probes"
    probes.mkdir()
    script = probes / "posix_only.py"
    script.write_text('print("ran")\n', encoding="utf-8")
    reason = "descriptor-level standard-input ownership requires POSIX"
    posix_probe = dataclasses.replace(
        _probe("PRB-POSIX-ONLY", "probes/posix_only.py", "ran\n"),
        platform=model.PlatformRequirement.POSIX,
        skip_reason=reason,
    )
    other_probe = _probe("PRB-PORTABLE", "probes/posix_only.py", "ran\n")
    outcomes = repository_evidence.probe_outcomes(
        [posix_probe, other_probe], _runner(tmp_path, host_is_posix=False)
    )
    assert outcomes[posix_probe.id] == model.ProbeOutcome(
        stdout="", exit_status=0, skipped_reason=reason
    ), "POSIX probes carry their declared skip reason"
    assert outcomes[other_probe.id].stdout == "ran\n", (
        "platform-independent probes still run"
    )


def test_probe_outcomes_skips_a_missing_script(tmp_path: pathlib.Path) -> None:
    """A probe without a script is omitted so policy reports its absence."""
    probe = _probe(
        "PRB-MISSING",
        "probes/missing.py",
        "",
    )
    assert not repository_evidence.probe_outcomes([probe], _runner(tmp_path)), (
        "missing scripts stay absent from the outcome index"
    )


def _job_toml(job_id: str, case_id: str, observation_ids: tuple[str, ...]) -> str:
    """Return a minimal valid job document with distinct identifiers.

    Returns
    -------
    str
    """
    observations = "\n".join(
        (
            f'[[observations]]\nid = "{obs_id}"\nkind = "ambiguity"\n'
            f'summary = "Observed tension {index}."\n'
        )
        for index, obs_id in enumerate(observation_ids, start=1)
    )
    return f"""schema = 1
id = '{job_id}'
title = 'Fixture job {job_id}'
category = 'filtering'
goals = ['G1']
decisions = ['Q1']
contracts = ['DC-1']
evidence_status = 'Assumption'
provenance = ['docs/design-contracts.md §1']
program = {{ path = 'program.pokie', args = [] }}

[[alternatives]]
kind = 'reference'
path = 'reference.py'

[[cases]]
id = '{case_id}'
operands = []
inputs = []
expected = {{ stdout = '', exit_status = 0, failure = 'none' }}
earliest_task = '4.1.2'

{observations}"""


def _write_evidence_repository(root: pathlib.Path) -> None:
    """Write a temporary repository tree for evidence assembly tests."""
    corpus = root / "tests/job_corpus/jobs"
    jobs = (
        ("job-a", "case-alpha", ("OBS-01", "OBS-02")),
        ("job-b", "case-beta", ("OBS-03",)),
    )
    for job_id, case_id, observation_ids in jobs:
        directory = corpus / job_id
        directory.mkdir(parents=True)
        (directory / "job.toml").write_text(
            _job_toml(job_id, case_id, observation_ids), encoding="utf-8"
        )
    docs = root / "docs"
    docs.mkdir()
    (docs / "roadmap.md").write_text(
        "# Roadmap\n\n- [ ] 1.2.3. First task.\n- [x] 4.5.6. Second task.\n",
        encoding="utf-8",
    )
    (docs / "guide.md").write_text("# Known Heading\n\nBody.\n", encoding="utf-8")
    tests = root / "tests"
    tests.mkdir(exist_ok=True)
    (tests / "test_contract_demo.py").write_text(
        "def test_alpha():\n    pass\n\nasync def test_beta():\n    pass\n",
        encoding="utf-8",
    )
    probes = root / "probes"
    probes.mkdir()
    (probes / "hello.py").write_text('print("hello")\n', encoding="utf-8")


def test_corpus_identifiers_maps_jobs_cases_and_observations(
    tmp_path: pathlib.Path,
) -> None:
    """Corpus identifiers expose every job case and observation."""
    _write_evidence_repository(tmp_path)
    jobs = toml_jobs.load_jobs(tmp_path / "tests/job_corpus")
    cases, observations = repository_evidence.corpus_identifiers(jobs)
    assert cases == frozenset({"job-a/case-alpha", "job-b/case-beta"}), "cases"
    assert observations == frozenset({"OBS-01", "OBS-02", "OBS-03"}), "observations"


def test_build_evidence_populates_every_index_field(tmp_path: pathlib.Path) -> None:
    """Repository evidence assembly fills each identifier collection."""
    _write_evidence_repository(tmp_path)
    evidence = repository_evidence.build_evidence(tmp_path, {})
    expected = model.EvidenceIndex(
        probe_outcomes={},
        cases=frozenset({"job-a/case-alpha", "job-b/case-beta"}),
        observations=frozenset({"OBS-01", "OBS-02", "OBS-03"}),
        tests=frozenset({
            "tests/test_contract_demo.py::test_alpha",
            "tests/test_contract_demo.py::test_beta",
        }),
        citations=frozenset({
            "docs/guide.md#known-heading",
            "docs/roadmap.md#roadmap",
        }),
        task_ids=frozenset({"1.2.3", "4.5.6"}),
    )
    assert evidence == expected, "every evidence-index field is assembled exactly"


def test_probe_outcomes_and_collect_evidence_match_build_evidence(
    tmp_path: pathlib.Path,
) -> None:
    """Probe outcomes drive the same index as the explicit builder."""
    _write_evidence_repository(tmp_path)
    present = _probe("PRB-HELLO", "probes/hello.py", "hello\n")
    missing = _probe("PRB-MISSING", "probes/missing.py", "")
    runner = _runner(tmp_path)
    outcomes = repository_evidence.probe_outcomes([present, missing], runner)
    expected_outcome = model.ProbeOutcome(stdout="hello\n", exit_status=0)
    assert outcomes == {"PRB-HELLO": expected_outcome}, "only existing scripts run"
    register = model.Register(
        verdicts=(),
        decisions=(),
        counterexamples=(),
        probes=(present, missing),
    )
    evidence = repository_evidence.collect_evidence_with_probes(
        tmp_path, register, runner
    )
    assert evidence == repository_evidence.build_evidence(tmp_path, outcomes), (
        "probe collection and precomputed assembly agree"
    )


@pytest.mark.parametrize(
    ("old", "new", "key"),
    [
        ("schema = 1", "schema = 2", "schema"),
        ("schema = 1", "schema = true", "schema"),
        ("schema = 1", "extra = 1\nschema = 1", ""),
        ("schema = 1", "schema = [", ""),
        ('id = "SCOPE-1"', "id = 7", "decisions.id"),
        (
            'id = "SCOPE-1", area = "scope"',
            'id = "SCOPE-1", area = "unknown"',
            "decisions.area",
        ),
        ('disposition = "amended"', 'disposition = "unknown"', "decisions.disposition"),
        ('role = "witness"', 'role = "unknown"', "probes.role"),
        ("stdout_prefix = false", "stdout_prefix = 1", "probes.expected.stdout_prefix"),
        (
            'script = "probes/main_module.py"',
            'script = "../escape.py"',
            "probes.script",
        ),
    ],
)
def test_the_loader_rejects_malformed_registers(
    ratified_register_text: str, old: str, new: str, key: str
) -> None:
    """A malformed register names its relative path and dotted key."""
    text = ratified_register_text.replace(old, new, 1)
    with pytest.raises(EvidenceFormatError) as raised:
        load_register(text, FIXTURE_RELATIVE)
    why = f"{old!r} -> {new!r} must report key {key!r}"
    assert raised.value.path == FIXTURE_RELATIVE, why
    assert raised.value.key == key, why


def test_a_register_that_cannot_be_read_is_reported(tmp_path: pathlib.Path) -> None:
    """A directory in place of the register file is a read error."""
    path = tmp_path / "register.toml"
    path.mkdir()
    with pytest.raises(
        EvidenceFormatError, match="cannot read register file"
    ) as raised:
        load_register_file(path, FIXTURE_RELATIVE)
    assert raised.value.path == FIXTURE_RELATIVE, "path must remain relative"
