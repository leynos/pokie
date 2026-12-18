# Repository layout

This document describes the current checkout and the responsibilities of its
major paths. Compiler directories have not been created; proposed components
are defined in `docs/pokie-design.md` §7.

| Path                           | Responsibility and current status                                                                 |
| ------------------------------ | ------------------------------------------------------------------------------------------------- |
| `pokie/`                       | Generated package; exports `hello()` through the Python fallback. No interpreter or compiler yet. |
| `tests/`                       | Top-level scaffold, corpus, and tooling-contract tests.                                           |
| `tests/contract_ratification/` | Contract ratification register, verdict engine, host-evidence adapters, probes, and fixtures.     |
| `tests/job_corpus/`            | Domain types and policy, adapters, runner, and the representative job directories under `jobs/`.  |
| `tests/features/`              | Gherkin feature files for behavioural scenarios.                                                  |
| `tests/steps/`                 | Pytest-bdd step helpers for scenario state, policy, execution, and shell inspection.              |
| `tests/__snapshots__/`         | Syrupy snapshots for stable output boundaries.                                                    |
| `docs/`                        | Product scope, vocabulary, proposed design and contracts, roadmap, and operational guides.        |
| `docs/adrs/`                   | Architectural decision records, named `adr-nnnn-title-slug.md`.                                   |
| `.github/`                     | Generated CI workflows and local actions.                                                         |
| `.rules/`                      | Detailed development conventions referenced by `AGENTS.md`.                                       |
| `Makefile`                     | Local build, formatting, validation, test, and audit commands.                                    |
| `pyproject.toml`               | Current Python version, dependency groups, and quality-tool configuration.                        |
| `typos.local.toml`             | Project-specific spelling overlay; `typos.toml` is generated.                                     |
| `README.md`                    | Public entry point with honest readiness and a scaffold example.                                  |
| `LICENSE`                      | ISC licence terms.                                                                                |

Table 1: Current paths and ownership boundaries.

Keep tests in `tests/`, group future implementation by feature, and document
new runtime interfaces in the design/contracts and developer guide. Generated
environments, caches, builds, and diagram outputs are not authoritative
sources. The optional Rust import in the scaffold does not establish a Rust
compiler or extension implementation.
