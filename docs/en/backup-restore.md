# Baseline snapshots and rollback

[Project home](../../README.md) · [English](../en/backup-restore.md) · [Українська](../uk/backup-restore.md)

Keep snapshots on a trusted host outside the Git checkout. Choose an existing private parent, and use a fresh child directory for each capture. `baseline.json` records identity and user-0 effective package lists and animation settings. Change journals also record the exact original state of the selected target and a private hardware identifier hash. The checksum detects accidental alteration. Keep the snapshot and manifest together and under your own access control.

```bash
umask 077
mkdir -p "$HOME/tv-private"
python3 scripts/tv_toolkit.py snapshot --serial "$TV_SERIAL" "$HOME/tv-private/before"
python3 scripts/tv_toolkit.py verify-snapshot "$HOME/tv-private/before"
```

After an approved change creates an operation journal, use its actual directory to preview recovery.

```bash
python3 scripts/tv_toolkit.py rollback --serial "$TV_SERIAL" "$HOME/tv-private/operation"
```

Use a fresh journal for each approved change. Archive old journals after a factory reset or firmware update and start again from an inventory of the new installation. Do not restart the host ADB server during an operation. The toolkit binds writes to the connection selected by the explicit serial. The private journal directory should support Linux hard links and directory sync. A durable attempt marker precedes the write. After an interruption, retain that journal and use rollback preview. A preview accepts the recorded before/after state and refuses independent drift. With authorization, append `--apply`. Recheck the feature and package or setting afterward. Restore the latest affected operation first if several changes interacted. Stop if state or identity is ambiguous. Keep exclusive control of ADB writes from the time you capture state through validation. The CLI serializes local applies for one Unix account. Other hosts or applications can still change Android state.

Snapshots aid reconstruction and verification. They contain no backup of Google Account, DRM credentials, apps or private data. The [Factory Reset guide](factory-reset-recovery.md) starts from a fresh inventory every time.

A final acceptance snapshot links separate pre-restart and post-restart captures, package lists, relevant settings, performance, and owner-confirmed functional outcomes. Verify its SHA-256 manifests and retain previous snapshots for comparison. It records the accepted configuration and cannot reconstruct Android or user data.

Snapshots and audit reports share the private destination checks. Choose a new snapshot directory outside all Git working trees, including linked worktrees. Windows requires PowerShell 7 and an ACL-capable local volume with hard-link support, such as NTFS. Snapshot creation sets an explicit ACL for the current user, SYSTEM and Administrators on all supported Python versions. Shared report destinations, junctions, symbolic links and unverifiable permissions are refused. On Linux, existing report and rollback directories must belong to the current user and be private. Existing Linux journal formats and fsync behavior are preserved.
