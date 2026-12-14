# Known issues

[Project home](../../README.md) · [English](../en/known-issues.md) · [Українська](../uk/known-issues.md)

| Issue | Status for RTM5.220609.003.1300 | Safe response |
| --- | --- | --- |
| MediaTek kernel log volume and local dimming | December Deep Audit contains repeated `LDM INFO` / `MDrv_LD_GetDataAddr` messages. Cost and trigger are unmeasured. | Collect bounded read-only samples with context on HDMI/display state. Preserve vendor drivers, logd and critical threads. |
| D-state threads and high load average | 61 D-state entries counted in one process list and load near 60. D-state can contribute to Linux load. R04.1 saw 60 D-state rows with load near 62 and 75–78% aggregate CPU idle. The captures cannot identify a root cause. | Compare CPU counters, load, process states and thermal data. Retain stock drivers. |
| Non-root and SELinux limits | Locked device, shell UID and SELinux Enforcing. Some metrics or logs may be unavailable. | Record inaccessible data and tool exit status. Keep enforcement and stock boot chain. |
| ADB offline / host server hang | R04 timed out over TCP ADB. R04.1 reached the same selected transport and collected data as shell UID 2000. The cause of the earlier failure remains unknown. | Use [transport and server recovery](adb-setup.md) with timeouts. |
| `dumpsys dnsresolver` unavailable under that name | R06 observed that the service was unavailable under this name. Service naming and access can vary. | Enumerate `dumpsys -l` and use host or router evidence to validate DNS path. |

See [performance measurements](performance.md) and [troubleshooting](troubleshooting.md).

R06 observed DNS filtering on the tested resolvers and a TV socket sample. Router-wide counters, shared provider ranges and encrypted ports leave per-app attribution and IPv6 bypass unresolved. [Network audit](network-security.md).

A normal restart can temporarily interrupt TCP ADB. Confirm the approved device identity and boot session before comparing snapshots. Wait for background work to settle before collecting HOME measurements. Factory Reset recovery and long-term stability require separate verification.
