# xcpng-release-id release notes

## 0.1.0 (2026-12-04): first version in XCP-ng-toolbox

Status: **experimental (alpha)**. This tool was developed as standalone
versions 1.0.0 to 1.5.1 before joining this repository. It is renumbered 0.1.0
to follow the repository's versioning policy (major stays 0 until a
release-ready version).

- `sync`: builds one RPM manifest per XCP-ng update (`8.3-Nov-26-U5.txt`, the
  full RPM list, plus a `.delta.txt`) from the Koji tagging history of
  `v8.3-base`/`v8.3-updates`.
  - Each Koji batch is named after the xcp-ng.org blog post that announced it:
    an update is the repo state when its post went out. This also covers
    embargoed security updates that have no forum post.
  - Unannounced pushes are labelled `-preN` (in the days before a post) or
    `-extraN` (after an update). A post with nothing new tagged shares the
    previous state.
  - The forum topic "XCP-ng 8.3 updates announcements and testing" is used as
    a cross-check only: which announced versions shipped, were superseded, or
    were never released.
  - The newest manifest is verified against Koji's own `listTaggedRPMS`.
- Koji access: the hub is `https://kojihub.xcp-ng.org/`, with probing of the
  usual hub paths and `~/.koji/config` support. `fetch-ca` saves the hub's
  private CA (trust on first use, fingerprints shown); `--cacert` and
  `--client-cert` are available.
- `check`: reads xen-bugtool bundles (tar/zip/directory/pool-wide zip/bare
  `rpm-qa.out`) and reports the update level (`Base release: XCP-ng 8.3.0`,
  `Update level: 8.3-Nov-26-U5`). It flags packages that are outdated or newer
  than the update, unofficial or testing builds, duplicates, a pending reboot
  or toolstack restart, mixed pools, and non-default or third-party repos.
- `list`, `show`, `diff`, `lookup`, `build`, `ping`.
- Export: `check`, `list` and `show` take `--format text|json|html` and
  `-o FILE`. The HTML is self-contained and escaped, with a CSP that blocks
  scripts.
- Security:
  - nothing is extracted to disk, and symlinks are not followed
  - size limits on network and bundle reads, and bounded gunzip
  - DTDs are refused in `xapi-db.xml`
  - control characters are stripped from output
  - the version string is validated
  - the forum cannot rename updates
- Python 3.6+, standard library only. 147 test checks (mock Koji hub, blog,
  forum, TLS with a private CA, synthetic bundles).
