# Performance on MiTV-MOOR2

[Project home](../../README.md) · [English](../en/performance.md) · [Українська](../uk/performance.md)

Source is the 14 December 2026 Performance Audit at 17:12 and Deep Audit at 17:15, firmware RTM5.220609.003.1300. See [evidence and gaps](optimization-history.md).

| Metric | Captured value and interpretation |
| --- | --- |
| CPU / frequency | Four logical cores. First `top` sample 362% idle of 400%, about 9.5% aggregate busy. Later sample 385% idle. A separate read returned 1,150,000 kHz for each core. |
| Thermal / RAM | CPU 50°C from Thermal HAL, status 0. MemTotal 1,830,516 KiB and MemAvailable 972,936 KiB (~950 MiB). |
| Swap / ZRAM | 614,396 KiB swap with 450,344 KiB free (164,052 KiB in use). ZRAM capacity 600 MiB, original 167,432,192 B, compressed 23,929,456 B, total memory 25,325,568 B. Original/compressed ~7.0×, original/total ~6.6×. Ratio is workload-specific. |
| PSS / background | The 17:12 capture showed PSS of 127,059 KiB for Google Play Services and 72,546 / 33,344 KiB for the launcher and its coreservices process. Their RSS values in the same capture were 274,288 / 205,488 / 164,820 KiB, respectively. Processes and shared memory change over time. Play Services reported active version 26.48.32 and Store 54.8.09 in the source collector. |
| Load / kernel | Performance load 63.52 / 63.11 / 50.05. Deep load 61.53 / 62.35 / 52.17, with 61 D-state entries in the process slice. Linux 4.19.116++ and recurrent vendor local dimming messages. The D-state contribution is plausible; causation and log overhead remain unmeasured. |
| Storage | ~9.4 GiB free is owner-reported. Original `df` output unavailable. Re-measure `/data`. |

CPU utilization measures processor time in a sampling window. Load Average describes runnable and uninterruptible work over time. RSS counts a process’s resident pages, while PSS apportions its shared pages. MemAvailable estimates system memory available to new work. Logical swap use counts swapped data. The ZRAM total-memory field measures RAM occupied by compressed storage and its overhead.

## Live R04.1 spot measurements

On 14 December 2026, the stock HOME activity was resumed before and after sampling. The display was on and MediaSession reported zero sessions at both checks. The boot age was about 4 hours 6 minutes. Three 6.08-second `/proc/stat` windows showed aggregate CPU idle of 75.29%, 77.81% and 77.59%, with load near 62. A process snapshot had 60 D-state entries. This describes one observed session and does not establish CPU saturation or a performance gain.

| Metric | R04.1 result |
| --- | --- |
| Memory and swap | MemAvailable 938,200–939,076 KiB. Swap 614,396 KiB total, 473,164 KiB free. |
| ZRAM | 600 MiB capacity, 144,592,896 B original, 20,569,436 B compressed, 23,080,960 B total memory. |
| CPU temperature and storage | Thermal HAL CPU 50°C, status 0. The filesystem reported for `/data` showed 10,066,412 KiB available. |
| Launcher memory | Main 84,489 KiB PSS and 224,956 KiB RSS. Coreservices 34,082 KiB PSS and 166,016 KiB RSS. |
| Scheduled work | 87 registered jobs, zero active slots at the dump, and 20 pending alarm batches. None of these counts attributes ongoing CPU work. |

## R05 normal HOME baseline

On 14 December 2026, stock HOME remained foreground, the display was on and no media sessions were reported around the capture. Launcher version: `1.0.1022477184`. After 30 seconds of stabilization, five 6.08–6.10-second CPU windows were interleaved with memory reads and five-second pauses. Boot age during the series was about 4 h 20 min, CPU temperature was 50°C at the end.

| Metric | Median or recorded value |
| --- | --- |
| Aggregate CPU busy excluding iowait | 25.92%, range 25.65–26.69%. Load stayed near 62, with 60 D-state rows in a separate process snapshot. |
| Main launcher PSS / RSS | 83,540 / 224,536 KiB. Median Java heap PSS 13,616 KiB, native heap PSS 13,176 KiB. |
| Coreservices PSS / RSS | 33,357 / 165,740 KiB in a separate targeted read after the series. |
| MemAvailable / swap used | 950,928 / 140,508 KiB. |
| ZRAM | 600 MiB capacity. Original 143,851,520 B, compressed 20,440,719 B, total memory 21,643,264 B. |

The `gfxinfo framestats` output provided retained frame history. Its two cumulative p95 values were 18 ms, with no valid profiled rows inside the measured HOME windows. No navigation responsiveness score can be derived from this capture. The Apps Only Mode comparison is **DEFERRED**. [Stock launcher assessment](package-audit.md).

Collect at least three matching samples per condition. Record boot age, update activity, display mode, HDMI input, workload, account state, versions and network conditions. After updates settle, sample idle HOME at a fixed interval, then repeat during the same fixed video or navigation sequence. Use `performance` for each sample and `deep-audit` for process states, buffer sizes and a count of lines from a bounded kernel capture. Read successive CPU counters or `top` samples to estimate busy fraction. Report medians and range, PSS and thermals alongside load. Track perceived navigation separately. Collect output in a private directory. The historical material lacks controlled before/after data. See the [benchmark worksheet](../../benchmarks/README.md).

## R07/R08 restart observation

One owner-performed restart preserved all 132 installed, 109 enabled and 23 disabled package IDs, stock HOME, animation scales and Private DNS keys. Both HOME series used five short CPU windows with memory reads between them. The pre-restart measurement started near five hours of uptime. The post-restart series started after five minutes of uptime and a further 30-second HOME stabilization. The display was on and MediaSession reported zero sessions around each series.

| Metric (median unless noted) | Before restart | After restart |
| --- | ---: | ---: |
| Aggregate CPU busy excluding iowait | 26.69% | 2.92% |
| MemAvailable (KiB) | 963,316 | 947,444 |
| Main launcher PSS / RSS (KiB) | 82,409 / 224,676 | 72,456 / 239,044 |
| Main Play Services PSS / RSS (KiB) | 113,821 / 262,056 | 125,746 / 281,920 |
| Physical ZRAM memory (B) | 21,606,400 | 8,605,696 |
| Swap used (KiB) | 140,200 | 45,312 |
| CPU temperature (end of each series) | 50°C | 50°C |

The normal HOME workload was observed, but uptime and background state differed. The lower post-restart CPU busy and swap figures describe this short session. They do not establish a lasting improvement or a cause. Use per-window CPU time and process observations alongside load. Factory Reset, Apps Only Mode, and alternative launchers were outside this validation.

## Final Windows acceptance on December 26

The owner-supplied five six-second windows yielded busy percentages of 1.60, 2.92, 1.85, 2.10 and 3.37. Median was 2.10%, mean 2.37% and I/O wait 0%. The earlier live report used three two-second windows. These are observations under different collection conditions.

RAM was 1,830,516 KiB total and 927,360 KiB available. ZRAM capacity, logical bytes, compressed bytes and physical bytes were 629,145,600, 60,456,960, 10,164,156 and 10,993,664 respectively. CPU temperature was 50 °C with thermal status 0. One-minute load was 61.76 with 61 D-state processes and 62 D-state threads. There were 93 registered jobs and 19 pending alarm batches.

Read-only PSI probes use `/proc/pressure/cpu`, `memory` and `io` when available to the ADB shell. The averages describe stalled time over 10, 60 and 300 seconds. Totals are microseconds. System-wide CPU `full` is undefined as a pressure signal and may appear as a compatibility zero. A missing or denied probe yields no value. A successful bounded crash sample can be empty. The final owner report recorded the crash reading as UNAVAILABLE, so that report cannot establish an empty sample. [Kernel PSI documentation](https://docs.kernel.org/accounting/psi.html) · [Android logcat documentation](https://developer.android.com/tools/logcat)
