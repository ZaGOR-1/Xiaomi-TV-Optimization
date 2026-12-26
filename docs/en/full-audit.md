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

JSON is written by default in `$env:LOCALAPPDATA\.xiaomi-tv-audits` on Windows or `~/.xiaomi-tv-audits` on Linux. `--format markdown` produces a reading copy. Use `--stdout` for explicit console output or `--output` with a new path in an existing private directory on a volume supporting hard links. On Windows the folder ACL may allow your user, SYSTEM and Administrators. Linux requires a private parent directory. Saving preserves existing files.

## Compare and migrate

~~~powershell
py -3 scripts/tv_toolkit.py compare-baseline .\devices\mitv-moor2\reference-2026-12-14.json .\devices\mitv-moor2\reference-2026-12-26.json --format markdown --stdout
~~~

~~~bash
python3 scripts/tv_toolkit.py compare-baseline previous.json current.json --stdout
~~~

Compare two JSON audits offline or supply `--baseline previous.json` during collection. Complete inventories identify added and missing packages. Historical references compare known entries only. A version increase with unchanged effective and exact state is recorded as an observed update. Downgrades, state changes and protected-package failures need review. Compare like units and conditions, including uptime, active workload and sample interval. The device-family match does not establish that two reports came from the same physical unit.

Keep v0.2.0 snapshots and journals for [recovery](backup-restore.md). Capture a new audit to begin report comparison. The existing inventory, profiles, snapshot and verification commands remain available. Applied change and rollback require Linux, with the existing lock, transport and journal durability. Windows supports inspection, dry runs and local snapshots using exclusive file publication.

## Interpret diagnostics

CPU busy excludes idle and I/O wait. I/O wait is summarized separately. Load average includes uninterruptible tasks, which can be numerous on this firmware. The process and thread counts use zero virtual size and bracketed names as a heuristic for kernel-like tasks. Do not terminate them. CPU frequency is a point sample from CPU0. Use available RAM, scoped PSS and ZRAM logical, compressed and physical memory separately. Logs provide bounded counts. An empty crash buffer describes the inspected sample. A missing or restricted metric appears with its own status. Use [performance methodology](performance.md) to design a controlled comparison.

Run the [functional checklist](package-audit.md) at the television. For an owner-supplied record, pass `--acceptance acceptance.json` containing values such as `{"home":"PASS","chromecast":"NOT TESTED"}`. Allowed values are PASS, FAIL and NOT TESTED. The audit lists supported keys and defaults omitted functions to NOT TESTED.

## Network audit

~~~bash
python3 scripts/tv_toolkit.py full-audit --serial "$TV_SERIAL" --network \
  --resolver 192.0.2.1 --upstream 192.0.2.53 --allow-domain youtube.com \
  --block-domain ua.tv.global.mi.com
~~~

`--network` reads Android Private DNS and the routing tables. Optional `--ipv4-target` and `--ipv6-target` send bounded ICMP probes to literal owner-approved addresses. A route indicates configuration and a confirmed reply indicates reachability to that target.

DNS uses A and AAAA over UDP and TCP from the host. Use an authorized resolver and optional upstream resolver, with `--resolver-port` or `--upstream-port` if needed. Controls appear by input order, such as `allow_1` and `block_1`, without names or resolver addresses. Responses distinguish ADDRESS, NXDOMAIN, SERVFAIL, REFUSED, NOERROR with no address, timeouts, truncation and invalid responses. NXDOMAIN alone leaves the reason unknown.

Add `--openwrt trusted-router` for an existing SSH alias with a verified host key and noninteractive authentication. The optional `--openwrt-list /absolute/path` checks the supplied dnsmasq-format list for metadata and matching suffix rules. `--openwrt-cache /absolute/path.gz` checks gzip integrity. Router diagnostics cover board and service state, selected UCI DNS flags, provider configuration and `fw4 check`. Rule hints, a matching list line, resolver answers and empirical enforcement are separate evidence. To establish enforcement, verify the resolver loads that list, run approved tests from the TV VLAN and correlate firewall counters for each protocol and IP family. Optional comparison to a reachable DoH proxy listener tests its DNS answers. The audit does not prove the path used by every TV application. See [network methodology](network-security.md).

## JSON schema v1

TV audits contain integer `schema_version`, `kind: "tv-audit"`, `captured_at`, `toolkit_version`, `provenance` and `checks`. Live times are UTC ISO 8601. Historical references may have day precision, as documented in provenance. Each check has `status`, `source`, `data` and `reason`. Null represents an unavailable or inapplicable value. Package inventory data has `counts` and full `items` or partial `known_items`. Entries carry `effective`, `override` and numeric `version_code` when available. Audit envelopes can also contain `summary`, `functional_acceptance`, `limitations`, `recommended_actions` and `differences`. Offline comparisons emit `kind: "baseline-comparison"` with both source timestamps. They accept TV audits as inputs.

PASS indicates a successful observation or passed assertion. WARN indicates reviewable drift or partial evidence. FAIL identifies a confirmed failed assertion. UNKNOWN signals ambiguous data. UNAVAILABLE identifies missing measurements, permission failures, unsupported commands or timeout as applicable. NOT TESTED identifies an omitted probe or exercise. Exit 1 can represent a written report containing a confirmed failure or a fatal CLI error. Read the CLI message and report status.

Reports contain structured data. Review installed package IDs before sharing. Raw command output, log text, addresses, serials, host aliases, resolver names, account details and connection histories stay private. Use trusted reports as comparison inputs and keep legacy diagnostic output private. See [privacy](privacy.md) and [troubleshooting](troubleshooting.md).
