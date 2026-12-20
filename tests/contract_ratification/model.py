"""Frozen domain values for the contract-ratification register.

They mirror `register.toml` and keep the domain modules (`policy`, `render`,
`completeness`, `control_model`, `records_model`, and `ports`) pure: only
`contract_ratification.adapters` reads files, starts probes, parses Python, or
formats and compares index tables.
"""

import dataclasses
import enum
import typing as typ

if typ.TYPE_CHECKING:  # pragma: no cover - type-checking imports only.
    import collections.abc as cabc


class ContractArea(enum.StrEnum):
    """The contract areas 1.1.2 ratifies, plus routed lexical items.

    `LEXICAL` holds only items routed to a later task; it is never counted as
    a ratified area and carries no owner verdict.
    """

    SCOPE = "scope"
    INPUT_OWNERSHIP = "input-ownership"
    CONTROL_TRANSFER = "control-transfer"
    BINDING_VISIBILITY = "binding-visibility"
    FINALIZATION = "finalization"
    LEXICAL = "lexical"

    @property
    def prefix(self) -> str:
        """The decision identifier prefix; `SCOPE-1` names ``SCOPE``.

        Returns
        -------
        str
        """
        return _AREA_PREFIXES[self]


_AREA_PREFIXES: dict[ContractArea, str] = {
    ContractArea.SCOPE: "SCOPE",
    ContractArea.INPUT_OWNERSHIP: "INPUT",
    ContractArea.CONTROL_TRANSFER: "CONTROL",
    ContractArea.BINDING_VISIBILITY: "BIND",
    ContractArea.FINALIZATION: "FINAL",
    ContractArea.LEXICAL: "LEX",
}

RATIFIED_AREAS: tuple[ContractArea, ...] = tuple(
    area for area in ContractArea if area is not ContractArea.LEXICAL
)
"""The five areas an owner verdict must accept."""


class Disposition(enum.StrEnum):
    """How a decision relates to the proposal it ratifies."""

    RATIFIED = "ratified"
    AMENDED = "amended"
    DEFERRED = "deferred"


class Effect(enum.StrEnum):
    """What a counterexample does to the contract it tests."""

    UPHOLDS = "upholds"
    CLARIFIES = "clarifies"
    AMENDS = "amends"
    FALSIFIES = "falsifies"


class OwnerVerdict(enum.StrEnum):
    """The project owner's decision on one contract area."""

    PENDING = "pending"
    ACCEPTED = "accepted"
    REJECTED = "rejected"
    SUPERSEDED = "superseded"


class RatificationVerdict(enum.StrEnum):
    """The register-wide outcome, in precedence order."""

    REVISE_CONTRACTS = "revise-contracts"
    REVISE_EVIDENCE = "revise-evidence"
    PENDING_OWNER = "pending-owner"
    RATIFIED = "ratified"


class ProbeRole(enum.StrEnum):
    """Why a subprocess probe exists in the evidence."""

    WITNESS = "witness"
    CONTROL = "control"
    AXIOM = "axiom"


class PlatformRequirement(enum.StrEnum):
    """The host platform on which a probe must run rather than skip."""

    ANY = "any"
    POSIX = "posix"


class FindingKind(enum.StrEnum):
    """Which condition a register defect bears on.

    `FALSIFICATION` is the only kind that demands a contract revision; the
    other kinds are evidence defects the implementer fixes.
    """

    STRUCTURE = "structure"
    EVIDENCE = "evidence"
    FALSIFICATION = "falsification"
    OWNER = "owner"


@dataclasses.dataclass(frozen=True, slots=True)
class Decision:
    """One ratified contract rule with its evidence and downstream tasks."""

    id: str
    area: ContractArea
    rule: str
    disposition: Disposition
    proposal: str
    documents: tuple[str, ...]
    counterexamples: tuple[str, ...]
    evidence: tuple[str, ...]
    discharged_by: tuple[str, ...]


@dataclasses.dataclass(frozen=True, slots=True)
class AreaVerdict:
    """The owner's verdict on one contract area."""

    area: ContractArea
    owner_verdict: OwnerVerdict
    decided_on: str
    decided_in: str
    exceptions: tuple[str, ...]


@dataclasses.dataclass(frozen=True, slots=True)
class Counterexample:
    """A concrete program, input, or host behaviour that tested a contract."""

    id: str
    area: ContractArea
    summary: str
    effect: Effect
    evidence: tuple[str, ...]


@dataclasses.dataclass(frozen=True, slots=True)
class Probe:
    """A declared subprocess probe and its expected observable outcome.

    `script` is a repository-relative POSIX path as text; adapters convert it
    to a path when they inspect or execute the script.
    """

    id: str
    role: ProbeRole
    script: str
    args: tuple[str, ...]
    stdin: str
    expected_stdout: str
    expected_stdout_prefix: bool
    expected_status: int
    pairs_with: str
    expected_stderr: str | None = None
    expected_stderr_prefix: bool = False
    expected_stdout_count_below: int | None = None
    platform: PlatformRequirement = PlatformRequirement.ANY
    skip_reason: str = ""


@dataclasses.dataclass(frozen=True, slots=True)
class Register:
    """The whole ratification register, loaded from one TOML document."""

    verdicts: tuple[AreaVerdict, ...]
    decisions: tuple[Decision, ...]
    counterexamples: tuple[Counterexample, ...]
    probes: tuple[Probe, ...]


@dataclasses.dataclass(frozen=True, slots=True)
class ProbeOutcome:
    """A probe's decoded, domain-facing result."""

    stdout: str
    exit_status: int
    stderr: str = ""
    timed_out: bool = False
    skipped_reason: str = ""


@dataclasses.dataclass(frozen=True, slots=True)
class EvidenceIndex:
    """The resolvable identifiers an adapter collects from the repository.

    Every field is a set of identifiers or decoded outcomes, so policy can
    resolve references and compare output without touching bytes, files, or
    processes.
    """

    probe_outcomes: cabc.Mapping[str, ProbeOutcome]
    cases: frozenset[str]
    observations: frozenset[str]
    tests: frozenset[str]
    citations: frozenset[str]
    task_ids: frozenset[str]


@dataclasses.dataclass(frozen=True, slots=True)
class Finding:
    """One defect in the register or its evidence, with a stable subject."""

    kind: FindingKind
    subject: str
    message: str


@dataclasses.dataclass(frozen=True, slots=True)
class VerdictConditions:
    """The four booleans the verdict precedence is defined over."""

    has_falsification: bool
    has_evidence_defect: bool
    has_pending_owner: bool
    is_accepted: bool


@dataclasses.dataclass(frozen=True, slots=True)
class RatificationReport:
    """The sorted findings and the verdict they imply."""

    verdict: RatificationVerdict
    findings: tuple[Finding, ...]
