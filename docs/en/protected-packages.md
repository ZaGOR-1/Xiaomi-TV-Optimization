# Protected packages and functions

[Project home](../../README.md) · [English](../en/protected-packages.md) · [Українська](../uk/protected-packages.md)

Identifiers were present in the 14 December package inventory on MiTV-MOOR2 / RTM5.220609.003.1300. This is a conservative review blocklist and is paired with a separate narrow write allowlist. Preserve platform, vendor and overlay packages whose roles remain unclear. Package presence and effective enabled state do not prove a hardware or software function works.

| Function to preserve | Locally observed package IDs |
| --- | --- |
| Core system, Settings and permissions | `android`, `com.android.systemui`, `com.android.providers.settings`, `com.android.settings.intelligence`, `com.android.tv.settings`, `com.xiaomi.gtv.settings`, `com.google.android.permissioncontroller`, `com.android.shell` |
| Google Play Services, Store and official YouTube | `com.google.android.gms`, `com.android.vending`, `com.google.android.youtube.tv` |
| Google TV HOME, setup, recovery and partner integration | `com.google.android.apps.tv.launcherx`, `com.google.android.tungsten.setupwraith`, `com.duokan.factorytest`, `com.mediatek.android.leanbacklauncher.partnercustomizer`, `com.xiaomi.android.tvsetup.partnercustomizer` |
| Chromecast and Assistant / voice | `com.google.android.apps.mediashell`, `com.google.android.katniss`, `com.google.android.tv.assistant`, `com.google.android.tts` |
| Bluetooth, remote, keyboard and accessibility | `com.android.bluetooth`, `com.mi.bluetooth`, `com.google.android.tv.remote.service`, `com.google.android.inputmethod.latin`, `com.google.android.marvin.talkback` |
| TV inputs and OEM services, including HDMI / CEC policy dependencies | `com.mediatek.tvinput`, `com.mitv.livetv`, `com.mitv.livetv.ci_mediatek`, `com.android.providers.tv`, `mitv.service`, `com.mitv.overseaservice` |
| Dolby Audio | `com.dolby.android.audio.service` |
| System updates | `com.mitv.ABUpdateStatus`, `com.xiaomi.mitv.updateservice`, `com.mitv.upgrader` |
| WebView | `com.google.android.webview`, `com.mediatek.wwtv.webview` |
| Networking | `com.android.networkstack.inprocess`, `com.android.networkstack.tethering.inprocess`, `com.android.networkstack.permissionconfig` |

Most listed packages were enabled in the snapshot. The factory test package was already disabled in the owner state and remains protected against new toolkit changes pending an individual HOME fallback audit. HDMI/CEC, HDR, Dolby, Cast and input switching span multiple apps and hardware services. A separate exact CEC package ID has not been established. Check stock HOME resolution and test the functions directly following the [recovery checklist](factory-reset-recovery.md). Machine-readable registry lives in the [device record](../../devices/mitv-moor2/device.json).
