# Privacy

[Project home](../../README.md) · [English](../en/privacy.md) · [Українська](../uk/privacy.md)

Start with an isolated TV segment and a trusted ADB path. Check optional streaming, analytics and recommendations against household needs. Keep Google TV HOME and protected services. Review account, recommendations, voice and app permissions in standard UI with the account owner's consent. Consider Apps Only Mode separately as a research item. [Network limits and checks](network-security.md)

For traffic research, collect only data necessary for a stated test, record time, network family and traffic direction, and keep raw files private. Attribute activity only after obtaining app-specific evidence. Use time-aligned device and network observations. A DNS block, lack of queries and an nftables counter each measure different parts of the path.

Before publication, review tracked, untracked, staged and historical blobs. Remove device/network identifiers, account details, credentials, private endpoints, raw logs/configs/snapshots and archive or image metadata. Use documentation addresses and synthetic fixtures. Run a redacted secrets scan and check the first-commit allowlist manually. Rotate any credential already exposed, and escalate remote-history findings privately. [Security contact](../../SECURITY.md)
