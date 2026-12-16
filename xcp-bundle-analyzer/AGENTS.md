# AGENTS.md — Guidance for AI coding agents

## Project

Rust CLI that analyzes XCP-ng / XenServer bugtool status-report bundles.
Binary: `xcp-bundle-analyzer`.

## Architecture (respect these boundaries)

- `main.rs` — CLI parsing (clap), command dispatch. No business logic.
- `bundle.rs` — Input abstraction (tar / tar.gz / tar.bz2 / zip / directory /
  bare `xapi-db.xml`). No parsing of bundle content.
- `xapidb.rs` — `xapi-db.xml` → typed tables + xapi value decoding
  (`OpaqueRef:` refs, OCaml sets/maps, Xml_spaces whitespace protection).
- `inventory.rs` — `xensource-inventory` parsing.
- `logs.rs` — `xensource.log` / `SMlog` line parsing into structured events
  (syslog + ISO + xapi-compact timestamps, year inference; SMlog JSON-RPC
  lines). `collect_source_logs` reads log entries through `bundle::Source`.
  Used by the `migrate` subcommand.
- `report/` — Domain model. `types.rs` (serde structs = JSON contract, see
  `docs/SPEC.md`), `build.rs` (XapiDb → BundleReport), `anomalies.rs`,
  `consolidate.rs` (pool view), `migration.rs` (live-migration report:
  correlates task rows + log events + SMlog calls per VM uuid across bundles,
  classifies succeeded/incomplete/failed, computes timing + estimated
  downtime), `util.rs`.
- `render/` — Output only: `text.rs`, `json.rs`, `html.rs`, `anomalies.rs`,
  `vm_display.rs`, `vdi_tree.rs`, `migration.rs` (text rendering of the
  migration report), `util.rs`. Never parses input.

Data flows one way: `bundle` → `xapidb` / `logs` → `report` → `render`.
Rendering modules must not read files; parsing modules must not format output.

## Conventions

- Errors: `anyhow`, `bail!` / `with_context`, include the failing path in the message.
- Collections: `BTreeMap` everywhere (sorted, deterministic output is part of the UX).
- Doc comments (`///`) on every `pub` item; keep the xapi encoding notes referencing
  `db_xml.ml` / `xml_spaces.ml` — they document non-obvious behavior.
- No new dependencies without strong justification. Current deps are minimal.
- Do NOT hand-edit `tests/fixtures/`. Regenerate with:
  `python3 tests/build_fixtures.py`
- Sizes are stored in bytes (`u64`); display helpers (`gib`/`mib`) live in `render/util.rs` and `report/util.rs`.
- Every source file starts with the standard open-source header defined in
  the root README ("File headers"): one-line purpose, `Author: eveane &
  Vibe Mistral`, date, and the LGPL-2.1 license statement (`//` comments,
  above any `//!` docs). Add it to every new file; never strip or alter it
  on existing ones.

## Commands (run in this order, stop at first failure)

```
cargo check
cargo clippy -- -D warnings
cargo test            # all tests run; no #[ignore]d tests
cargo fmt --check     # do not reformat unrelated code
```

## Versioning

Semver-style `x.y.z` (`major.minor.patch`):
- every patch/commit → bump `z` in `Cargo.toml`
- feature or addition → ASK THE USER for confirmation that a minor bump
  (`y`) is needed before bumping
- major (`x`) stays STATIC at 0 until the first release-ready version
  (never bump it without an explicit user request)

Add an entry to `RELEASE_NOTES.md` for every version bump (new section at
the top for minor/major releases, extend the current entry for patches).

## Release and publishing rules (mandatory — issue #104)

Every version bump must result in a published GitHub Release with binaries
for **every supported platform**:

| Platform | Assets |
|---|---|
| Linux x86_64 | `.tar.gz`, `.deb`, `.rpm` |
| Linux arm64 | `.tar.gz`, `.deb`, `.rpm` |
| Windows x86_64 | `.zip` |
| macOS Intel (x86_64) | `.tar.gz` |
| macOS Apple Silicon (arm64) | `.tar.gz` |

- The `xcp-bundle-analyzer-release` workflow (`.github/workflows/xcp-bundle-analyzer-release.yml`)
  builds and publishes all platform assets automatically on every push to
  `main` that changes `xcp-bundle-analyzer/`, and on tag pushes matching
  `xcp-bundle-analyzer-v*`. It also supports `workflow_dispatch`.
- **Release notes**: every release must have release notes in the GitHub
  Release body AND an entry in `RELEASE_NOTES.md`. Never publish a release
  without updating both.
- **Docs**: the README.md install section must always show the correct
  download URLs (`releases/latest/download/...`) and install commands for
  every platform listed above. Update the README in the same commit as any
  change to the release workflow or supported platforms.
- The `xcp-bundle-analyzer-version-guard` workflow fails any PR that touches
  `xcp-bundle-analyzer/` without bumping the version — that bump is what
  triggers the release.

## Commits

Conventional style: `feat:`, `fix:`, `docs:`, `refactor:`, `test:`, `chore:`.

## Known issues

- none currently (the former /tmp/real-xapi-db.xml dependency was replaced by
  the committed synthetic fixture tests/fixtures/xapi-db-real-like.xml)
- HTML output supports only a single bundle per invocation.
