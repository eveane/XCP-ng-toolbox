# Collection of scripts and tools for XCP-ng
Thesee tools have been developped do address adhoc situation i have encountered. 
They mey not apply to generic situation, and haven't been tested outside the specific situation i have encountered.

yet they may help others or actually apply in wider situation.

please use them with a pinch of slat and after careful review.

## Versioning

All projects in this repository follow `x.y.z` (major.minor.patch):

- **patch (`z`)** — every patch/commit bumps `z`.
- **minor (`y`)** — every feature or addition; a minor bump requires explicit
  confirmation before it is applied.
- **major (`x`)** — stays static at 0 until we have a first release-ready
  version.

See `xcp-bundle-analyzer/RELEASE_NOTES.md` for the per-version history of the
analyzer.

## Release and publishing rules (mandatory — issue #104)

Every project in this repository must publish binaries/artifacts as GitHub
Releases on every version bump, for every supported OS/environment:

1. **Publish binaries for each release on each supported OS/environment.**
   Each project's release workflow (or manual `gh release create`) must
   attach the installable artifact(s) for every platform the tool supports.
   See each project's `AGENTS.md` / `README.md` for its platform matrix.
2. **Ensure release notes are updated.** Every release must have notes in
   the GitHub Release body AND an entry in the project's `RELEASE_NOTES.md`.
   Never publish a release without updating both.
3. **Keep docs current with install/download paths.** Each project's README
   must always show the correct `releases/latest/download/...` URLs and
   install commands. Update docs in the same commit as any change to the
   release workflow, version, or supported platforms.

## File headers (mandatory)

Every script and core source file (`.sh`, `.py`, `.rs`, and Debian maintainer
scripts such as `packaging/postinst`/`prerm`) must start with the standard
open-source header: 4 comment lines placed after the shebang (`#` for
shell/Python, `//` for Rust; the shebang stays on line 1):

    # <file-name> - <one-line purpose>
    # Author: eveane & Vibe Mistral
    # Date: <YYYY-MM-DD, date of the change>
    # Open source: <license statement>

The license statement matches the subproject:

- `xoa-support/**`: `Open source: GPL-2.0-only: free software under the GNU General Public License v2, as-is without warranty; see xoa-support/LICENSE`
- `xcp-bundle-analyzer/**`: `Open source: LGPL-2.1: free software under the GNU Lesser General Public License v2.1, as-is without warranty; see xcp-bundle-analyzer/Cargo.toml`
- scripts at the repository root: `Open source: free to use, modify and share, as-is without warranty; see the repository README`

Agents: add this header to every new script/core file and keep it intact when
editing existing ones; never change an existing header's author line.

## Bond Create

script to create bond. 
incomplete.

## Bugtool collector

`bugtool_collector.sh` collects the `xen-bugtool` archive of every host of an
XCP-ng pool over SSH and packs them into one archive named
`<pool name or master IP>-<UTC date-time>.tar.gz`.

Usage:

```
./bugtool_collector.sh [-j N] [pool_master_ip]    # -j N: max hosts in parallel (default 3, 0 = all at once)
```

`pool_master_ip` is optional: when omitted, the pools registered in the local
XO database are listed (`xo-server-db ls server`) — a single pool is collected
directly, several pools are listed for interactive selection, and the SSH
password is read from the chosen XO server entry.

It checks its OS package dependencies itself and installs the missing ones
automatically: `dpkg -s` / `apt-get` on Debian-based hosts (the XOA), `rpm -q`
/ `dnf`/`yum` on XCP-ng hosts. Only `openssh-client`/`tar` are real
dependencies; without `sshpass` the script uses OpenSSH `SSH_ASKPASS`.

### Install on the XOA (Debian package)

A self-contained `.deb` is published as a GitHub Release
(`bugtool-collector-v<VERSION>`) on every merge to `main` that changes
`bugtool-collector/` — same pattern as `xoa-support` — together with an
**airgap bundle** (`bugtool-collector_*_airgap.tar.gz`: the package + all
dependency `.deb`s + an offline `install.sh`) for customers without internet
access:

```
wget https://github.com/eveane/XCP-ng-toolbox/releases/latest/download/bugtool-collector_*_all.deb
sudo dpkg -i bugtool-collector_*_all.deb     # installs /usr/bin/bugtool-collector
sudo bugtool-collector -j 3                  # pool auto-detected from the XO DB
# airgapped XOA:  tar -xzf bugtool-collector_*_airgap.tar.gz && cd airgap && sudo ./install.sh
```

See [bugtool-collector/README.md](bugtool-collector/README.md) for details.

## v2v vm disk progress

### How to Use

Save the script as vm_disk_progress.sh.
Make it executable:

`chmod +x vm_disk_progress.sh`

Run it with the VM name:

`sudo ./vm_disk_progress.sh myVm`


### Expected Output
For your logs, the output will now look like this:

```
disk associated :
  myVm/myVm-000001.vmdk
  Log path: /tmp/xo-serverN4Xjyc
  Total blocks to transfer: 214726344703
  Latest offset: 212766752768
  Progress: 99.09%
---
  myVm/myVm1_1-000001.vmdk
  Log path: /tmp/xo-serverTT2vuI
  Total blocks to transfer: 3089733255167
  Latest offset: 3295888539648
  Progress: 100.00%
---
  myVm/myVm1_2-000001.vmdk
  Log path: /tmp/xo-serverpojgvB
  Total blocks to transfer: 536083890175
  Latest offset: 535898882048
  Progress: 99.97%
---
```









## xcp-bundle-analyzer

Rust CLI to analyze status-report bundles generated by xen-bugtool (XCP-ng / XenServer).
Parses the bundle (tar/tar.gz/tar.bz2/zip), makes xapi-db.xml usable (hosts, SRs, VDIs,
VMs, VIFs, PIFs, PBDs, dom0 config) and outputs text, JSON or a self-contained HTML
dashboard. Supports a consolidated pool view when several bundles are given.
See `xcp-bundle-analyzer/README.md`.

### Install xcp-bundle-analyzer (prebuilt binaries)

Pre-compiled binaries for Linux (tar.gz / .deb / .rpm), Windows (.zip) and macOS
(tar.gz) are published as a GitHub Release (`xcp-bundle-analyzer-v<VERSION>`)
on every merge to `main` that changes `xcp-bundle-analyzer/`:

```
wget https://github.com/eveane/XCP-ng-toolbox/releases/latest/download/xcp-bundle-analyzer_*_amd64.deb
sudo dpkg -i xcp-bundle-analyzer_*_amd64.deb     # installs /usr/bin/xcp-bundle-analyzer
xcp-bundle-analyzer analyze XenServer-host1-20260616.tar.bz2
```

## xcpng-release-id

A Python tool (standard library only, GPL-2.0-only, **experimental**). It does
two things:
- builds one RPM manifest per XCP-ng update (`8.3-Nov-26-U5.txt`, ...) from the
  Koji tagging history, with each update named after its xcp-ng.org blog post
  and cross-checked against the forum's update announcements
- tells which update a host is at from a xen-bugtool bundle (`rpm-qa.out`,
  `xapi-db.xml`, yum repos), and flags partial updates, testing or unofficial
  builds, pending reboots and mixed pools.

Output is text, JSON or a self-contained HTML report.

```
cd xcpng-release-id
./xcpng_release_id.py fetch-ca                # once: trust the Koji hub's CA
./xcpng_release_id.py sync --version 8.3      # build / refresh the per-update manifests
./xcpng_release_id.py check bug-report-*.tar.bz2 -o report.html
```

See [xcpng-release-id/README.md](xcpng-release-id/README.md).

## xoa-support

GPL-2.0-only toolkit to collect, scrub, optionally anonymise and inspect support
bundles from a Xen Orchestra Appliance (XOA), for airgapped troubleshooting.
Includes a sos report plugin (`sos report -o xoa`), a no-dependency standalone
collector, a strict scrubber/anonymiser (`xoa_scrub.py`) and a bundle inspector
(text/JSON). See `xoa-support/README.md` and `xoa-support/docs/`.

All projects in this repo that redact or share host/XO data follow the upstream
`@vates/obfuscate` rules referenced repo-wide in
[xoa-support/docs/OBFUSCATION-REFERENCE.md](xoa-support/docs/OBFUSCATION-REFERENCE.md)
(see also [xen-orchestra PR #10737](https://github.com/vatesfr/xen-orchestra/pull/10737),
securized XOA support-bundle export).
