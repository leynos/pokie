"""Architecture checks for the corpus's pure domain modules."""

import ast
import pathlib
import typing as typ

import pytest

if typ.TYPE_CHECKING:
    import collections.abc as cabc

DOMAIN_MODULES = (
    "model",
    "findings",
    "policy",
    "comparison",
    "audit",
    "register_policy",
    "report",
)
CONTRACT_DOMAIN_MODULES = (
    "model",
    "policy",
    "render",
    "completeness",
    "control_model",
    "ports",
    "records_model",
)
CONTRACT_ROOT = pathlib.Path(__file__).resolve().parent / "contract_ratification"
FORBIDDEN = {
    "tomllib",
    "subprocess",
    "os",
    "io",
    "sys",
    "shutil",
    "tempfile",
    "codecs",
}


def forbidden_imports(tree: ast.AST, package: str = "job_corpus") -> set[str]:
    """Return forbidden imports from a tree; ``import os`` yields ``os``.

    Parameters
    ----------
    tree : ast.AST
        The parsed source tree to inspect.
    package : str
        The package whose domain modules are being checked.

    Returns
    -------
    set[str]
        Forbidden module or imported member names.
    """
    modules = set()
    for node in ast.walk(tree):
        match node:
            case ast.Import(names=names):
                modules.update(alias.name for alias in names)
            case ast.ImportFrom():
                modules.update(imported_modules(node, package))
    return {
        name
        for name in modules
        if name.split(".")[0] in FORBIDDEN
        or name.startswith((f"{package}.adapters", "pathlib."))
    }


def forbidden_calls(tree: ast.AST) -> set[str]:
    """Return calls to Python dynamic-execution builtins in a tree.

    Parameters
    ----------
    tree : ast.AST
        The parsed source tree to inspect.

    Returns
    -------
    set[str]
        The names of forbidden builtins called directly by name.
    """
    names = set()
    forbidden = {"exec", "eval", "compile", "__import__"}
    for node in ast.walk(tree):
        match node:
            case ast.Call(func=ast.Name(id=name)) if name in forbidden:
                names.add(name)
    return names


def imported_roots(tree: ast.AST) -> set[str]:
    """Return the top-level module names a tree imports.

    Parameters
    ----------
    tree : ast.AST
        The parsed source tree to inspect.

    Returns
    -------
    set[str]
        The root module of every import statement.
    """
    roots = set()
    for node in ast.walk(tree):
        match node:
            case ast.Import(names=names):
                roots.update(alias.name.split(".")[0] for alias in names)
            case ast.ImportFrom(module=module) if module:
                roots.add(module.split(".")[0])
    return roots


def imported_modules(node: ast.ImportFrom, package: str = "job_corpus") -> set[str]:
    """Resolve imports relative to the domain, such as ``from . import adapters``.

    Parameters
    ----------
    node : ast.ImportFrom
        The import statement whose module and member names are resolved.
    package : str
        The package whose domain modules are being checked.

    Returns
    -------
    set[str]
        Module and selected imported names used by the boundary filter.
    """
    prefix = f"{package}." if node.level else ""
    module = prefix + (node.module or "")
    names = {module}
    if node.module in {None, package, "pathlib"}:
        stem = module.rstrip(".")
        names.update(f"{stem}.{alias.name}" for alias in node.names)
    names.discard("pathlib.PurePosixPath")
    return names


def pathlib_member_accesses(tree: ast.AST) -> cabc.Iterator[str]:
    """Yield imported pathlib members, normalizing module aliases.

    For example, ``pl.Path`` yields ``pathlib.Path`` after its alias import.
    A pure path's ``parent`` remains an instance property, not a module member.

    Parameters
    ----------
    tree : ast.AST
        The already parsed tree shared with the import check.

    Yields
    ------
    str
        Each direct pathlib member under the canonical module name.
    """
    aliases = set()
    members = []
    for node in ast.walk(tree):
        match node:
            case ast.Import(names=names):
                aliases.update(
                    alias.asname or "pathlib"
                    for alias in names
                    if alias.name == "pathlib"
                )
            case ast.Attribute(value=ast.Name(id=qualifier), attr=member):
                members.append((qualifier, member))
    for qualifier, member in members:
        if qualifier in aliases:
            yield f"pathlib.{member}"


def check_modules(root: pathlib.Path, package: str, modules: tuple[str, ...]) -> None:
    """Check concrete domain sources; adapters are forbidden imports.

    Parameters
    ----------
    root : pathlib.Path
        The directory containing the implemented domain modules.
    package : str
        The domain package the modules belong to.
    modules : tuple[str, ...]
        The module stems that must exist under ``root`` and stay pure.
    """
    for name in modules:
        path = root / f"{name}.py"
        is_deferred_report = package == "job_corpus" and name == "report"
        if is_deferred_report and not path.exists():
            continue  # The report module lands in EP-M2.
        assert path.exists(), f"domain module {name} must exist under root"
        tree = ast.parse(path.read_text())
        forbidden = forbidden_imports(tree, package)
        assert not forbidden, f"{name} imports forbidden modules: {sorted(forbidden)}"
        calls = forbidden_calls(tree)
        assert not calls, f"{name} calls dynamic execution: {sorted(calls)}"
        disallowed = set(pathlib_member_accesses(tree)) - {"pathlib.PurePosixPath"}
        assert not disallowed, f"{name} uses pathlib attributes: {sorted(disallowed)}"


def check_domain_modules(corpus_root: pathlib.Path) -> None:
    """Check the job-corpus domain modules for forbidden imports and I/O.

    Parameters
    ----------
    corpus_root : pathlib.Path
        The directory containing the implemented domain modules.
    """
    check_modules(corpus_root, "job_corpus", DOMAIN_MODULES)


def check_contract_domain_modules(root: pathlib.Path) -> None:
    """Check the contract-ratification domain modules for forbidden imports.

    Parameters
    ----------
    root : pathlib.Path
        The directory containing the implemented domain modules.
    """
    check_modules(root, "contract_ratification", CONTRACT_DOMAIN_MODULES)


@pytest.mark.parametrize(
    "is_missing", [False, True], ids=["repository", "misplaced-root"]
)
def test_domain_modules_keep_io_outside_policy(
    corpus_root: pathlib.Path, tmp_path: pathlib.Path, *, is_missing: bool
) -> None:
    """Validate concrete domain modules and reject an empty misplaced corpus root."""
    if is_missing:
        with pytest.raises(AssertionError, match="domain module"):
            check_domain_modules(tmp_path)
    else:
        check_domain_modules(corpus_root)


@pytest.mark.parametrize(
    "is_missing", [False, True], ids=["repository", "misplaced-root"]
)
def test_contract_domain_modules_keep_io_outside_policy(
    tmp_path: pathlib.Path, *, is_missing: bool
) -> None:
    """Validate contract domain modules and reject a misplaced contract root."""
    if is_missing:
        with pytest.raises(AssertionError, match="domain module"):
            check_contract_domain_modules(tmp_path)
    else:
        check_contract_domain_modules(CONTRACT_ROOT)


@pytest.mark.parametrize("module", ["model", "records_model"])
def test_contract_value_modules_import_no_codec_or_pathlib(module: str) -> None:
    """The contract value models import no codec or path module."""
    source = (CONTRACT_ROOT / f"{module}.py").read_text(encoding="utf-8")
    imported = imported_roots(ast.parse(source))
    prohibited = imported & {"codecs", "pathlib"}
    assert not prohibited, f"{module} imports {sorted(prohibited)}"


@pytest.mark.parametrize(
    ("source", "is_allowed"),
    [
        ("from contract_ratification import adapters", False),
        ("from contract_ratification.adapters import toml_register", False),
        ("from . import adapters", False),
        ("from .adapters import toml_register", False),
        ("from . import model", True),
        ("from pathlib import Path", False),
        ("from pathlib import PurePosixPath", True),
    ],
)
def test_contract_boundary_detector_classifies_imports(
    source: str, *, is_allowed: bool
) -> None:
    """Contract domain imports pass while adapter imports fail."""
    why = f"the detector must classify {source!r} as allowed={is_allowed}"
    forbidden = forbidden_imports(ast.parse(source), "contract_ratification")
    assert bool(forbidden) is not is_allowed, why


@pytest.mark.parametrize(
    ("source", "is_allowed"),
    [
        ("exec('x')", False),
        ("eval('1')", False),
        ("compile('1', '<s>', 'eval')", False),
        ("re.compile('x')", True),
    ],
)
def test_contract_boundary_detector_rejects_dynamic_execution(
    source: str, *, is_allowed: bool
) -> None:
    """Domain modules cannot call dynamic-execution builtins."""
    why = f"the detector must classify {source!r} as allowed={is_allowed}"
    assert bool(forbidden_calls(ast.parse(source))) is not is_allowed, why


@pytest.mark.parametrize(
    ("source", "is_allowed"),
    [
        ("import os", False),
        ("from subprocess import run", False),
        ("from job_corpus import adapters", False),
        ("from job_corpus.adapters import toml_jobs", False),
        ("from pathlib import Path", False),
        ("from pathlib import PosixPath", False),
        ("from . import adapters", False),
        ("from .adapters import toml_jobs", False),
        ("from . import model", True),
        ("from .model import Failure", True),
        ("from pathlib import PurePosixPath", True),
    ],
)
def test_boundary_detector_classifies_imports(source: str, *, is_allowed: bool) -> None:
    """Pure domain imports pass while concrete and relative adapter imports fail."""
    why = f"the architecture detector must classify {source!r} as allowed={is_allowed}"
    assert bool(forbidden_imports(ast.parse(source))) is not is_allowed, why


@pytest.mark.parametrize(
    ("access", "is_allowed"),
    [
        ("Path.cwd()", False),
        ("PurePosixPath('example')", True),
        ("PurePosixPath('example').parent", True),
    ],
)
def test_pathlib_alias_preserves_only_pure_path_access(
    tmp_path: pathlib.Path, access: str, *, is_allowed: bool
) -> None:
    """Aliases retain pure path construction and cannot hide filesystem access."""
    for name in DOMAIN_MODULES:
        if name == "report":
            continue
        source = (
            f"import pathlib as pl\nvalue = pl.{access}\n" if name == "policy" else ""
        )
        (tmp_path / f"{name}.py").write_text(source)
    if is_allowed:
        check_domain_modules(tmp_path)
    else:
        with pytest.raises(AssertionError, match="uses pathlib attributes"):
            check_domain_modules(tmp_path)
