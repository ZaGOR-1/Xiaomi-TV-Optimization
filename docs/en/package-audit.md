# Package audit and functional acceptance

[Project home](../../README.md) · [English](../en/package-audit.md) · [Українська](../uk/package-audit.md)

Scope is MiTV-MOOR2, Android 11 / API 30, RTM5.220609.003.1300. The verified December 14 snapshot contained 132 installed packages, 110 enabled and 22 disabled. The later Phase 06.1 audit listed 23 disabled, with iQIYI added. The owner baseline describes that later list. R04.1 reached the same firmware on 14 December 2026. A fresh user-0 snapshot confirmed the same 132 packages and the same 23 disabled IDs as the later audit. Of the 109 enabled packages, 107 had default state and two had explicit enabled state. All 23 disabled packages had a disable-user override. Android Package Manager listed 130 system and two third-party packages. The Jellyfin Android TV package ID was absent from this inventory. Functional testing remains separate. [Evidence history](optimization-history.md).

## Experiment decisions

| Batch | Decision | Preconditions and expected benefit |
| --- | --- | --- |
| A. Low-risk changes | Empty | Evidence of a useful change and a safe inverse are required. Historical package lists alone establish neither current state nor benefit. |
| B. Owner-specific apps | Prime Video, Netflix, iQIYI and YouTube Music were disabled in the later audit. Review individually only if an app is now installed and enabled. | Confirm non-use, dedicated remote buttons and launcher integration. The expected benefit is removal of unneeded app access. All four are currently disabled on the audited unit. No CPU, memory or telemetry benefit has been measured. |
| C. Research only | Validate dependencies for vendor sharing, recommendations, dream services and opaque tools. | Collect package manifests and repeated CPU, PSS and work-scheduling samples at fixed boot age and workload. Preserve behavior during measurement. The Xiaomi TV Manager process and its central service were present and shared a UID with other system packages. The limited observations do not support disabling it. |
| D. Protected or rejected | Keep [protected packages](protected-packages.md), including Google TV Movies. Keep upstream-only integrations until their role and impact are independently understood. | Presence, enabled state and package names are inventory evidence. Keep validation of Cast, HDMI/CEC and other features separate. |

Before any approved one-package experiment, identify the firmware, save a new private snapshot, record the effective state and exact user-0 override, and run required checks below. Use the [profile preview and journal](debloat-guide.md) for an eligible target. Measure idle and representative playback under comparable conditions. Stop on identity mismatch, unknown override, dependency uncertainty, readback failure or regression. Preserve the journal and use its exact inverse. The default package state and explicit enabled state have different rollback commands. [Rollback procedure](backup-restore.md).

## Native launcher observations

User-0 HOME resolved to `com.google.android.apps.tv.launcherx/.home.HomeActivity`, version `1.0.1022477184`. Its main and coreservices processes used 84,489 and 34,082 KiB PSS in one snapshot. The package dump listed channel and restricted-mode components. Their presence does not establish that Apps Only Mode is available for this firmware and profile. No launcher UI settings were tested. Google documents that Apps Only Mode hides personalized recommendations and disables Search and Assistant while sponsored content may remain. Keep Assistant available under the current requirements. [Google TV Help](https://support.google.com/googletv/answer/10070784)

## Supported launcher settings

**R05 recommendation: keep normal mode. Apps Only Mode comparison: DEFERRED.** Apps Only Mode is a profile setting and can leave sponsored rows visible. Search and Google Assistant are unavailable in this mode according to Google. Account activity and app-specific recommendations can continue under their own settings. Display changes provide no evidence of improved CPU, memory, navigation or telemetry.

Google documents reordering apps in the Your apps row, choosing linked streaming services and hiding selected recommendations. App order is the most direct way to shorten the path to frequently used apps while keeping normal HOME. Menu labels and availability depend on launcher version, region and profile. This Android 11 audit observed launcher and channel components over ADB. It did not open or confirm these controls on this unit. Account activity and privacy controls are separate decisions involving the account owner.

For a separately approved future experiment, Google's documented remote path runs through Settings → Accounts & Sign In → profile → Apps Only Mode. The same profile switch restores normal mode. Current R05 completion requires normal-mode measurements only. No launcher setting was changed. [Stock interface controls](https://support.google.com/googletv/answer/10267283), [recommendation controls](https://support.google.com/googletv/answer/10466129), [Apps Only Mode](https://support.google.com/googletv/answer/10070784).

## Functional acceptance checklist

These manual tests are for a separately approved device session. Record pass, fail or skipped with source, time and configuration. Use ADB read-only checks as supporting evidence where specified.

| Area | Manual check | Supporting observation |
| --- | --- | --- |
| Boot and shutdown, standby and wake | Use the system controls and verify each transition, including waking from standby. | Compare boot state and uptime with the expected transition. |
| Stock HOME and remote navigation | Test D-pad, Home, Back, the Settings shortcut and Bluetooth remote reconnect. | Record HOME activity resolution and pair state privately. |
| Wi-Fi | Connect to the expected network and confirm local and internet playback paths. | Record connectivity and DNS privately. |
| YouTube and Play Store | Play and seek a representative YouTube video and open the store and its updates view. | Confirm the selected packages and app versions. |
| Assistant and Chromecast | Run a voice query. From an approved sender, discover the TV, cast media and stop casting. | Check required Google services and the sender route. |
| HDMI inputs and CEC | Switch available sources, test remote commands, and verify standby/wake and ARC/eARC where used. | Record source and display mode. |
| Audio, Dolby and HDR | Use known compatible media. Check audible playback, Dolby format and the TV or AVR HDR indicator. | Record source, app, display mode and audio path. |
| Third-party media | Open each household app, including Jellyfin if installed, and test a representative stream or file. | Record relevant app versions and playback errors. |
| System settings and app installation | Open Settings, verify key controls, and install a separately approved test app through the Play Store if that test is authorized. | Record installer transaction status. |
| System update availability | Check availability in the system menu. | Record firmware and result. Installation requires its own approval. |

For reboot acceptance, compare exact package lists, HOME, animation scales and Private DNS after a manual restart. After the performance series, record the owner’s result for HOME and D-pad, Home/Back/Settings buttons, Bluetooth remote, YouTube, third-party media, Play Store, Assistant, Chromecast, HDMI, HDMI-CEC, audio, Dolby, HDR, Wi-Fi, standby/wake, system settings and the update screen. Use NOT RUN for unavailable equipment and leave system updates uninstalled.

In R07/R08 the owner reported normal operation overall after restart. Individual checklist results were unavailable, so manual functional acceptance remains PARTIAL.

## Owner-reported functional acceptance on December 26

**14 PASS, 0 FAIL, 6 NOT TESTED.** The owner passed stock HOME and responsiveness, remote buttons, Bluetooth remote, Assistant and voice search, YouTube playback and seeking, Play Store, Lampa, TorrServe, HDMI input switching, TV sound, network connectivity, standby and wake, system settings and the firmware update screen. Max / WBD Stream, Chromecast, actual HDMI-CEC operation, ARC/eARC, Dolby Audio and HDR / Dolby Vision remain NOT TESTED.

These outcomes were supplied separately from the automated audit. The live JSON correctly shows manual checks as NOT TESTED because the run had no `--acceptance` file. Use the [acceptance template](../../examples/acceptance.example.json) to record the functions you actually exercised.
