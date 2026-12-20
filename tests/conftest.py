"""Shared fixtures and Hypothesis profiles for the test suite.

The corpus harness runs child processes, so coverage instrumentation can trip a
Hypothesis deadline on a merely slow run. The default profile has no deadline;
`ci` derandomizes, so a failure is reproducible from its seed.
"""

import dataclasses
import json
import os
import pathlib
import shutil
import typing as typ

import hypothesis
import pytest
from contract_ratification.adapters import (
    probe_runner,
    toml_register,
)
from contract_ratification.adapters import (
    repository_evidence as contract_repository_evidence,
)
from job_corpus import model
from job_corpus.adapters import markdown_docs, process_runner, toml_jobs

if typ.TYPE_CHECKING:
    import collections.abc as cabc

    from contract_ratification import model as contract_model

hypothesis.settings.register_profile("default", deadline=None)
hypothesis.settings.register_profile(
    "ci", parent=hypothesis.settings.get_profile("default"), derandomize=True
)
hypothesis.settings.load_profile("ci" if os.environ.get("CI") else "default")

CORPUS_ROOT = pathlib.Path(__file__).resolve().parent / "job_corpus"
"""The corpus directory: job data, the reference oracle, and the alternatives."""

REPOSITORY_ROOT = pathlib.Path(__file__).resolve().parents[1]
"""The checkout root, used to read committed and fixture documentation."""

DECISION_REGISTER_RELATIVE = pathlib.PurePosixPath("docs/decision-register.md")
"""The repository path of the authoritative decision register."""

ROADMAP_RELATIVE = pathlib.PurePosixPath("docs/roadmap.md")
"""The repository path of the roadmap whose tasks the register names."""

JOB_CORPUS_RELATIVE = pathlib.PurePosixPath("docs/job-corpus.md")
"""The repository path of the Phase 1 findings document."""

RATIFIED_REGISTER_RELATIVE = pathlib.PurePosixPath("tests/data/ratified_register.toml")
"""The fixture register's path relative to the checkout root."""

REGISTER_DEFECTS_PATH = REPOSITORY_ROOT / "tests/data/register_defects.json"
"""The seeded-defect table path."""

CONTRACT_REGISTER_RELATIVE = pathlib.PurePosixPath(
    "tests/contract_ratification/register.toml"
)
"""The repository ratification register's path relative to the checkout root."""


class AwkFacts(typ.NamedTuple):
    """The host awk the corpus runs, resolved once at configuration time."""

    executable: str | None
    """The resolved path, or ``None`` when no awk is installed."""

    banner: str
    """The first version line the probe printed, or ``""`` for no answer."""

    named: bool
    """Whether ``JOB_CORPUS_AWK`` named the executable, rather than ``PATH``."""


AWK_FACTS_KEY: pytest.StashKey[AwkFacts] = pytest.StashKey()
"""Where the session stores the facts, so rendering reads rather than probes."""


def collect_awk_facts(
    *,
    environ: cabc.Mapping[str, str] = os.environ,
    which: cabc.Callable[[str], str | None] = shutil.which,
    probe: cabc.Callable[[str], str] = process_runner.awk_version,
) -> AwkFacts:
    """Resolve the host awk and probe its version, before any rendering.

    Discovery and the probe are injectable, so tests need not depend on this host.

    Returns
    -------
    AwkFacts
        The executable, its version banner, and whether it was named.
    """
    named = environ.get("JOB_CORPUS_AWK", "")
    executable = named or which("awk")
    return AwkFacts(executable, probe(executable) if executable else "", bool(named))


def pytest_configure(config: pytest.Config) -> None:
    """Resolve the host awk once, at the session boundary before rendering."""
    config.stash[AWK_FACTS_KEY] = collect_awk_facts()


def report_header_line(facts: AwkFacts) -> str:
    """Format the corpus awk header line from facts already collected.

    An absent executable or version is named, never rendered as if probed.

    Returns
    -------
    str
        The one-line report naming what the probe found.
    """
    found = facts.executable or "no awk"
    banner = facts.banner or "version unknown"
    override = " [JOB_CORPUS_AWK]" if facts.named else ""
    return f"job corpus awk: {found} ({banner}){override}"


def pytest_report_header(config: pytest.Config) -> str:
    """Report the awk resolved at configuration, without probing again.

    Returns
    -------
    str
        The header line built from the facts `pytest_configure` stored.
    """
    return report_header_line(config.stash[AWK_FACTS_KEY])


@pytest.fixture(scope="session")
def corpus_root() -> pathlib.Path:
    """Return the corpus root directory, which holds ``jobs/<job-id>/``.

    Returns
    -------
    pathlib.Path
        The directory the corpus loader reads jobs from.
    """
    return CORPUS_ROOT


@pytest.fixture(scope="session")
def ratified_register_text() -> str:
    """Return the fixture register text, known to audit as `ratified`.

    Returns
    -------
    str
        The fixture register's TOML text.
    """
    return (REPOSITORY_ROOT / RATIFIED_REGISTER_RELATIVE).read_text(encoding="utf-8")


@pytest.fixture(scope="session")
def register_defect_rows() -> list[dict[str, str]]:
    """Return each seeded mutation of the fixture and its expected finding.

    Returns
    -------
    list[dict[str, str]]
        The non-clean rows of `register_defects.json`.
    """
    defects = json.loads(REGISTER_DEFECTS_PATH.read_text(encoding="utf-8"))
    return [row for row in defects if row["old"]]


@pytest.fixture(scope="session")
def contract_probe_register() -> contract_model.Register:
    """Load the repository ratification register for probe tests.

    Returns
    -------
    contract_model.Register
    """
    return toml_register.load_register_file(
        REPOSITORY_ROOT / CONTRACT_REGISTER_RELATIVE, CONTRACT_REGISTER_RELATIVE
    )


@pytest.fixture(scope="session")
def contract_live_outcomes(
    contract_probe_register: contract_model.Register,
) -> dict[str, contract_model.ProbeOutcome]:
    """Run every declared register probe once and return its outcome.

    Returns
    -------
    dict[str, contract_model.ProbeOutcome]
    """
    runner = probe_runner.CorpusProbeRunner(
        process_runner.ProcessRunner(corpus_root=REPOSITORY_ROOT)
    )
    return contract_repository_evidence.probe_outcomes(
        contract_probe_register.probes, runner
    )


@pytest.fixture(scope="session")
def repository_register() -> tuple[model.RegisterEntry, ...]:
    """Load the committed decision register from its marked table.

    Returns
    -------
    tuple[model.RegisterEntry, ...]
        Every register row in document order.
    """
    path = REPOSITORY_ROOT / DECISION_REGISTER_RELATIVE
    return markdown_docs.load_register(
        path.read_text(encoding="utf-8"), DECISION_REGISTER_RELATIVE
    )


@pytest.fixture(scope="session")
def repository_task_ids() -> tuple[str, ...]:
    """Load the roadmap task identifiers in delivery order.

    Returns
    -------
    tuple[str, ...]
        The task identifiers, without their trailing full stop.
    """
    path = REPOSITORY_ROOT / ROADMAP_RELATIVE
    return markdown_docs.load_roadmap_task_ids(
        path.read_text(encoding="utf-8"), ROADMAP_RELATIVE
    )


@pytest.fixture(scope="session")
def job_corpus_findings_text() -> str:
    """Return the committed Phase 1 findings document.

    Returns
    -------
    str
        The document text that must mention every observation identifier.
    """
    return (REPOSITORY_ROOT / JOB_CORPUS_RELATIVE).read_text(encoding="utf-8")


@pytest.fixture(scope="session")
def repository_jobs(corpus_root: pathlib.Path) -> tuple[model.CorpusJob, ...]:
    """Load every job committed to the repository corpus, ordered by directory.

    Returns
    -------
    tuple[model.CorpusJob, ...]
        The loaded jobs.
    """
    return toml_jobs.load_jobs(corpus_root)


@pytest.fixture(scope="session")
def process_runner_instance(
    corpus_root: pathlib.Path, pytestconfig: pytest.Config
) -> process_runner.ProcessRunner:
    """Return a runner rooted at the repository corpus, using the session awk.

    Returns
    -------
    process_runner.ProcessRunner
        The runner the corpus tests execute implementations through.
    """
    facts = pytestconfig.stash[AWK_FACTS_KEY]
    return process_runner.ProcessRunner(
        corpus_root=corpus_root, awk_executable=facts.executable
    )


@dataclasses.dataclass(frozen=True, slots=True)
class RepositoryEvidence:
    """The committed corpus, register, roadmap tasks, and findings document."""

    jobs: tuple[model.CorpusJob, ...]
    """Every loaded job in the repository corpus."""

    register: tuple[model.RegisterEntry, ...]
    """The committed decision-register rows in document order."""

    task_ids: tuple[str, ...]
    """The roadmap task identifiers in delivery order."""

    findings_text: str
    """The Phase 1 findings document that must mention every observation."""


@pytest.fixture(scope="session")
def repository_evidence(
    repository_jobs: tuple[model.CorpusJob, ...],
    repository_register: tuple[model.RegisterEntry, ...],
    repository_task_ids: tuple[str, ...],
    job_corpus_findings_text: str,
) -> RepositoryEvidence:
    """Bundle the committed evidence the repository audit consumes.

    Returns
    -------
    RepositoryEvidence
        The loaded corpus, register, task identifiers, and findings text.
    """
    return RepositoryEvidence(
        repository_jobs,
        repository_register,
        repository_task_ids,
        job_corpus_findings_text,
    )


@pytest.fixture(scope="session")
def reference_implementation(
    repository_jobs: tuple[model.CorpusJob, ...],
) -> tuple[model.CorpusJob, model.ScriptImplementation]:
    """Select a reference and its job without relying on alternative order.

    Tests can unpack ``job, reference = reference_implementation`` and retain
    the containing case metadata with the narrowed executable type. An absent
    reference fails the fixture rather than yielding nothing to compare.

    Returns
    -------
    tuple[model.CorpusJob, model.ScriptImplementation]
        The first job/reference pair.
    """
    for job in repository_jobs:
        for implementation in job.alternatives:
            match implementation:
                case model.ScriptImplementation(kind=model.ScriptKind.REFERENCE):
                    return job, implementation
    pytest.fail("the corpus must contain a reference implementation")
