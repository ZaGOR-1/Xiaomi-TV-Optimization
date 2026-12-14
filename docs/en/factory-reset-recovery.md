# Factory Reset recovery

[Project home](../../README.md) · [English](../en/factory-reset-recovery.md) · [Українська](../uk/factory-reset-recovery.md)

R07/R08 confirmed persistence after a normal restart on the documented firmware. Reinstalling apps, restoring accounts, and the complete Factory Reset recovery procedure remain untested on the physical TV. The sanitized target is 132 installed packages, 109 enabled, the 23 IDs in [Owner Baseline](../../profiles/owner-baseline.json) disabled, 51 [protected IDs](protected-packages.md), stock HOME in normal mode, all three animation scales at 0.5, and Private DNS keys `null / null`. These keys describe stored settings. Start with a fresh snapshot after any future reset.

Use this runbook after a planned reset. The full workflow is documented and awaits a physical end-to-end reset rehearsal. Package availability and firmware can change. A TV reset leaves the separate OpenWrt router running with its own configuration. ADB inspection snapshots cannot restore Google Account sign-in, DRM credentials or private app data. Keep access to official account recovery and legitimate app sources.

| Step | Action and acceptance check |
| --- | --- |
| 1. Google TV setup | Complete the standard language, region and account wizard. Check that stock Home opens and the remote works. |
| 2. Local network | Join your approved TV network. Note the current TV address privately. DHCP may assign a different address after reset. |
| 3. Identify the device | Record model, Android version, firmware and patch level from Settings → System → About. Compare against the [documented target](getting-started.md). Let official setup and app updates settle, then verify again. |
| 4. Developer Options | Enable Developer Options by selecting the Android TV OS build seven times. |
| 5. ADB transport | Follow [ADB setup](adb-setup.md) for the mode your firmware supports. Use the new serial with a 15-second timeout. |
| 6. RSA authorization | Accept the host key again on the TV. Confirm the exact serial reports `device`; verify model and firmware over ADB. |
| 7. Mandatory fresh baseline | Run the snapshot and checksum commands below before package or animation changes. Save boot state, stock HOME, current scales and capture time. Stop if the snapshot or checksum command fails. |
| 8. Inventory packages | Run `packages` and log which expected packages are present, enabled or disabled for user 0. Reconcile launchers and other [protected packages](protected-packages.md). |
| 9. Select a profile | Review [profiles](profiles.md) and preview locally. Stop mutation on firmware mismatch, missing candidate or uncertain dependency. Use Owner Baseline for read-only comparison. Only selected Balanced apps and Conservative or Balanced animation keys are eligible for toolkit changes. Leave differences outside that scope for individual review. |
| 10. Selective debloat | Review current account and household needs. Preview one eligible app, explicitly authorize it with a new private journal, apply, and confirm state and relevant UI before continuing. Follow the [debloat guide](debloat-guide.md). |
| 11. Animations | Record the three original scales. Use 0.5 for each only after an individual approval. Apply each approved key individually with its own journal. Confirm readback and that the interface remains usable. See [animation rollback](animations.md). |
| 12. Verify DNS | Follow the [network checks](network-security.md) on the actual TV VLAN. Confirm the intended filtered and allowed lookups and check application playback. Router changes require a separate task. |
| 13. YouTube | Open the official app, play a normal video and seek. Verify account behavior if used. |
| 14. Google Play Store | Open Store, confirm login and load the updates page. Check an approved app can update if that is part of the test. |
| 15. Chromecast | Use an approved sender path. Discover the TV, cast media, then stop the cast and return to Home. Check your VLAN discovery policy before attributing failure to packages. |
| 16. Google Assistant | Test a remote voice query and a simple expected action, if configured. Record any account or region prerequisites. |
| 17. HDMI / CEC | Test the source and resolution, input switching, remote control, standby/wake and ARC/eARC if used. |
| 18. Bluetooth | Test remote navigation and reconnection. Pair and test an approved accessory if relevant. |
| 19. HDR / Dolby | Play known compatible media and verify display HDR mode and sound format via the TV or AVR indicator. Record source, app and audio path. |
| 20. Other applications | Open household apps and test sign-in and representative licensed playback. Use official installation and credential flows. Mark legitimately unused features as skipped. |
| 21. Reboot | Reboot once from the system menu after completing checks and recording journals. Record the accepted package sets, HOME, animation scales, DNS keys, and uptime before restarting. After restart, wait for setup and updates to settle. |
| 22. Repeat diagnostics | Reconnect to the current address, confirm identity, resolve stock HOME and compare exact package IDs, animation scales and DNS keys with the immediate pre-restart snapshot. Check that uptime restarted. Repeat critical playback, input and network functions. |
| 23. Benchmark | Collect the same idle and workload samples defined in [performance](performance.md). Capture errors and avoid comparisons with dissimilar boot times or workloads. |
| 24. Capture final snapshot | Save a new timestamped private baseline, verify checksum, and keep functional outcomes and exact rollback journals with it. |
| 25. Recover from a regression | Stop changes. Preview rollback using the most recent relevant journal, verify matching device and state, and explicitly apply only that inverse. Recheck the symptom and record outcome. With broken ADB, try [transport recovery](adb-setup.md) or official UI controls. Use factory reset only as a separately authorized last resort. |

Run these from the repository root after setting `TV_SERIAL`. Choose fresh directory names for every capture. The example snapshot stores inventory and animation values. Record HOME, uptime and DNS in separate private files or notes.

Use the first block for steps 7–9. Confirm the expected build and security state in the private inventory. The HOME resolver should identify stock `com.google.android.apps.tv.launcherx`; if unresolved, record that and check Home with the remote before considering changes. Take the before samples for step 23 now. Choose fresh output names for repeated runs.

```bash
umask 077
mkdir -p "$HOME/tv-private"
python3 scripts/tv_toolkit.py inventory --serial "$TV_SERIAL" > "$HOME/tv-private/reset-inventory.txt"
python3 scripts/tv_toolkit.py snapshot --serial "$TV_SERIAL" "$HOME/tv-private/reset-before"
python3 scripts/tv_toolkit.py verify-snapshot "$HOME/tv-private/reset-before"
python3 scripts/tv_toolkit.py packages --serial "$TV_SERIAL" > "$HOME/tv-private/reset-packages.json"
python3 scripts/tv_toolkit.py preview conservative
timeout 15s adb -s "$TV_SERIAL" shell cmd package resolve-activity --brief --user 0 \
  -a android.intent.action.MAIN -c android.intent.category.HOME
python3 scripts/tv_toolkit.py performance --serial "$TV_SERIAL" > "$HOME/tv-private/reset-idle-before-01.txt"
```

Before step 21, record the accepted state with a fresh verified snapshot such as `reset-pre-reboot`. Record HOME, uptime and both stored Private DNS keys. Repeat these read-only checks after reboot for step 22.

```bash
timeout 15s adb -s "$TV_SERIAL" shell cat /proc/uptime
timeout 15s adb -s "$TV_SERIAL" shell settings get global private_dns_mode
timeout 15s adb -s "$TV_SERIAL" shell settings get global private_dns_specifier
```

After reboot and reconnection, repeat the HOME check and take the after samples for step 23. Use a matching workload and boot age for any performance comparison. The pre-restart package comparison uses the accepted state captured immediately before reboot. Then create a separate final snapshot for step 24.

```bash
timeout 15s adb -s "$TV_SERIAL" shell cmd package resolve-activity --brief --user 0 \
  -a android.intent.action.MAIN -c android.intent.category.HOME
python3 scripts/tv_toolkit.py performance --serial "$TV_SERIAL" > "$HOME/tv-private/reset-idle-after-01.txt"
python3 scripts/tv_toolkit.py snapshot --serial "$TV_SERIAL" "$HOME/tv-private/reset-after"
python3 scripts/tv_toolkit.py verify-snapshot "$HOME/tv-private/reset-after"
```

Use `verify-profile --serial "$TV_SERIAL" owner-baseline` to locate differences in the historical 23-package target and animation scales. Compare the full inventory separately. After collecting and checking all final artifacts, disable network debugging in the supported device UI if you no longer need it, or restrict it to a trusted host on a management path. [ADB setup and recovery](adb-setup.md).

Capture per-step pass, fail or skipped, with time and configuration. Keep notes and outputs private until reviewed and sanitized. Before making a package or animation change, use its linked preview command. After approval, reuse that exact target and add `--apply --journal` with a unique private path. Keep earlier pre-reset journals as references for comparison.
