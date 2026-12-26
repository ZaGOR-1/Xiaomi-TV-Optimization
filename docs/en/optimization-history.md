# Optimization history and evidence

[Project home](../../README.md) · [English](../en/optimization-history.md) · [Українська](../uk/optimization-history.md)

**Captured** refers to a recoverable measurement or snapshot. **Historical audit** refers to a recoverable report of a test or source inspection. **Owner-reported** means a claim provided for R01. **Unknown** means the underlying evidence is unavailable or insufficient. A historical state is scoped to the captured device and time.

| Evidence / date | Device and firmware | Finding and present applicability |
| --- | --- | --- |
| Performance Audit, 2026-12-14 17:11 | MiTV-MOOR2 / RTM5.220609.003.1300 by session context | Captured incomplete attempt. Use later capture for metrics. |
| Performance Audit, 17:12 / Deep Audit, 17:15 | Same device/build association | Captured CPU, RAM, ZRAM, PSS, thermal, load and logging. Initial animation sequence 1.0/1.0/null. Historical measurements, see [performance](performance.md). |
| Pre-debloat snapshot, 17:18 | Same device/build association | Captured 132 installed package IDs, 110 enabled and 22 disabled. All three source files matched SHA-256 when checked from the original toolkit root. iQIYI appears enabled. |
| Phase 06.1, 2026-12-14 | MiTV-MOOR2 / RTM5.220609.003.1300 plus pinned upstream source | Historical audit reports 23 disabled including iQIYI and enabled stock launcher. No exact timestamp for the iQIYI transition. Android 11/API 30, MediaTek m7632, ARMv7 userspace, locked vbmeta, green verified boot, SELinux enforcing, wireless ADB, shell UID and patch 2023-05-05. Cortex-A55 is a previous identification without independent core evidence here. |
| Owner baseline, R01 brief | Same device and firmware | Owner-reported 0.5 scales and stock launcher remains default. 23 packages agree with the Phase 06.1 report. Recheck before applying. |
| Router observations, R01 brief | Xiaomi AX3000T / OpenWrt version unknown | Owner-reported DNS and firewall evidence. Original counters/configuration unavailable. Treat as historical. |
| R01 verification | Linux host / mocked Android | Existing snapshot verified and source details summarized. No live state collection or reset rehearsal. |
| R04, 2026-12-14 | December captures on the documented firmware | Rechecked installed inventory, historical disabled set and upstream overlap. The physical connection timed out. Updated the protected policy and separated RSS from PSS in the published metrics. See [package audit](package-audit.md). |
| R04.1, 2026-12-14 | MiTV-MOOR2 / RTM5.220609.003.1300, read-only | Captured 132 installed, 109 enabled, and 23 disabled with the same IDs as Phase 06.1. Stock HOME resolved. Three short CPU windows at stock HOME and a runtime snapshot recorded current state. See [package audit](package-audit.md) and [performance](performance.md). |
| R05, 2026-12-14 | Same target, stock HOME and no reported media session | Five normal-mode samples and a launcher service review. Apps Only Mode comparison deferred. See [performance](performance.md). |
| R06, 2026-12-14 | OpenWrt 25.12.6, documented TV firmware | Router and host DNS results agreed for three names. The TV system-resolver probe showed the same success/failure pattern. A bounded HOME socket series showed public Google peers. Rule deltas and registry ownership were recorded with attribution limits. No new filter candidate. |
| R07/R08, 2026-12-14 | MiTV-MOOR2 / RTM5.220609.003.1300 | One owner-performed normal restart. The boot session changed. Exact installed, enabled and disabled lists, stock HOME, animation scales and Private DNS matched. Factory Reset was not run. |
| Owner-supplied audit, 2026-12-26 | MiTV-MOOR2 / RTM5.220609.003.1300 | 134 installed, 111 enabled and the same 23 disabled with user-0 override 3. The owner supplied 14 functional passes and six untested functions. The complete installed IDs and versions are unavailable in this reference. See [sanitized reference](../../devices/mitv-moor2/reference-2026-12-26.json). |
| Final Windows acceptance, 2026-12-26 | MiTV-MOOR2 / RTM5.220609.003.1300, PowerShell 7.7.1, Python 3.14.11, reviewed commit `6f65891` | Owner-supplied read-only audit exited 0, schema 1, 59 checks. PASS 44, WARN 1, FAIL 0, UNKNOWN 8, UNAVAILABLE 4, NOT TESTED 2. All 134 packages had known overrides and versions. The owner profile had no drift, and the only protected exception was `com.duokan.factorytest`. The original live comparison recorded 17 PASS and one WARN. The historical comparison had 41 UNKNOWN caused by incomplete or incomparable fields. Offline recheck of the two private live reports confirmed all 134 package states and versions identical. |
| Hardened CLI smoke, 2026-12-26 | MiTV-MOOR2 / RTM5.220609.003.1300, Windows, read-only | Local one-window audit exited 0 and matched the owner profile. The crash probe confirmed no visible entries in the bounded sample. CPU, memory and I/O PSI each reported permission denied. This was a separate run from the 59-check acceptance. |

### Missing evidence

- Live OpenWrt SSH integration, active list attribution for the two final host DNS block controls, and TV-originated end-to-end IPv6 remain unverified. A controlled before/after optimization benchmark and six manual functions were not tested.

- The 1 and 14 November 2026 TV-specific research records and `mitv-moor2-baseline-v2.tar.gz` were unavailable in the searched locations.
- Original router observations, raw DNS tests, storage sample near 9.4 GiB and comparable before/after runs were unavailable.
- R04.1 captured current user-0 overrides, the three animation values and active HOME resolution. Exact disable timestamps, physical HDR/Dolby/Cast and other hardware tests, and a complete factory reset rehearsal remain unverified.
- The `dumpsys dnsresolver` failure was owner-reported. The historical launcher audit checked connectivity fields only and found no private DNS matches.

The underlying captures remain in the owner's private archive. See the [launcher decision](launcher-research.md) and [package registry](debloat-guide.md) for conclusions carried forward.
