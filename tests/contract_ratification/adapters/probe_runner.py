"""Run declared subprocess probes through the corpus `ProcessRunner`.

A probe is a standard-library script with arguments and standard input, so it
maps directly onto `ScriptImplementation` and `JobCase`.
"""

import dataclasses
import typing as typ

from job_corpus import model as corpus_model

if typ.TYPE_CHECKING:  # pragma: no cover - type-checking imports only.
    from job_corpus.adapters import process_runner

    from contract_ratification import model


@dataclasses.dataclass(frozen=True, slots=True)
class CorpusProbeRunner:
    """Adapt the probe port to `ProcessRunner`.

    Attributes
    ----------
    runner : process_runner.ProcessRunner
        The runner rooted at the repository, so script paths resolve
        repository-relative.
    """

    runner: process_runner.ProcessRunner

    def run(self, probe: model.Probe) -> corpus_model.ObservedOutcome:
        """Run one declared probe and return its observed outcome.

        Parameters
        ----------
        probe : model.Probe
            The declared probe, including script, arguments, and input.

        Returns
        -------
        corpus_model.ObservedOutcome
            The captured output, exit status, and timeout flag.
        """
        implementation = corpus_model.ScriptImplementation(
            kind=corpus_model.ScriptKind.REFERENCE,
            path=probe.script,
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
        return self.runner.run(implementation, case)
