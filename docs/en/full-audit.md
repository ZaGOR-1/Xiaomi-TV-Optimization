# Full audit and report comparison

[Home](../../README.md) · [English](../en/full-audit.md) · [Українська](../uk/full-audit.md)

## Install and run

Install Python 3.10+ and [Android SDK Platform-Tools](https://developer.android.com/tools/releases/platform-tools). Put ADB on PATH. Connect the television over a trusted link and select the ready serial shown by `adb devices -l`. See [ADB setup](adb-setup.md) for pairing and vendor TCP ADB. Use PowerShell 7 on Windows 11.

~~~powershell
$TV = Read-Host 'TV serial'
py -3 scripts/tv_toolkit.py full-audit --serial $TV --samples 5 --interval 6 --network
~~~

~~~bash
read -r TV_SERIAL
python3 scripts/tv_toolkit.py full-audit --serial "$TV_SERIAL" --samples 5 --interval 6 --network
~~~

Use 1–20 CPU windows and a 0.25–15 second interval. The per-command ADB timeout defaults to 15 seconds and accepts 10–20 seconds with `--timeout`. Ctrl+C exits 130. A changed transport or unknown device family stops the audit. Reference package policy is marked unverified for different firmware or SDK on the same device family.

JSON is written by default in `$env:LOCALAPPDATA\.xiaomi-tv-audits` on Windows and `~/.xiaomi-tv-audits` on Linux. Add `--show-saved-path` to print the absolute path locally after saving. In PowerShell, `Get-ChildItem (Join-Path $env:LOCALAPPDATA '.xiaomi-tv-audits')` lists saved reports. In Bash, `ls -l ~/.xiaomi-tv-audits` does the same. `--format markdown` produces a reading copy, and `--stdout` sends the report to the terminal without creating a file. Use `--output` with a new file in a private directory on a volume that supports hard links. Windows checks the ACL for the current user, SYSTEM and Administrators. On Linux the current user must own the private parent. Reports preserve existing files.

## Compare and migrate

Comparison inputs are untrusted. The tool matches package identifiers internally, then displays repository-published package IDs or opaque `package-N` labels local to one comparison. Labels can change between comparisons. Imported provenance, summaries and existing differences do not control output. The current protected-package result is recomputed using the repository registry and inventory evidence. A partial inventory leaves compliance UNKNOWN unless it contains adverse or contradictory evidence. A fresh TV audit keeps its own live policy result when a baseline is attached.

~~~powershell
py -3 scripts/tv_toolkit.py compare-baseline .\devices\mitv-moor2\reference-2026-12-14.json .\devices\mitv-moor2\reference-2026-12-26.json --format markdown --stdout
~~~

~~~bash
python3 scripts/tv_toolkit.py compare-baseline previous.json current.json --stdout
~~~

Compare two JSON audits offline or supply `--baseline previous.json` during collection. The package summary shows added, removed, unchanged and modified counts, plus shared entries whose available fields cannot establish equality. Effective state, exact override and version each have separate counts. Partial historical inventories compare common known entries and leave added and removed counts unknown. HOME, firmware and each animation state explicitly show unchanged, changed or not compared. A version increase with unchanged effective and exact state is recorded as an observed update. Downgrades and policy drift need review.

Keep v0.2.0 snapshots and journals for [recovery](backup-restore.md). Capture a new audit to begin report comparison. The existing inventory, profiles, snapshot and verification commands remain available. Applied change and rollback require Linux, with the existing lock, transport and journal durability. Windows supports inspection, dry runs and local snapshots using exclusive file publication.

## Interpret diagnostics

The comparison displays before, after and delta for numerical observations, with units. It records the sample count, interval, uptime and the available HOME and media-session context. Differing or missing conditions limit comparison. Even when recorded conditions match, the values remain observational. Status counts in a comparison describe comparison results. They do not rate device health.

CPU busy excludes idle and I/O wait. I/O wait is summarized separately. Load average includes uninterruptible tasks, which can be numerous on this firmware. The process and thread counts use zero virtual size and bracketed names as a heuristic for kernel-like tasks. Do not terminate them. CPU frequency is a point sample from CPU0. Use available RAM, scoped PSS and ZRAM logical, compressed and physical memory separately. Logs provide bounded counts. An empty crash buffer describes the inspected sample. A missing or restricted metric appears with its own status. Use [performance methodology](performance.md) to design a controlled comparison. A blank crash dump counts as empty only if recognized buffer metadata confirms zero usage. Missing or nonzero usage leaves a blank dump unverified.

Run the [functional checklist](package-audit.md) at the television. Copy the [status-only acceptance template](../../examples/acceptance.example.json) to a private location. Record PASS, FAIL or NOT TESTED and pass `--acceptance PATH`. Missing keys default to NOT TESTED. The sample template starts with every function NOT TESTED.

## Network audit

~~~bash
python3 scripts/tv_toolkit.py full-audit --serial "$TV_SERIAL" --network \
  --resolver 192.0.2.1 --upstream 192.0.2.53 --allow-domain youtube.com \
  --block-domain ua.tv.global.mi.com
~~~

`--network` reads Android Private DNS and the routing tables. Optional `--ipv4-target` and `--ipv6-target` send bounded ICMP probes to literal owner-approved addresses. A route indicates configuration and a confirmed reply indicates reachability to that target.

DNS uses A and AAAA over UDP and TCP from the host. Controls appear in input order as `allow_1` or `block_1`, with separate query type and transport columns. The report distinguishes the observed response from filtering attribution. NXDOMAIN without corroborating evidence leaves attribution unknown. An AAAA answer and an Android route describe different observations. End-to-end IPv6 requires an Android-originated test to a reachable target.

Add `--openwrt trusted-router` for an existing SSH alias with a verified host key and noninteractive authentication. The optional `--openwrt-list /absolute/path` checks list metadata and suffix rules. `--openwrt-cache /absolute/path.gz` checks gzip integrity. Rules, configured providers and resolver responses are reported separately. Live OpenWrt SSH acceptance is NOT TESTED. See the [network guide](network-security.md).

## JSON schema v1

The schema-v1 hardening adds optional `measurement_context`, DNS origin and attribution fields, and comparison rows with `outcome`, `assessment` and numeric `delta` where applicable. Older schema-v1 TV audits still work. The Markdown view summarizes repetitive missing fields and package counts. JSON retains individual details. The absolute save path is a local CLI message only.

TV audits contain integer `schema_version`, `kind: "tv-audit"`, `captured_at`, `toolkit_version`, `provenance` and `checks`. Live times are UTC ISO 8601. Historical references may have day precision, as documented in provenance. Each check has `status`, `source`, `data` and `reason`. Null represents an unavailable or inapplicable value. Package inventory data has `counts` and full `items` or partial `known_items`. Entries carry `effective`, `override` and numeric `version_code` when available. Audit envelopes can also contain `summary`, `functional_acceptance`, `limitations`, `recommended_actions` and `differences`. Offline comparisons emit `kind: "baseline-comparison"` with both source timestamps. They accept TV audits as inputs.

PASS indicates a successful observation or passed assertion. WARN indicates reviewable drift or partial evidence. FAIL identifies a confirmed failed assertion. UNKNOWN signals ambiguous data. UNAVAILABLE identifies missing measurements, permission failures, unsupported commands or timeout as applicable. NOT TESTED identifies an omitted probe or exercise. Exit 1 can represent a written report containing a confirmed failure or a fatal CLI error. Read the CLI message and report status.

Reports contain structured data. Review installed package IDs before sharing. Raw command output, log text, addresses, serials, host aliases, resolver names, account details and connection histories stay private. Use trusted reports as comparison inputs and keep legacy diagnostic output private. See [privacy](privacy.md) and [troubleshooting](troubleshooting.md).
