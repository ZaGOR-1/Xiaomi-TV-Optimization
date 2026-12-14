# Performance on MiTV-MOOR2

[Project home](../../README.md) · [English](../en/performance.md) · [Українська](../uk/performance.md)

Source is the 14 December 2026 Performance Audit at 17:12 and Deep Audit at 17:15, firmware RTM5.220609.003.1300. See [evidence and gaps](optimization-history.md).

| Metric | Captured value and interpretation |
| --- | --- |
| CPU / frequency | Four logical cores. First `top` sample 362% idle of 400%, about 9.5% aggregate busy. Later sample 385% idle. A separate read returned 1,150,000 kHz for each core. |
| Thermal / RAM | CPU 50°C from Thermal HAL, status 0. MemTotal 1,830,516 KiB and MemAvailable 972,936 KiB (~950 MiB). |
| Swap / ZRAM | 614,396 KiB swap with 450,344 KiB free (164,052 KiB in use). ZRAM capacity 600 MiB, original 167,432,192 B, compressed 23,929,456 B, total memory 25,325,568 B. Original/compressed ~7.0×, original/total ~6.6×. Ratio is workload-specific. |
| PSS / background | One capture showed Google Play Services 274,288 KiB PSS, stock launcher 205,488 KiB plus 164,820 KiB for its coreservices process. Processes and shared memory change over time. Play Services reported active version 26.48.32 and Store 54.8.09 in the source collector. |
| Load / kernel | Performance load 63.52 / 63.11 / 50.05. Deep load 61.53 / 62.35 / 52.17, with 61 D-state entries in the process slice. Linux 4.19.116++ and recurrent vendor local dimming messages. The D-state contribution is plausible; causation and log overhead remain unmeasured. |
| Storage | ~9.4 GiB free is owner-reported. Original `df` output unavailable. Re-measure `/data`. |

Collect at least three matching samples per condition. Record boot age, update activity, display mode, HDMI input, workload, account state, versions and network conditions. After updates settle, sample idle HOME at a fixed interval, then repeat during the same fixed video or navigation sequence. Use `performance` for each sample and `deep-audit` for process states, buffer sizes and up to 100 recent kernel log entries when readable. Read successive CPU counters or `top` samples to estimate busy fraction. Report medians and range, PSS and thermals alongside load. Track perceived navigation separately. Collect output in a private directory. The historical material lacks controlled before/after data. See the [benchmark worksheet](../../benchmarks/README.md).
