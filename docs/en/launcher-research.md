# CleanXiaomiTV Phase 06.1

[Project home](../../README.md) · [English](../en/launcher-research.md) · [Українська](../uk/launcher-research.md)

Historical source review completed 14 December 2026. Upstream project by majnioui, pinned to [commit 3f4fbd8](https://github.com/majnioui/CleanXiaomiTV/tree/3f4fbd8c9360028ba742e15b4c4696703e9384c4). Phase 06.2 build work and ZagorTV are paused. The stock Google TV Launcher remains the owner default. Upstream installer **NO-GO**, alternative launcher installation deferred.

| Area | Finding |
| --- | --- |
| Architecture | Java with Android Views. Dock, app list, widgets and Dream/screensaver code, plus weather and prayer modules, configurable cards and vendor key helpers. |
| Android 11 | Source and minSdk indicate potential API 30 compatibility. Build, merged manifest, dependencies, ABI and hardware behavior need validation. |
| Privileges | Installer grants `WRITE_SECURE_SETTINGS`, enables accessibility/key filtering helpers and approves a notification listener. Helpers can observe or intercept global keys; secure settings repair can interfere with owner settings. |
| Distribution | Release configured for debug signing. Review distribution, certificate custody, transitive dependencies, wrappers and downloaded build artifacts before any trusted pilot. |
| Network | Default photo, weather and prayer features can make outbound HTTPS requests to Bing, Open-Meteo and Aladhan. Location parameters may be sent. Source review did not test device traffic. |
| Rendering | Liquid Glass/blur, layered imagery and Dream refresh can add CPU, GPU and memory pressure. Measure PSS, frame pacing and idle impact on a real authorized pilot. |
| Installer | It changes HOME, system settings and package state. Historical overlap with owner list was 18, with 18 upstream-only and 5 owner-only, including protected packages on the upstream side. Its blanket restore can overwrite existing disables, animations or Private DNS. |
| Private DNS | Installer supports changing DNS and restore sets `private_dns_mode=opportunistic`. This can interact with router policy and fail to restore other original settings. |

The review used the upstream source and the owner's device evidence. This repository contains an original summary and links to upstream. See [owner history](optimization-history.md) and [roadmap](../../ROADMAP.md).
