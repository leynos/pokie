"""Pure model of record splitting, decoding failures, and field splitting."""

import dataclasses

from contract_ratification import ports


@dataclasses.dataclass(frozen=True, slots=True)
class InputPlan:
    """Whether a program reads input, and its usage status if not."""

    reads_input: bool
    status: int
    message: str = ""


@dataclasses.dataclass(frozen=True, slots=True)
class FieldModel:
    """Reference field splitting for INPUT-7 and INPUT-10."""

    @staticmethod
    def fields(record: str, fs: str) -> tuple[str, ...]:
        """Split one record into fields.

        Returns
        -------
        tuple[str, ...]
        """
        if fs == " ":
            return tuple(record.split())
        return tuple(record.split(fs)) if record else ()

    @staticmethod
    def freeze(*, preamble_fs: str | None, start_fs: str | None) -> str:
        """Resolve the separator frozen before the first operand opens.

        Returns
        -------
        str
        """
        if start_fs is not None:
            return start_fs
        if preamble_fs is not None:
            return preamble_fs
        return " "

    @staticmethod
    def validate_fs(fs: str) -> str | None:
        """Return an FS diagnostic, or None when the separator is valid.

        Returns
        -------
        str | None
        """
        if not fs:
            return "FS must not be empty; separators are literal"
        if len(fs) > 1 and any(char in ".*+?[](){}|^$\\" for char in fs):
            return "FS is a literal separator; regex metacharacters are not allowed"
        return None


@dataclasses.dataclass(frozen=True, slots=True)
class InputModel:
    """Reference lifecycle rule for programs with no input sources."""

    @staticmethod
    def plan(*, has_rules: bool, has_end: bool, operands: tuple[str, ...]) -> InputPlan:
        """Decide whether the program reads input and whether operands are valid.

        Returns
        -------
        InputPlan
        """
        reads_input = has_rules or has_end
        if reads_input:
            return InputPlan(reads_input=True, status=0)
        if operands:
            return InputPlan(
                reads_input=False,
                status=2,
                message="program reads no input but operands were given",
            )
        return InputPlan(reads_input=False, status=0)


class RecordModel:
    """Pure model of record splitting: split on LF after normalizing CRLF."""

    @staticmethod
    def records(data: bytes, encoding: str = "utf-8") -> ports.Records:
        """Decode and split one operand.

        Returns
        -------
        ports.Records
        """
        try:
            text = data.decode(encoding, errors="strict")
        except UnicodeDecodeError as error:
            return ports.Records(
                records=(),
                failure=ports.RecordFailure(
                    operand="",
                    line=data.count(b"\n", 0, error.start) + 1,
                    nr=1,
                    message=f"invalid {encoding} byte at offset {error.start}",
                ),
            )
        return ports.Records(records=_split(text))


def _split(text: str) -> tuple[str, ...]:
    """Split decoded text into records after removing CR before LF and at EOF.

    Returns
    -------
    tuple[str, ...]
    """
    if not text:
        return ()
    normalized = text.replace("\r\n", "\n")
    if normalized.endswith("\r"):
        normalized = normalized[:-1]
        return tuple(normalized.split("\n"))
    normalized = normalized.removesuffix("\n")
    return tuple(normalized.split("\n"))
