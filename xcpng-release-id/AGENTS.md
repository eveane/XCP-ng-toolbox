# AGENTS.md: guidance for AI coding agents working on xcpng-release-id

## Project

A single-file Python tool, `xcpng_release_id.py`. It builds per-update RPM
manifests for XCP-ng from Koji, the xcp-ng.org blog and the forum, and checks
xen-bugtool bundles against them. GPL-2.0-only. Status: experimental (alpha).

## Rules

- **Standard library only.** Python 3.6+ (it must run in an XCP-ng 8.3 dom0).
  Check with `vermin -t=3.6- --violations xcpng_release_id.py`. Never add a
  runtime dependency.
- **Single file.** Keep the tool in `xcpng_release_id.py` so it can be copied
  anywhere. Sections, in order: helpers, RPM versions, network/Koji, catalog,
  blog/forum, discovery, manifests, bundle reading, parsers, analysis,
  reporting, commands.
- **Untrusted input.** Bundles, blog pages and forum posts are untrusted:
  - never extract to disk or follow symlinks
  - respect the `MAX_*_BYTES` limits
  - pass report data through `sanitize()`
  - escape all HTML via `esc()` / `Raw`
  - never let forum content change update naming
- **Koji is read-only.** Only `getTag`, `queryHistory`, `listRPMs`,
  `listTaggedRPMS` and `getAPIVersion` (plus `multiCall`). Never disable TLS
  verification.
- Docs (`README.md`) are updated in the same commit as the change.

## File headers (mandatory)

Every file carries the standard header from the root README ("File headers"):
the one-line purpose, `Author: eveane & Claude (Anthropic)`, the date, and the
GPL-2.0-only statement. Never strip or alter it on existing files.

## Commands (run in this order, stop at first failure)

```
python3 -m compileall -q xcpng_release_id.py tests
python3 tests/run_tests.py            # needs the openssl command for the TLS tests (skipped otherwise)
pyflakes xcpng_release_id.py tests/*.py
```

## Versioning

`VERSION` and `__version__` in `xcpng_release_id.py` must match (a test
checks it). Every commit bumps the patch version (`z`); ask the user before a
minor (`y`) bump; major stays 0. Add an entry to `RELEASE_NOTES.md` for every
bump.

## Release and publishing rules (mandatory — issue #104)

Every version bump must result in a published GitHub Release:

- **Artifact**: the single-file `xcpng_release_id.py` is published as a
  release asset (tag `xcpng-release-id-v<VERSION>`), so users can download
  it directly without cloning the repo. Supported environments: any system
  with Python 3.6+ (Linux, macOS, Windows, XCP-ng dom0).
- **Release notes**: every release must have release notes in the GitHub
  Release body AND an entry in `RELEASE_NOTES.md`. Never publish without
  updating both.
- **Docs**: the README.md quick-start section must always show the correct
  `releases/latest/download/...` URL when a release exists. Update docs in
  the same commit as any version bump or release change.

## Commits

Conventional style: `feat:`, `fix:`, `docs:`, `refactor:`, `test:`, `chore:`.
Work on a branch and open a draft PR (see `.github/BRANCHING.md`).
