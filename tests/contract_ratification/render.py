"""Project register decisions into an ordered, domain-shaped index.

Presentation serialization lives in `contract_ratification.adapters`, so this
domain module contains no table syntax or document-parsing code.
"""

import dataclasses
import re

from contract_ratification import model

_SUFFIX = re.compile(r"-([0-9]+)$")


@dataclasses.dataclass(frozen=True, slots=True)
class DecisionIndexRow:
    """One decision's domain values for a decision-index row.

    Attributes
    ----------
    identifier : str
        The decision identifier, without presentation decoration.
    area : model.ContractArea
        The area the decision belongs to.
    disposition : model.Disposition
        How the decision relates to its proposal.
    owner_verdict : model.OwnerVerdict | None
        The area's owner verdict, or ``None`` when no verdict exists.
    decided_on : str | None
        The owner-verdict date, or ``None`` when absent.
    """

    identifier: str
    area: model.ContractArea
    disposition: model.Disposition
    owner_verdict: model.OwnerVerdict | None
    decided_on: str | None


def _sort_key(decision: model.Decision) -> tuple[int, int, str]:
    """Order decisions by area, then numerically by identifier suffix.

    Returns
    -------
    tuple[int, int, str]
    """
    area_order = list(model.ContractArea).index(decision.area)
    suffix = _SUFFIX.search(decision.id)
    number = int(suffix.group(1)) if suffix else 0
    return (area_order, number, decision.id)


def _verdict_for(
    register: model.Register, area: model.ContractArea
) -> model.AreaVerdict | None:
    """Return the first area verdict naming ``area``, if there is one.

    Returns
    -------
    model.AreaVerdict | None
    """
    return next((v for v in register.verdicts if v.area is area), None)


def decision_index_rows(register: model.Register) -> tuple[DecisionIndexRow, ...]:
    """Return ordered domain rows for the register's decision index.

    Parameters
    ----------
    register : model.Register
        The register whose decisions and area verdicts are projected.

    Returns
    -------
    tuple[DecisionIndexRow, ...]
        One row per decision, ordered by area and numeric identifier.

    Examples
    --------
    A decision without an area verdict projects ``None`` fields::

        row = decision_index_rows(register)[0]
        assert row.owner_verdict is None
    """
    rows: list[DecisionIndexRow] = []
    for decision in sorted(register.decisions, key=_sort_key):
        verdict = _verdict_for(register, decision.area)
        rows.append(
            DecisionIndexRow(
                identifier=decision.id,
                area=decision.area,
                disposition=decision.disposition,
                owner_verdict=verdict.owner_verdict if verdict else None,
                decided_on=(
                    verdict.decided_on if verdict and verdict.decided_on else None
                ),
            )
        )
    return tuple(rows)
