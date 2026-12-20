# Architectural decision record (ADR) 0005: Give the record reader sole ownership of input

## Status

Accepted (2026-12-11): one driver-owned reader owns input operands and standard
input, records split on U+000A with incremental strict decoding, fields and
per-file names are read-only, and mutable or library-owned input remains
deferred. The project owner accepted the plan and every recommended decision on
2026-12-11 at
<https://github.com/leynos/pokie/pull/39#issuecomment-7637824732>; the contract
register records that acceptance.

## Date

2026-12-20.

## Context and problem statement

Pokie programs process sequential line-oriented input. Users also import Python
libraries, some of which read `sys.stdin` or open structured files themselves.
Without a single owner, user code and child processes can consume records
behind the driver's back, and text-mode decoding can fail ahead of
already-valid records. Fields must stay independent of regex matches, and
per-file state such as headers must be visible to rules (OBS-01, OBS-02,
OBS-07, and OBS-12).

## Decision drivers

- Predictable sequential delivery of records and clear failure locations
  (terms-of-reference G1 and G5).
- Library reuse without silently competing for standard input
  (terms-of-reference G4).
- Distinguish record text, fields, and captures without mutable aliasing.
- Keep the first-release contract narrow enough to implement and test, while
  leaving structured input expandable under Q3 later.

## Options considered

### Standard-input ownership

- **Shared stream:** the driver and user code share `sys.stdin`. A
  `sys.stdin.readline()` in `start:` can steal buffered input and leave zero
  records (CX-08), and a child process inherits descriptor 0 and consumes
  records (CX-23). Rejected.
- **Guard only:** replace `sys.stdin` with a raising guard but leave descriptor
  0 attached to input. Direct Python reads fail clearly, but subprocesses that
  inherit descriptor 0 still consume records. Rejected.
- **Descriptor redirection with a guard:** duplicate descriptor 0 for the
  driver, point descriptor 0 at the null device, and replace `sys.stdin` with a
  raising guard. Child processes see end-of-file instead of records, and direct
  library reads fail visibly. Chosen (INPUT-5).
- **Injected reader object:** expose a driver-owned reader object to actions.
  This adds a public object and does not stop libraries from using `sys.stdin`
  or descriptor 0. Deferred to the structured-reader discussion under 6.1.1.

### Field access

- **`FIELDS`:** a read-only tuple of the current record's fields, alongside
  `$n` field references. It supports iteration and helper arguments without
  exposing a mutable view. Chosen (INPUT-10).
- **`$(expr)`:** computed field indexes in expression positions. This adds
  lexical interactions and syntax without a corpus need, and `FIELDS[index]`
  already expresses dynamic lookup. Not adopted (INPUT-10).
- **Deferral:** keep only `$n` and defer all field collections. Rejected
  because the corpus needs a stable read-only collection for record-scoped
  access; `FIELDS` is the narrowed choice.

## Decision outcome / proposed direction

- **INPUT-1:** One driver-owned reader consumes input operands; fields, `$0`,
  `NF`, `NR`, `FNR`, `FILENAME`, and `FIELDS` are read-only; mutable fields,
  quoted CSV, and library-owned input are deferred to 6.1.1.
- **INPUT-2:** After decoding, records split on U+000A only; a CR before LF or
  at EOF is removed; other separators are content; a final unterminated line is
  a record; an empty operand has none.
- **INPUT-3:** Each operand is decoded by a stateful incremental decoder in
  strict mode; complete records before a decode error are delivered; the
  failure names operand, line, and `NR + 1`; `utf-8` keeps a BOM and
  `utf-8-sig` strips it.
- **INPUT-4:** Operands open lazily in order when the previous is exhausted; a
  missing or unreadable operand is an input failure when reached, after earlier
  output, without `end:`.
- **INPUT-5:** When standard input is an input source, the reader duplicates
  descriptor 0 and points descriptor 0 at the null device, and replaces
  `sys.stdin` with a raising guard; otherwise both are untouched.
- **INPUT-6:** A program with no rules and no `end:` block reads no input;
  operands given to it are a usage error (status 2).
- **INPUT-7:** `FS` may be assigned in the preamble or `start:` and freezes
  before the first operand opens; the default splits on `str.split()`
  whitespace; an empty record with a literal `FS` has `NF` 0.
- **INPUT-8:** `NR` is readable everywhere (0 in preamble and `start:`, total
  delivered in `end:`); `$0`, `$n`, `NF`, `FNR`, `FILENAME`, `FIELDS`, and
  `MATCH` are record-scoped and valid only in rule predicates, guards, and
  actions.
- **INPUT-9:** Pokie `exit` stops reading and closes every driver-owned
  operand before `end:` runs.
- **INPUT-10:** `FIELDS` is a read-only tuple of the current record's fields;
  `FNR` and `FILENAME` are exposed read-only; `$(expr)` syntax is not adopted.

The exact decoding, splitting, and failure rules are in
[the technical design](../pokie-design.md) §4.1 and
[the canonical contracts](../design-contracts.md).

## Goals and non-goals

- Goals: single-owner input, complete records before a later decode failure,
  safe standard-input redirection, and explicit per-file names.
- Non-goals: `getline` look-ahead, multiple output files, mutable fields,
  record rewriting, and quoted CSV or library-owned structured readers in the
  first release. `getline` would let a program consume input independently of
  the reader, and multiple output files are ordinary Python I/O concerns.

### Q3 v1 scope and 6.1.1 deferral

The 1.1.2 decision ratifies the v1 baseline of read-only fields and one reader
for task 2.1.3. The Q3 expansion decision in task 6.1.1 is deferred and does
not gate 2.1.3: it may revisit mutable fields, quoting, or a structured reader
that replaces the driver rather than competing with it. OBS-07 records the
literal-separator misreading of quoted CSV, and OBS-12 records the
per-file-header need that motivates exposing `FNR`; neither expands the v1
reader automatically.

## Known risks and limitations

- Redirecting descriptor 0 changes what child processes see; programs that
  intentionally run commands reading standard input need an explicit file or
  descriptor, and direct `sys.stdin` reads fail rather than silently stealing
  records.
- The null-device redirection assumes a POSIX-style host with `/dev/null`;
  wider platform support depends on the Q2 distribution decision.
- Incremental decoding preserves earlier output on a later decode failure, so
  consumers of a failed run must not treat partial output as a complete
  aggregate unless they check the exit status.
- `FS` freezing before input prevents per-record separator changes; this
  narrowing is intentional.
- Quoted CSV and library-owned readers remain unsupported until 6.1.1.

## Architectural rationale

Giving the reader sole ownership keeps record order, numbering, and failure
reporting in one place, while descriptor redirection makes that ownership hold
across Python code and child processes. Read-only fields and the narrower
`FIELDS` choice preserve separation between record text, fields, and regex
captures. Deferring structured input keeps the v1 contract implementable and
leaves a named, evidence-backed path for expansion.

## References

- [Decision register](../decision-register.md) and
  [contract register](../../tests/contract_ratification/register.toml).
- [Technical design](../pokie-design.md) §§3.1 and 4.1.
- [ADR 0002](adr-0002-preserve-one-program-scope-and-ordered-lifecycle.md).
