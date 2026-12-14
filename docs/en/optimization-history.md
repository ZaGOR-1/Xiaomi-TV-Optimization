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

### Missing evidence

- The 1 and 14 November 2026 TV-specific research records and `mitv-moor2-baseline-v2.tar.gz` were unavailable in the searched locations.
- Original router observations, raw DNS tests, storage sample near 9.4 GiB and comparable before/after runs were unavailable.
- Current package overrides, exact disable timestamps, post-animation raw output, active HOME resolution, HDR/Dolby/Cast/hardware validation and a complete factory reset rehearsal remain unverified for R01.
- The `dumpsys dnsresolver` failure was owner-reported. The historical launcher audit checked connectivity fields only and found no private DNS matches.

The underlying captures remain in the owner's private archive. See the [launcher decision](launcher-research.md) and [package registry](debloat-guide.md) for conclusions carried forward.
