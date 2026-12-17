"""Ports the register domain depends on, and the adapters that satisfy them."""

import typing as typ

if typ.TYPE_CHECKING:
    import pathlib

    from job_corpus import model as corpus_model

    from contract_ratification import model


class RegisterLoader(typ.Protocol):
    """Decodes one register document supplied as text.

    The repository and fixture registers both come through this port, so the
    domain never parses TOML itself.
    """

    def load(
        self, document_text: str, relative: pathlib.PurePosixPath
    ) -> model.Register:
        """Load one register document.

        Parameters
        ----------
        document_text : str
            The document's text, already decoded.
        relative : pathlib.PurePosixPath
            The file's path relative to the repository root.

        Returns
        -------
        model.Register
            The decoded register.
        """


class ProbeRunner(typ.Protocol):
    """Runs one declared subprocess probe and reports what it did."""

    def run(self, probe: model.Probe) -> corpus_model.ObservedOutcome:
        """Run one probe.

        Parameters
        ----------
        probe : model.Probe
            The declared probe, including its script, arguments, and input.

        Returns
        -------
        corpus_model.ObservedOutcome
            The captured output, status, and timeout flag.
        """
