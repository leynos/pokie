"""Run declared subprocess probes through the corpus `ProcessRunner`.

A probe is a standard-library script with arguments and standard input, so it
maps directly onto `ScriptImplementation` and `JobCase`.
"""

import dataclasses
import os
import pathlib
import typing as typ

from job_corpus import model as corpus_model

from contract_ratification import model

if typ.TYPE_CHECKING:  # pragma: no cover - type-checking imports only.
    from job_corpus.adapters import process_runner


@dataclasses.dataclass(frozen=True, slots=True)
class CorpusProbeRunner:
    """Adapt the probe port to `ProcessRunner`.

    Attributes
    ----------
    runner : process_runner.ProcessRunner
        The runner rooted at the repository, so script paths resolve
        repository-relative.
    host_is_posix : bool
        Whether declared POSIX-only probes may run on this host. The default
        reads the host platform, and tests may set it to simulate another.
    """

    runner: process_runner.ProcessRunner
    host_is_posix: bool = dataclasses.field(default_factory=lambda: os.name == "posix")

    def run(self, probe: model.Probe) -> model.ProbeOutcome:
        """Run one declared probe and return its decoded outcome.

        Invalid UTF-8 bytes in captured output become the Unicode replacement
        character, keeping the domain independent of raw process bytes.

        Parameters
        ----------
        probe : model.Probe
            The declared probe, including script, arguments, and input.

        Returns
        -------
        model.ProbeOutcome
            The decoded outputs, exit status, timeout flag, or declared
            non-POSIX skip reason.
        """
        if not self.host_is_posix and probe.platform is model.PlatformRequirement.POSIX:
            return model.ProbeOutcome(
                stdout="",
                exit_status=0,
                skipped_reason=probe.skip_reason,
            )
        implementation = corpus_model.ScriptImplementation(
            kind=corpus_model.ScriptKind.REFERENCE,
            path=pathlib.PurePosixPath(probe.script),
            args=probe.args,
        )
        case = corpus_model.JobCase(
            case_id=probe.id,
            tags=(),
            operands=(),
            inputs=(corpus_model.InputFile("stdin", probe.stdin.encode("utf-8")),),
            expected=corpus_model.ExpectedOutcome(
                stdout=probe.expected_stdout.encode("utf-8"),
                exit_status=probe.expected_status,
                failure=corpus_model.Failure.NONE,
            ),
            earliest_task="1.1.2",
        )
        observed = self.runner.run(implementation, case)
        return model.ProbeOutcome(
            stdout=observed.stdout.decode("utf-8", errors="replace"),
            stderr=observed.stderr.decode("utf-8", errors="replace"),
            exit_status=observed.exit_status,
            timed_out=observed.timed_out,
        )
