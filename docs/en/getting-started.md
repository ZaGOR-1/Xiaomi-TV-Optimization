# Getting started

[Project home](../../README.md) · [English](../en/getting-started.md) · [Українська](../uk/getting-started.md)

The documented target is MiTV-MOOR2 (venom / flipped), Android 11, API 30, firmware RTM5.220609.003.1300. See the [evidence register](optimization-history.md) for dates and confidence. The toolkit runs on a Linux host with Python 3.10+ and Android SDK Platform Tools. GNU coreutils and a DNS client are useful for diagnostics.

1. Follow [ADB setup](adb-setup.md) and set the shell variable `TV_SERIAL` to your actual authorized transport identifier.
2. Check identity and collect a [private baseline](backup-restore.md). Compare model, firmware and capabilities to the [device record](../../devices/mitv-moor2/device.json).
3. Preview a [profile](profiles.md) offline, then review dependencies and the [protected registry](protected-packages.md).
4. Use the [recovery guide](factory-reset-recovery.md) for the complete verification sequence. Record the result for each hardware feature you use.

```bash
python3 scripts/tv_toolkit.py preview conservative
python3 scripts/tv_toolkit.py connectivity --serial "$TV_SERIAL"
python3 scripts/tv_toolkit.py inventory --serial "$TV_SERIAL"
```

Model, product, codename, display build and API must all match for writes. The historical evidence covers one unit and firmware. Local tests use simulated ADB responses for writes and rollback. Keep the stock Google TV Launcher, maintain the factory boot chain, and use operator-reviewed reversible changes.
