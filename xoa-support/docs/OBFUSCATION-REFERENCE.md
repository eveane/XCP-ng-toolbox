# Obfuscation reference — `@vates/obfuscate` rules (repo-wide)

This document is the **single reference for the upstream obfuscation rules**
used by every project in this repository whenever it handles data that may
leave an XOA / pool (support bundles, bugtool archives, exports, logs shared
with support). It records the rules of the upstream package
[`@vates/obfuscate`](https://github.com/vatesfr/xen-orchestra/tree/master/%40vates/obfuscate)
and of the support-bundle work in
[PR vatesfr/xen-orchestra#10737](https://github.com/vatesfr/xen-orchestra/pull/10737)
("build a securized copy of a user XO for remote debug and exploration", which
adds `POST /rest/v0/xoa/support-bundle` and `findLeaks()`).

**License / integration rule:** `@vates/obfuscate` is ISC-licensed. Per this
repository's rule precedence (xen-orchestra → XCP-ng-toolbox → sosreport) we
**reference these rules, we never copy its code** — see
[xoa-support/AGENTS.md](../AGENTS.md) and
[DEPENDENCY-SECURITY.md](DEPENDENCY-SECURITY.md).

## 1. Sensitive key names

Two tiers exist upstream; use the **export** tier for anything leaving the
system:

| tier | used by | key matching |
|---|---|---|
| `SENSITIVE_PARAMS` | `replace()`, `obfuscate()`, `merge()` (UI round-trips, values merged back) | exact `token`, `passphrase`, regex `/password/i`, exact `encryptionKey` |
| `EXPORT_SENSITIVE_PARAMS` | `redact()` (support dumps, audit records — never merged back) | regex `/api[-_]?key/i`, exact `encryptionKey`, exact `privateKey`, exact `pw_hash`, regex `/passphrase/i`, `/password/i`, `/secret/i`, `/token/i` |

Matching is **case-insensitive** for the regexes (so `apikey`, `api_key`,
`API-Key` are all caught). Keys are kept; only the values are replaced, so the
structure of the exported data stays usable.

## 2. URL and credential redaction (`redactUrls`, `redactUrlPath`)

- **SMB URLs** (backup repositories): credentials are everything up to the
  last `@` before the path — `smb://user:p@ss@host\share` → `smb://<redacted>@host\share`.
- **Other URLs** anywhere in a string (e.g. error messages): userinfo ends at
  the first `@` — `scheme://user:pass@host` → `scheme://<redacted>@host`.
- **Sensitive query parameters**: `encryptionKey`, `passphrase`, `token`
  and any `*password*` parameter have their value replaced
  (`?encryptionKey=foo` → `?encryptionKey=<redacted>`).
- **URL paths**: an authentication-token id *is* the token —
  `/rest/v0/users/me/authentication_tokens/<token>` → `.../authentication_tokens/<redacted>`.

## 3. Leak verification (`findLeaks`, from PR #10737)

`findLeaks(value, secrets)` walks an object and returns the **paths** of every
key and string value still containing one of the known secrets — the check
that no secret remains after `redact()`, even copied into an error message.
Empty secrets are ignored (they would match everything). Minimum checked
secret length upstream: 6 characters (shorter values like `true` or `1234`
would match unrelated data).

## 4. How this maps to this repository

- `xoa-support` keeps its own single source of truth in
  `src/xoa_support/secret_patterns.py`, which **covers and extends** the
  upstream tiers above (XAPI `password`/`secret` values, JWTs, PEM blocks,
  redis URIs, long hex/base64 key blobs, …). When extending, align new patterns
  with the upstream lists so bundles stay compatible with the upstream
  `POST /rest/v0/xoa/support-bundle` export and its `virtual-support-twin`
  loader (PR #10737).
- All other projects in this repo (bugtool-collector, xcp-bundle-analyzer,
  xcpng-release-id, root scripts) that redact or share host/XO data must
  follow the same **export tier** key list and URL rules above.

## References

- Package: <https://github.com/vatesfr/xen-orchestra/tree/master/%40vates/obfuscate>
- Support-bundle export + `findLeaks`: <https://github.com/vatesfr/xen-orchestra/pull/10737>
- Local implementation: `src/xoa_support/secret_patterns.py` · [SCRUBBING.md](SCRUBBING.md)
