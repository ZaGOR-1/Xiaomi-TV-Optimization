# Owner debloat baseline

[Project home](../../README.md) · [English](../en/debloat-guide.md) · [Українська](../uk/debloat-guide.md)

Firmware RTM5.220609.003.1300 and user 0, MiTV-MOOR2. The 23 rows describe an observed effective disabled inventory on the owner's device. Snapshot means 14 December 2026 17:18. Audit means the Phase 06.1 later live result summarized in the [history](optimization-history.md). Those sources show state, while the reasons below explain candidate use cases and possible impacts. Upstream labels come from its [audited package list](https://github.com/majnioui/CleanXiaomiTV/blob/3f4fbd8c9360028ba742e15b4c4696703e9384c4/debloat.txt), with no independent confirmation of vendor runtime behavior. Firmware, region and app updates can alter dependencies and available packages.

| Package ID | Category and role | Reason to consider and possible consequences | Risk | Disabled evidence |
| --- | --- | --- | --- | --- |
| `android.autoinstalls.config.xiaomi.amelie` | OEM preload configuration (upstream) | Reduce preload customization; provisioning may differ after reset | High | Snapshot + audit |
| `com.amazon.amazonvideo.livingroom` | Streaming / Prime Video | Unused by owner; loses Prime Video and related app entry points | Low | Snapshot + audit |
| `com.android.dynsystem` | System / Dynamic System Updates | Owner does not need DSU; affects dynamic system workflows | High | Snapshot + audit |
| `com.android.printspooler` | System / print spooler | Skip unused printing; removes Android print workflows | Medium | Snapshot + audit |
| `com.duokan.factorytest` | OEM / factory testing, possible HOME fallback (upstream) | Suppress factory UI; may lose a fallback HOME or service diagnostics | High | Snapshot + audit |
| `com.google.android.apps.tv.dreamx` | Google OEM integration / UNKNOWN | Specific reason UNKNOWN; verify screensaver and ambient features before any change | High | Snapshot + audit |
| `com.google.android.feedback` | Telemetry / Google feedback reports | Reduce optional reports; feedback/reporting flows may be lost | Medium | Snapshot + audit |
| `com.google.android.play.games` | Optional app / Google Play Games | Skip unused gaming features; game sign-in/integration may be affected | Medium | Snapshot + audit |
| `com.google.android.syncadapters.calendar` | System / calendar sync | Avoid unused sync; account calendar-dependent features can break | Medium | Snapshot + audit |
| `com.google.android.youtube.tvmusic` | Streaming / YouTube Music | Unused music service; may lose its TV entry points | Low | Snapshot + audit |
| `com.iqiyi.i18n.tv` | Streaming / iQIYI | Unused by owner; app and related entry points unavailable | Low | Later audit |
| `com.mitv.tvhome.atv` | Promotions / OEM content per upstream; exact role UNKNOWN | Reduce OEM rows; potentially affects TV source or content navigation | High | Snapshot + audit |
| `com.mitv.tvhome.michannel` | Promotions / Xiaomi channel content (upstream) | Reduce OEM discovery rows; channel surfacing may disappear | Medium | Snapshot + audit |
| `com.mitv.tvhome.mitvplus` | Promotions / MiTV+ content (upstream) | Remove unused recommendations; MiTV+ entry points may disappear | Medium | Snapshot + audit |
| `com.mitv.tvhome.oemtab` | Promotions / OEM tab (upstream) | Reduce vendor promotions; OEM tab may disappear | Medium | Snapshot + audit |
| `com.miui.tv.analytics` | Telemetry / Xiaomi analytics (upstream) | Reduce possible reporting; vendor analytics and support may change | Medium | Snapshot + audit |
| `com.netflix.ninja` | Streaming / Netflix | Unused by owner; app, remote shortcut and related playback may be unavailable | Low | Snapshot + audit |
| `com.xiaomi.mimusic2` | Optional app / Xiaomi Music (upstream) | Skip unused music app; related UI and playback may disappear | Medium | Snapshot + audit |
| `com.xiaomi.statistic` | Telemetry / Xiaomi statistics (upstream) | Reduce possible reporting; vendor diagnostics may change | Medium | Snapshot + audit |
| `com.xiaomi.tvqs.overseas` | Telemetry candidate (upstream) / UNKNOWN | Possible traffic reduction; effect on diagnostics or integration unknown | High | Snapshot + audit |
| `com.xiaomo.tv.milegal` | OEM / UNKNOWN | Specific reason UNKNOWN; verify regional setup and OEM flows first | High | Snapshot + audit |
| `com.xm.webcontent` | Promotions candidate (upstream) / UNKNOWN | Possible reduction in OEM content; web-based features may break | High | Snapshot + audit |
| `fusion.android.tv.demo` | Demo / retail mode (upstream) | Avoid retail screens; needed on demonstration units | Medium | Snapshot + audit |

A disabled package remains installed for user 0. Uninstalling removes it from that user’s installed inventory and has a different recovery procedure. The toolkit uses package state changes only. Treat the table as a historical record for one device.

### R04.1 read-only review

The December snapshot contained 132 installed packages. The later audit reported 23 disabled compared with 22 in that snapshot. R04.1 confirmed the same 23 disabled IDs on user 0, each with explicit state 3. All four optional streaming apps were already disabled. [Package audit and experiment gate](package-audit.md).

### Review and reverse one eligible change

For an individually approved package from the Balanced profile, confirm it exists for user 0, check effective and explicit override states, and preserve both. Raw command shapes are `timeout 15s adb -s "$TV_SERIAL" shell pm disable-user --user 0 PACKAGE`, `pm list packages --user 0 -d` and `dumpsys package PACKAGE`. Verify the exact user-0 entry and functional impact. Invert a captured default state with `pm default-state --user 0 PACKAGE`, explicit enabled with `pm enable --user 0 PACKAGE`. Other states should generally be preserved. AOSP also defines `disable`, `disable-user` and `disable-until-used` for explicit states 2–4. Do not infer exact state from the disabled list. [Android 11 package shell command](https://android.googlesource.com/platform/frameworks/base/+/android11-release/services/core/java/com/android/server/pm/PackageManagerShellCommand.java)

Only the four optional streaming apps are selectable in the toolkit. The other rows are historical. Confirm required features and profile eligibility before authorizing changes. Netflix, Prime Video, iQIYI and YouTube Music may be important to households. Keep the [protected packages](protected-packages.md) and stock HOME.

```bash
python3 scripts/tv_toolkit.py change balanced --serial "$TV_SERIAL" --package com.netflix.ninja
```

With explicit authorization, add `--apply --journal PATH` once a fresh snapshot and functional checks are ready. Use [journal rollback](backup-restore.md) if a problem arises.
