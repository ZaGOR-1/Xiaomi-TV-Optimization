# Xiaomi TV Optimization

[Українська](README.uk.md)

A bilingual guide and Linux toolkit for diagnosing performance, reviewing optional apps, reducing avoidable network traffic and recovering a stock Xiaomi Google TV. It keeps the stock Google TV Launcher and factory boot chain and requires no root. The toolkit leaves firmware, APK installation and router configuration to their official tools. v0.1.0 is a preliminary release candidate.

| Target | Status |
| --- | --- |
| Xiaomi MiTV-MOOR2 (venom / flipped, MediaTek m7632) | One device investigated on Android 11 / API 30, firmware RTM5.220609.003.1300 |
| Owner baseline | 22 disabled in the captured snapshot, 23 in the later audit, owner-reported 0.5 animation scales, stock Google TV HOME |
| Scripts | Read-only diagnostics and one-operation writes with dry-run by default, tested on mocks |
| Factory Reset | Bilingual recovery runbook prepared. Full physical rehearsal pending. |

Open a terminal in your local checkout. Use Android SDK Platform Tools and Python 3.10+ on Linux. [Connect over ADB](docs/en/adb-setup.md) and set `TV_SERIAL` in the same terminal to the authorized transport serial. Create a [private baseline](docs/en/backup-restore.md) before changing any setting.

```bash
python3 scripts/tv_toolkit.py preview conservative
python3 scripts/tv_toolkit.py inventory --serial "$TV_SERIAL"
```

TCP ADB needs a trusted network path. Verify your firmware and [protected packages](docs/en/protected-packages.md). The owner’s disabled package list is specific to one device and household. Streaming, HDMI, voice, Bluetooth and Dolby each need functional checks. Controlled before/after measurements and a physical reset rehearsal are pending. DNS filtering covers queries that use the configured resolver. Apps Only Mode, telemetry attribution and vendor log overhead are research topics in the [experimental profile](docs/en/profiles.md).

| Topic | Documentation |
| --- | --- |
| Setup and recovery | [Getting started](docs/en/getting-started.md) · [Factory Reset recovery](docs/en/factory-reset-recovery.md) · [Troubleshooting](docs/en/troubleshooting.md) |
| Optimization | [Profiles](docs/en/profiles.md) · [Debloat](docs/en/debloat-guide.md) · [Animations](docs/en/animations.md) · [Performance](docs/en/performance.md) |
| Network and evidence | [Network security](docs/en/network-security.md) · [Privacy](docs/en/privacy.md) · [Known issues](docs/en/known-issues.md) · [History](docs/en/optimization-history.md) · [Launcher research](docs/en/launcher-research.md) |
| Development | [Contributing](CONTRIBUTING.md) · [Changelog](CHANGELOG.md) · [Roadmap](ROADMAP.md) · [Security](SECURITY.md) |

[MIT License](LICENSE). Independent project with no official affiliation with Xiaomi or Google.
