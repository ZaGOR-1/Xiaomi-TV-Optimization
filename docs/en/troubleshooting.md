# Troubleshooting

[Project home](../../README.md) · [English](../en/troubleshooting.md) · [Українська](../uk/troubleshooting.md)

1. **ADB unavailable.** Recheck the actual address, management route, RSA dialog and selected serial. Follow [ADB recovery](adb-setup.md) and keep the command time limit.
2. **Profile refuses to write.** Compare exact model, codename, product, display build and API. Check user-0 package presence, effective state and exact override. An unexpectedly disabled, protected or unknown package needs an individual review. Recreate the baseline if it has become stale.
3. **A write failed after starting.** Keep the journal. Read back the selected state through rollback preview and compare with the durable baseline. If third-party state has changed, stop and investigate. Follow [rollback](backup-restore.md).
4. **Playback, launcher, casting, HDMI or remote regressed.** Stop further changes, review the last journal and rollback that change if justified. Test the affected feature directly, including app, HDMI source, device network and AVR paths where relevant.
5. **DNS differs from expected.** Repeat allowed and blocked lookups from the correct VLAN, verify resolver selection and family, check deny/redirect counters, then test playback. See [network checks](network-security.md).
6. **Unexpected CPU or memory.** Wait for official updates to settle and repeat a comparable [benchmark](performance.md). Check D-state and load interpretation in [known issues](known-issues.md).

When seeking help, share model, firmware, sanitized error text, test outcome and already attempted rollback. Remove addresses, serial identifiers, account details and raw log excerpts with private data.

## Full audit on Windows

Use PowerShell 7 and confirm that the explicit serial is ready in `adb devices -l`. An offline or unauthorized transport stops the complete audit. For an ACL error, choose a new report path in a directory that only your user, SYSTEM and Administrators can access. For a filesystem error, choose a private local NTFS directory. If the report records permission or format limitations, keep the status and reason with the capture. See the [full audit workflow](full-audit.md).
