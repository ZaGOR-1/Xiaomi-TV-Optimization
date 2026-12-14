# Known issues

[Project home](../../README.md) · [English](../en/known-issues.md) · [Українська](../uk/known-issues.md)

| Issue | Status for RTM5.220609.003.1300 | Safe response |
| --- | --- | --- |
| MediaTek kernel log volume and local dimming | December Deep Audit contains repeated `LDM INFO` / `MDrv_LD_GetDataAddr` messages. Cost and trigger are unmeasured. | Collect bounded read-only samples with context on HDMI/display state. Preserve vendor drivers, logd and critical threads. |
| D-state threads and high load average | 61 D-state entries counted in one process list and load near 60. D-state can contribute to Linux load. The snapshot cannot identify one root cause. | Compare CPU counters, load, process states and thermal data. Retain stock drivers. |
| Non-root and SELinux limits | Locked device, shell UID and SELinux Enforcing. Some metrics or logs may be unavailable. | Record inaccessible data and tool exit status. Keep enforcement and stock boot chain. |
| ADB offline / host server hang | Earlier audit attempts were incomplete. Exact reason for each failure and host recovery timing are unavailable. | Use [transport and server recovery](adb-setup.md) with timeouts. |
| `dumpsys dnsresolver` unavailable under that name | Owner-reported on this firmware. Service naming and access can vary. | Enumerate `dumpsys -l` and use host or router evidence to validate DNS path. |

See [performance measurements](performance.md) and [troubleshooting](troubleshooting.md).
