# Privacy

[Project home](../../README.md) · [English](../en/privacy.md) · [Українська](../uk/privacy.md)

Start with an isolated TV segment and a trusted ADB path. Check optional streaming, analytics and recommendations against household needs. Keep Google TV HOME and protected services. Review account, recommendations, voice and app permissions in standard UI with the account owner's consent. The current recommendation is to keep normal HOME. The Apps Only Mode comparison is deferred. [Network limits and checks](network-security.md)

For traffic research, collect only data necessary for a stated test, record time, network family and traffic direction, and keep raw files private. Attribute activity only after obtaining app-specific evidence. Use time-aligned device and network observations. A DNS block, lack of queries and an nftables counter each measure different parts of the path.

The toolkit filters diagnostic stdout. It omits raw kernel lines, process arguments, DNS hostnames and route addresses. Account labels and common email, MAC and IPv4 patterns are redacted. Keep raw Android dumps, especially jobs and alarms, in a host directory with mode 0700 outside Git. Redirect them to files with `umask 077` and summarize selected fields. Android job tags can contain account identifiers even when the job is idle. Inspect any excerpt before sharing.

Before publication, review tracked, untracked, staged and historical blobs. Remove device/network identifiers, account details, credentials, private endpoints, raw logs/configs/snapshots and archive or image metadata. Use documentation addresses and synthetic fixtures. Run a redacted secrets scan and check the first-commit allowlist manually. Rotate any credential already exposed, and escalate remote-history findings privately. [Security contact](../../SECURITY.md)

In the R06 HOME window, public sockets identified a provider network. App purpose and telemetry stayed unverified. Resolver test responses establish filtering behavior for the tested names. Use synchronized device-specific metadata and active rule scopes before attributing an event. [R06 evidence](network-security.md#r06-live-observations).

The full audit stores reports under `$env:LOCALAPPDATA\.xiaomi-tv-audits` on Windows and `~/.xiaomi-tv-audits` on Linux. `--show-saved-path` prints an absolute path only in the local terminal. Leave it out of shared logs. The exporter does not include that path, resolver names, SSH aliases, serials or raw output. Comparison reconstructs supported values and ignores imported free text. App IDs still warrant a sharing review. The owner inspected two JSON reports and one Markdown comparison for common identifier and credential patterns. Treat that inspection as scoped to those files. Keep legacy diagnostic stdout private. [Report storage](full-audit.md)

Comparison exports use opaque labels for package IDs that are absent from the public repository policy and reference profile. Labels are local to one comparison, while package counts and state and version differences remain available. Keep source inventories private and compare only inputs you are authorized to inspect. Windows verifies output ACLs and rejects reparse points. Snapshots, audit files and new journals must stay outside Git working trees.
