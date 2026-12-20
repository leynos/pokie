# pokie technical design

Status: ratified v0.2 (2026-12-11). Updated: 2026-12-20. Audience:
implementers, reviewers, and contributors evaluating the language.

Product scope comes from `docs/terms-of-reference.md`; terminology comes from
`docs/context.md`. Structured interface shapes in `docs/design-contracts.md`
take precedence over informal examples here. The architecture decision records
(ADRs) record individual decisions. No interpreter exists yet.

## 1. Purpose, authority, and scope

Pokie combines ordered record processing with Python statements and library
calls. Regex rules produce captures; cases decide which extracted values are
useful; explicit adapters validate or convert those values. This design
addresses G1–G5 in the terms of reference without introducing a separate Python
implementation or a concurrent execution model.

The initial boundary is a trusted local program processing decoded lines
sequentially. It includes initialization, ordered rules, final output,
positional fields, capture cases, guards, and a small adapter catalogue.
Ordinary imports use the selected environment. Additional parsing formats and
performance optimizations have evidence gates in §11.

On 2026-12-11 the project owner approved this plan, accepted every recommended
decision, and accepted ADR 0001 at
<https://github.com/leynos/pokie/pull/39#issuecomment-7637824732>. The
contracts below are ratified v0.2 for the first release, with amendments
recorded in ADRs 0002 and 0005 and enumerated in the
[decision register](decision-register.md) and
[design contracts](design-contracts.md) §6. Terms-of-reference Q2, Q4, Q6, and
Q7 remain open; distribution, custom adapter registration, the wider validator
catalogue, and performance thresholds are not settled here. The roadmap must
update these documents when an experiment changes a contract.

## 2. Prior art and architecture decision

PAWK already combines Python line processing with begin/end actions and pattern
selection; pyawk also proposes Python as an awk alternative.[^1][^2] Pokie's
hypothesis is that structural capture dispatch and semantic adapters make
validation-heavy scripts easier to read. That hypothesis needs user evidence;
Python library support alone does not establish differentiation.

The implementation starts in Python and lowers an explicit pokie intermediate
representation (IR) to Python abstract syntax trees (ASTs). Python documents
compilation of AST objects into code objects.[^3] CPython then executes the
program. This reuses Python execution semantics and the operator's environment
while keeping pokie's extra constructs visible in a compiler-owned
representation.

| Approach                                       | Benefit                                                | Cost and disposition                                                                                          |
| ---------------------------------------------- | ------------------------------------------------------ | ------------------------------------------------------------------------------------------------------------- |
| Pokie IR to Python AST to CPython              | Structured transformations and existing Python runtime | Compiler must preserve binding and source semantics; accepted initial direction (ADR 0001)                    |
| Text-template translation to Python            | Small first demonstration                              | Escaping, indentation, and source association become string manipulation; reject as production lowering       |
| Rust state machine with per-rule Python frames | Independent scheduling and native hot paths            | Must specify cross-frame state and Python control flow; defer until measured need                             |
| RustPython execution                           | Rust-hosted Python interpreter                         | A different interpreter creates a separate compatibility obligation; reject for initial library-reuse promise |

Table 1: Execution alternatives and their engineering trade-offs.

RustPython describes an interpreter implemented in Rust rather than CPython
bindings.[^4] That does not prove a particular package fails there. The choice
is to avoid adding another interpreter compatibility matrix before pokie
demonstrates value. Embedded CPython via Rust remains a later option; it is not
required for the initial compiler.

See [ADR 0001](adrs/adr-0001-lower-pokie-through-python-asts.md),
`docs/adrs/adr-0001-lower-pokie-through-python-asts.md`, accepted on 2026-12-17
with the accepted lowering constraints in SCOPE-1, SCOPE-2, BIND-1, BIND-5,
CONTROL-2, and CONTROL-3.

## 3. Language and lexical contract

### 3.1. Program structure

A Python preamble precedes lifecycle blocks and rules. It can contain imports,
definitions, and assignments. The preamble is any Python suite, runs once after
static validation and before `start:`, and is one compilation unit: a
`from __future__` import may appear only at the start of the preamble and
applies to every section and generated helper (SCOPE-2; SCOPE-3). At section
level, `return`, `yield`, `await`, `async for`, `async with`, and `nonlocal`
are static errors, while `global` is permitted (SCOPE-4).

There is at most one `start:` and one `end:`; rules retain source order.
Lifecycle placement is `start`, rules, then `end`. A top-level statement after
the first lifecycle block or rule is a static error rather than silently moved
across execution stages (SCOPE-3). A program with no rules and no `end:` block
reads no input, and operands supplied to it are a usage error with status 2
(INPUT-6). The preamble runs once, followed by `start`, input, and normal
finalization.

Each `when` has either ordinary statements or an entirely case-based suite.
Reject mixing the two at the same indentation. An expression predicate uses
Python truth testing; a regex predicate uses `re.search` against `$0`. Multiple
rules can fire; there is no global first-match-wins dispatch. There is no
implicit print action or automatic creation of accumulators.

### 3.2. Lexical boundaries

Recognize pokie keywords only in their grammatical positions. `next`, `exit`,
and `quit` are statements, not calls: a call whose callee is the bare name
`exit` or `quit` is a static error, and `next` or `exit` is valid only as a
whole simple statement in a rule action (CONTROL-1). After `when`, a leading
slash introduces a regex literal; otherwise parse a Python expression, so
`when total / samples > 2:` remains division. A regex closes at an unescaped
slash outside a character class. Preserve regex escapes, remove only delimiter
escaping `\/`, and initially use inline regex flags instead of inventing suffix
flags.

Recognize `$` followed by a non-negative decimal integer only in expression
positions outside strings and comments. How a following `.` is treated is the
deferred lexical decision LEX-1 (task 1.2.1): one proposed scanner rule reads
`$` as the longest run of ASCII digits and lets a following `.` begin attribute
access, but no lexical rule is ratified here, and the 1.1.2 fixtures write
`($9).isascii()` with explicit parentheses rather than relying on it. A
dedicated token-aware scanner must recognize Python strings, bracket nesting,
comments, and f-string replacement expressions; raw search-and-replace is
unsuitable. Inside an f-string, literal text stays unchanged while a
replacement expression can contain a field reference. Invalid tokens receive
original source spans.

Pass ordinary fragments to Python's parser after lexical normalization. Do not
invoke Python's `tokenize` on unmodified pokie and assume success: its
documented contract targets valid Python source.[^5] A parser-library choice
remains an implementation decision after the lexical corpus exists. Reject
unsupported syntax explicitly. Baseline syntax is CPython 3.14, matching the
scaffold; wider runtime support depends on Q2.

## 4. Record and execution semantics

### 4.1. Input and fields

One driver-owned reader consumes input (INPUT-1). It opens named operands
lazily in order when the previous operand is exhausted; a missing or unreadable
operand is an input failure when reached, after any earlier output, without
`end:` (INPUT-4). With no operands, it reads standard input; `-` selects
standard input explicitly, at most once. When standard input is an input source
and the program reads input, the reader duplicates descriptor 0 and points
descriptor 0 at the null device for the rest of the run, and replaces
`sys.stdin` with a raising guard; otherwise both stay untouched (INPUT-5).

Each operand is decoded by a stateful incremental decoder in strict mode.
Complete records before a decode error are delivered with their effects and
output; the failure names the operand, the line within the operand, and the
global `NR + 1`, and suggests `--encoding` (INPUT-3). `utf-8` keeps a
byte-order mark as content and `utf-8-sig` strips one per operand. After
decoding, records split on U+000A only: a CR immediately before U+000A or at
the end of an unterminated final record is removed, while a lone CR, `\v`, `\f`,
`\x1c` to `\x1e`, U+0085, U+2028, or U+2029 is content. A final unterminated
line is a record, an empty operand has none, and records never span operands
(INPUT-2). `$0` excludes the terminator and remains independent of any matched
substring.

`NR` counts delivered records across all inputs and is readable everywhere: 0
in the preamble and `start:`, and the total delivered in `end:`. `$0`, `$n`,
`NF`, `FNR`, `FILENAME`, `FIELDS`, and `MATCH` are record-scoped and valid only
in rule predicates, guards, and actions; `FIELDS` is a read-only tuple of the
current record's fields, and `FNR` and `FILENAME` are read-only (INPUT-8;
INPUT-10). Out-of-range positive fields read as `""`; `$0` always denotes
record text. `$(expr)` syntax is not adopted (INPUT-10). Reject field access
inside nested definitions initially: functions that need a record receive an
explicit argument, avoiding a hidden lifetime dependency on the latest record.

`FS` may be assigned in the preamble or `start:` or supplied with `-F`, and
freezes before the first operand opens (INPUT-7). `-F` is a usage argument; it
processes `\t` and `\\`, and an empty separator or a separator longer than one
character containing a regex metacharacter is a usage error with status 2 and a
hint that separators are literal. An invalid `FS` at the end of initialization
is an initialization failure with status 1. The default `FS = " "` splits on
Python `str.split()` whitespace, which includes `\x1c` to `\x1f`, `\v`, U+0085,
and U+00A0. Other values are non-empty literal separators; consecutive
separators produce empty fields. With a literal `FS`, an empty record has
`NF == 0`, as in awk, not the one empty field that `"".split(",")` gives. `-F`
establishes the initial value; the preamble or `start:` can override it.

Direct reads from the driver's input stream, including `DictReader(stdin)`, are
outside this contract. Quoted CSV, mutable fields, and library-owned structured
input are deferred to task 6.1.1 (INPUT-1). No special `stdin` object is
injected for action code. Pokie `exit` stops reading and closes every
driver-owned operand before `end:` runs (INPUT-9).

### 4.2. State and lifecycle

Execute compiled code using one module-like program namespace installed as
`sys.modules["__main__"]`, with `__spec__` and `__loader__` `None`,
`__builtins__` the builtins module, and no `__file__` (SCOPE-1). State
naturally persists, and functions defined in the program see that namespace as
their globals. This avoids a frame per rule and avoids making preamble names
function locals merely because the compiler wrapped the program in a function.
`sys.argv` is `[PROGRAM, *operands]`, where `PROGRAM` is the program file path
or `-c`; `sys.path[0]` is the program file directory, or the current directory
for inline programs (SCOPE-7).

Initialization means running the preamble, running `start:`, and validating
`FS` (FINAL-1). `start:` completes before input files open. EOF and pokie
`exit` run `end:` once if and only if initialization succeeded, including on
empty input. Parsing, regex compilation, lowering, Python compilation, and
static validation failures stop execution before user code with status 2 (Table
2). An initialization, input, predicate, guard, adapter, action, suppression,
or unwinding failure stops execution without running `end:`, with status 1
(FINAL-1; FINAL-2). Final aggregates are therefore not printed as apparently
complete results after an aborted run. Cleanup of user-owned resources belongs
in context managers rather than `end:`; no hook spans the lifecycle (FINAL-5).
Driver-owned operands close before `end:` under INPUT-9. A failure in `end:`
gives status 1 and is not retried (FINAL-3). `SystemExit` and
`KeyboardInterrupt` keep host semantics in every section; `sys.exit(n)` from a
rule ends with status `n` without `end:`, and as the last statement of `end:`
reports a status after the summary (FINAL-4).

The driver runs the preamble and `start:` before delivering records in order.
For each record, it evaluates rules in order; matching may invoke registered
adapters, and accepted bindings lead to an action while rejection discards
candidate bindings. External side effects are not rolled back. An action may
continue normally, skip the remaining rules with `next`, or stop normally with
`exit`. The driver runs `end:` after normal EOF or pokie `exit`; unexpected
failures skip `end:`.

The driver flushes standard output before writing a failure diagnostic, which
names the pokie span and section, the operand and line for record-phase
failures, `NR`, and that `end:` was not run; after `end:` it flushes standard
output again, and a non-pipe flush failure is status 1 (FINAL-2). Broken pipes
on standard output use the default POSIX `SIGPIPE` disposition, end silently
without `end:` finishing, and defer the exact shell status to tasks 2.2.2 and
2.2.3 (FINAL-6).

```mermaid
sequenceDiagram
    accTitle: Pokie record processing and lifecycle
    accDescr {
        The driver runs the preamble and start block, then processes records
        in order through rule matching and adapters. Matching accepts and
        commits bindings or rejects them; actions continue, skip rules with
        next, or stop with exit. The end block runs after normal EOF or
        pokie exit. Unexpected failures skip it.
    }
    participant R as RecordReader
    participant P as PersistentProgram
    participant M as RuleMatcher
    participant A as AdapterRegistry
    participant D as Driver

    D->>P: run preamble and start
    loop each record
        R->>D: deliver record
        D->>P: evaluate ordered rules
        P->>M: match predicate and case
        M->>A: attempt(adapter_id, subject)
        A-->>M: Match(value) or NoMatch
        M-->>P: accepted bindings or rejection
        P-->>D: action, next, or exit
    end
    D->>P: run end after EOF or exit
```

**Figure 1:** Proposed record processing and lifecycle sequence.

### 4.3. Control transfer

`next` and `exit` are statements valid only as a whole simple statement in a
rule action; any call whose callee is the bare name `exit` or `quit` is a
static error, while `next(iterator)` keeps its Python meaning (CONTROL-1).
`next` skips remaining rules for the current record. `exit` stops input
normally, closes driver-owned resources, and proceeds to `end:` (INPUT-9). Both
are valid only inside rule actions, including user loops, and are static errors
in the preamble, `start:`, `end:`, and nested `def`, `lambda`, or `class`
bodies; `exit` in `start:` is rejected, unlike awk (CONTROL-4). Ordinary Python
`break` and `continue` retain their loop meanings and are valid only inside a
user-written loop; elsewhere they are static errors, because the generated
record loop would otherwise make them legal (CONTROL-5).

The lowering uses compiler-owned control signals deriving from `BaseException`,
caught only by generated handlers at the record driver boundary (CONTROL-2).
Every enclosing `finally` and context manager `__exit__` runs once, innermost
first, so Python cleanup participates in unwinding. Suppression is detected at
runtime and linted statically: the lowering records a pending signal and treats
an action finishing while it is still pending as an action failure, and static
lint reports bare `except`, `BaseException` handlers, and `finally` `break` or
`continue` around control transfer (CONTROL-3). Aliases, shadowing, computed
handler types, and suppressing context managers defeat the static lint, so the
runtime check is authoritative. An `Exception` raised while a signal unwinds
replaces the signal and is an action failure; `SystemExit` and
`KeyboardInterrupt` keep host semantics (CONTROL-6; FINAL-4).

`SystemExit` and interruption retain Python/process semantics, without an
`end:` guarantee. See
[ADR 0002](adrs/adr-0002-preserve-one-program-scope-and-ordered-lifecycle.md),
`docs/adrs/adr-0002-preserve-one-program-scope-and-ordered-lifecycle.md`.

## 5. Capture and structural-pattern semantics

Regex rules keep the first `re.search` result for that record. Positional cases
receive `match.groups()`; mapping cases receive `match.groupdict()`. An explicit
`MATCH` rule-local binding exposes the regex match object, including
`MATCH.group(0)`. It exists only within a regex rule's guards and action, is a
static error in expression rules, and is unbound by the runtime when the rule
finishes (BIND-6). It is read-only and reserved, so it cannot overwrite a
user's accumulator.

Named groups also occupy positions in the group tuple. Nonparticipating
optional groups become `None`; no capture groups produce `()`. Repeated groups
retain Python regex's last-capture behaviour.[^6] A zero-length match is
successful. Use `case ():` for an empty capture tuple, never `case:`.

Ordinary expression rules may contain actions but not capture case suites. Case
patterns include literals, captures, wildcards, sequences with one star,
mappings, alternatives, `as`, and class patterns. Their ordinary structural
meaning follows Python, with adapter and binding-transaction extensions defined
here.[^7] A named-view mapping ignores extra keys unless its pattern binds a
remainder. Alternative branches use the same view and bind the same names;
reject inconsistent alternatives statically.

Try cases in source order and execute the first with a successful pattern and
guard. If none accepts, that rule has no action; later rules still run.
Candidate names remain private until the pattern and guard both succeed; the
first accepted case commits all its names to the program namespace at once, and
rejected patterns or false guards leave prior program bindings unchanged
(BIND-1). Accepted bindings persist until rebound, as Python loop variables do;
a name bound only by an earlier record's case keeps its value (BIND-7).

Guards evaluate in a generated scope receiving candidates as local parameters
and the program namespace as globals; helpers called from a guard see committed
program state, not candidates (BIND-2). Guards may read the current record's
record-scoped names (INPUT-8), including `MATCH` in regex rules (BIND-4). An
assignment expression anywhere in a guard, including nested comprehensions and
lambdas, is a static error (BIND-3). Guard exceptions propagate. Adapter and
guard side effects on external objects are not rolled back; transactional
binding does not promise reversible Python.

Generator expressions and lambdas capture the record current when they are
created, through an eagerly evaluated generated scope or default value; `def`
and `class` bodies, annotations, `type` aliases, and type-parameter scopes are
lazily evaluated nested scopes, where record-scoped names are static errors.
Eagerly evaluated positions, including a generator's outermost iterable,
default values, decorators, and class bases, may read record-scoped names;
list, set, and dictionary comprehensions are allowed (BIND-5).

Definitions inside rule actions are allowed and run again for each record; a
class redefined per record fails `pickle`'s identity check for instances made
in earlier records (SCOPE-6).

A name pattern matches `None` too. Put `case name, None:` before
`case name, value:` when handling an optional capture specially. Python's
syntactic irrefutability rule does not classify sequence patterns as
irrefutable. A known regex capture count may justify an additional warning
about provably unreachable later cases; keep that analysis separate.[^7]

## 6. Adapter protocol and initial catalogue

`docs/design-contracts.md` §3 defines `Match(value) | NoMatch`, registration,
and the initial `digits`, `hexstr`, `int`, and `float` candidates. A predicate
preserves its subject; a coercion returns a new value. A successful adapter
result is recursively matched against its inner pattern, so `int(0)` can
recognize an integer zero without binding it.

Resolve registered names in pattern position against a registry frozen before
compilation. They take precedence over class-pattern interpretation only there;
expression calls remain Python. Unregistered class patterns delegate to
Python's structural rules. Rebinding an expression name later does not change a
compiled adapter identity. The compiler diagnoses duplicate registrations and
retains adapter identities in the IR.

Only declared input rejection becomes `NoMatch`. Built-in wrappers catch the
documented conversion errors, never every exception. Python's integer and float
constructors define the selected conversions; their acceptance is broader than
`digits`, including signs and whitespace.[^8] An extension bug must remain an
error rather than silently rejecting data.

Custom adapter registration must happen before compiling patterns. Executing an
arbitrary program preamble to discover adapters would run user code before
validation, and therefore violates the compilation boundary. Choose an explicit
registration API or manifest through Q4's spike; defer in-program `@pattern`
syntax until that phase-ordering problem is solved.

See [ADR 0003](adrs/adr-0003-resolve-adapters-through-an-explicit-registry.md),
`docs/adrs/adr-0003-resolve-adapters-through-an-explicit-registry.md`.

## 7. Compilation and runtime boundaries

The validated pipeline in `docs/design-contracts.md` §5 separates scanning,
parsing, validation, lowering, compilation, and execution. The parser preserves
original coordinates while Python fragments use normalized source.
Normalization therefore needs a reversible coordinate map; replacing `$1` with
a longer expression must not shift diagnostic columns invisibly.

The compiler validates lifecycle order, pattern bindings, view consistency,
reserved names, registry resolution, and control-transfer placement before
running the preamble. It compiles regex literals before execution. Python's
parser and compiler validate ordinary syntax and scope constraints; building an
AST is not sufficient evidence that `compile()` will accept it.[^3]

Runtime helpers own records, matching, adapters, control signals, and
diagnostic translation. Reuse existing equivalents before introducing a helper.
Helpers belong only to pokie compilation/execution, not a general parsing
framework. Their eventual public interfaces require the canonical contract and
developer-guide updates. An IR evaluator is a verification oracle, not a second
production VM.

Reserved names are the `__pokie_` prefix, `NR`, `NF`, `FNR`, `FILENAME`,
`FIELDS`, `MATCH`, `next`, `exit`, and `quit`; `FS` is also reserved except as
an assignment target in the preamble or `start:` (SCOPE-5). A reserved name may
not be the target of an assignment, augmented assignment, `del`, `for`, `with`
or `except` alias, import alias, `global`, `def`, `class`, `type`, or capture
pattern. Reject user access to the `__pokie_` prefix during static analysis;
generated names are unique within a compilation. Access through `globals()` and
`from m import *` remains a residual. Normal Python introspection can still
observe implementation details; this is hygiene, not an isolation boundary.

Populate AST locations and maintain a separate source map for generated helpers
and normalized expressions. Diagnostics must distinguish original user spans
from compiler-generated operations. Preserve chained exceptions and underlying
library frames where useful, while leading with the pokie filename, line, and
input context. Avoid persisting compiled artefacts initially: Python AST and
bytecode compatibility add versioning obligations.

## 8. CLI, distribution, and library compatibility

`docs/design-contracts.md` §4 defines the proposed command-line interface
(CLI), input modes, encoding, diagnostics, and statuses. Parse and validate the
complete program before opening input or producing user output. Usage errors
are distinct from runtime failures. Output from Python `print` is the program's
output; the runtime adds no banner or implicit records.

The initial distribution candidate is a Python package and console entry point
installed into the same environment as libraries used by programs. That avoids
an isolated tool environment silently hiding those libraries. Ratify supported
versions, platforms, package metadata, and installation instructions through Q2
before claiming installability. The scaffold's `hello()` is not the language
CLI and must not be advertised as one.

Compatibility means the documented CPython/environment matrix, not a claim that
every import works. Standard-library imports and selected third-party
pure-Python and native-extension imports must be exercised from installed
artefacts. A clean wheel installation must include runtime resources and the
command entry point, not depend on the source checkout.

## 9. Failure and trust model

Programs and adapters are trusted code with ordinary Python access to files,
networks, imports, and process state. Input records are data; the compiler
never interpolates record values into source or calls `eval` on input. This
protects the language boundary without pretending to sandbox programs.

Compile-time failures include malformed pokie syntax, invalid regexes, illegal
bindings, and unsupported constructs. Runtime failures include decoding, file
access, user code, guard exceptions, adapter bugs, suppression of control
signals, and output errors. Control-signal suppression is checked at runtime by
the pending-signal flag, so aliases and computed handlers cannot hide a
swallowed `next` or `exit` (CONTROL-3). The CLI outcome table specifies whether
finalization runs. Preserve already emitted output on failure and return a
non-zero status; do not attempt an output rollback.

When standard input is an input source, the driver owns descriptor 0 and
replaces `sys.stdin` with a raising guard, so child processes and direct
library reads cannot consume records (INPUT-5). Broken output pipes on POSIX
use the default `SIGPIPE` disposition: the process ends silently and `end:`
does not finish (FINAL-6). Other platform behaviour remains under Q2.

Python regexes have no promised execution deadline here. Hostile patterns,
large records, or accumulating user state can consume unbounded resources.
Changing the regex engine can change accepted syntax and matching results;
acceleration must preserve the contract or require a language decision.
Library-dependent crashes and external side effects remain outside compiler
correctness guarantees.

## 10. Verification and performance evidence

Use a simple IR evaluator and AST execution as separate paths for bounded
differential checking. Compare output, selected rules/cases, accepted bindings,
counters, and failure category. Sharing the matcher would hide matcher defects,
so pattern checks also use direct reference examples and Python structural
matching for the overlapping subset.

The [representative job corpus](job-corpus.md), specified by
[ADR 0004](adrs/adr-0004-define-the-job-corpus-schema-and-reference-oracle.md),
is the input to those differential checks: its reference oracles model the
ratified semantics, and its awk and shell alternatives must agree or declare an
inherent divergence. The
[contract register](../tests/contract_ratification/register.toml) supplies the
executable evidence behind each ratified decision; Table 2 names its decisions
by identifier.

| Property               | Verification decision                                                                                                               | Register evidence                                                                                                                     | Boundary left unchecked                             |
| ---------------------- | ----------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------- | --------------------------------------------------- |
| Ordered rules          | Generate small predicate/action programs and records with Hypothesis; compare traces against the evaluator                          | SCOPE-2, SCOPE-3, CONTROL-1 to CONTROL-6, BIND-2; `tests/test_contract_control.py` and `tests/test_contract_scope.py`                 | Arbitrary external side effects                     |
| Binding isolation      | Generate nested sequences, alternatives, adapter rejections, and false guards; seed previous bindings and assert exact preservation | BIND-1, BIND-3, BIND-4, BIND-7; `tests/test_contract_binding.py`                                                                      | Mutations performed inside guards/adapters          |
| Capture fidelity       | Generate optional, named, empty, and repeated captures; compare views against Python `re`                                           | BIND-4, BIND-6, INPUT-8; `tests/test_contract_binding.py` and corpus cases                                                            | Behaviour of a replacement regex engine             |
| Lifecycle and control  | Enumerate EOF, empty input, `next`, `exit`, nested loops, failures, and `finally`; compare event traces                             | FINAL-1 to FINAL-6, CONTROL-2, CONTROL-3, CONTROL-6, INPUT-9; `tests/test_contract_lifecycle.py` and `tests/test_contract_control.py` | Forced process death and suppressed control signals |
| Source fidelity        | Generate Unicode and multiline fragments, including f-strings and lexical decoys; validate original diagnostic spans                | SCOPE-2, SCOPE-4, SCOPE-5, LEX-1; `tests/test_contract_scope.py` and task 1.2.1 fixtures                                              | Arbitrary third-party traceback formatting          |
| Data/source separation | Vary input with pokie/Python-looking strings and confirm compiler artefacts are unchanged                                           | INPUT-1 to INPUT-10; `tests/test_contract_input.py` and corpus cases                                                                  | Programs intentionally executing input themselves   |

Table 2: Named invariants, evidence methods, and limits.

Generators use bounded valid IR and independent source fixtures, with shrinking
that retains lifecycle order and pattern binding validity. Retain minimized
counterexamples. Small generated ASTs need compilation as well as parsing.
Sampling is not a proof of all Python behaviour; no formal theorem-prover
commitment is made for the initial scope.

Integration coverage includes inline/file programs, standard input/named files,
default/custom separators, ASCII/Unicode, direct/case actions,
successful/rejected/throwing adapters, and imports. Use pairwise coverage for
the broad CLI matrix, plus mandatory higher-order cases: nested-loop `next` with
`finally`; rejected adapter then guarded fallback; named optional capture then
mapping case; Unicode field expression in an f-string error; input failure
after output; and native-extension import from a wheel. Pairwise coverage alone
does not cover those semantic risks.

Performance probes compare equivalent pokie, Python, and awk programs on
declared input sizes, record lengths, match rates, and accumulation modes.
Report throughput and peak memory separately. Without accumulating user state,
reader/runtime retention must depend on the current record and fixed program
state, not record count. No speed target exists yet; profile before selecting a
native optimization or advertising a speed advantage.

## 11. Deferred scope and open decisions

| Candidate                                                                           | Evidence required before promotion                                                                                    |
| ----------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------- |
| Range predicates                                                                    | Inclusive start/end behaviour and same-record transition corpus                                                       |
| CSV/structured iterators                                                            | Single-owner input contract and concrete user jobs; Q3 v1 defers expansion to 6.1.1                                   |
| Mutable fields or record rewriting                                                  | Resplitting, `NF`, `$0`, and downstream rule consistency contract                                                     |
| `uuid`, `isodate`, `ip4addr`/`ipv4addr`, `base64`, `ninumber`, `scinot`, and `isbn` | Needed representation, strictness, canonical names, rejection rules, and demand                                       |
| `rot13` and transformation patterns                                                 | Explicit treatment of unconditional matches and reachability                                                          |
| `&`, negation, and richer pattern composition                                       | Compatible binding and evaluation-order algebra                                                                       |
| Lifecycle-spanning cleanup block                                                    | Settled resource-ownership semantics and a corpus job needing cleanup on both normal and failing exit                 |
| `exit STATUS`                                                                       | A corpus job needing a status distinct from 0 before `end:` can run, and agreement with the FINAL-4 `sys.exit` recipe |
| Automatic parallelization                                                           | Effect/ordering model and workloads where benefit exceeds restrictions                                                |
| Rust reader, regex acceleration, or embedded CPython                                | Profiles, semantic equivalence checks, and distribution-cost evidence                                                 |
| `pokie nibble`                                                                      | Dependency isolation and reproducibility need unmet by Python tools                                                   |

Table 3: Deferred candidates and promotion gates.

Terms-of-reference Q2, Q4, Q6, and Q7 remain the principal open decisions:
compatibility and distribution, extension registration, the wider validator
catalogue, and success thresholds. Q5 is ratified by ADR 0002, and Q3's v1
contract is ratified by ADR 0005 with its expansion deferred to task 6.1.1.
`docs/roadmap.md` makes those gates explicit. Decision owners, evidence
deadlines, and corpus evidence are recorded in the
[decision register](decision-register.md).

## References

All external technical sources below were accessed on 2026-10-09. The
user-supplied transcript is cited in `docs/terms-of-reference.md`.

[^1]: [PAWK primary repository](https://github.com/alecthomas/pawk).
[^2]: [pyawk primary repository](https://github.com/RussellLuo/pyawk).
[^3]: [Python 3.14 AST documentation](https://docs.python.org/3.14/library/ast.html).
[^4]: [RustPython primary repository](https://github.com/RustPython/RustPython).
[^5]: [Python tokenizer contract](https://docs.python.org/3.14/library/tokenize.html).
[^6]: [Python regex match objects](https://docs.python.org/3.14/library/re.html#match-objects).
[^7]: [Python structural matching](https://docs.python.org/3.14/reference/compound_stmts.html#the-match-statement).
[^8]: [Python numeric constructors](https://docs.python.org/3.14/library/functions.html#int).
