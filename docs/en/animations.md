# Animation scales

[Project home](../../README.md) · [English](../en/animations.md) · [Українська](../uk/animations.md)

The 14 December Deep Audit read `1.0 / 1.0 / null` in window / transition / animator order. The owner's reported later target is `0.5 / 0.5 / 0.5`. R04.1 observed those values, and R07/R08 confirmed all three persisted after restart. Save a fresh [baseline](backup-restore.md) and check all three keys.

```bash
for key in window_animation_scale transition_animation_scale animator_duration_scale; do
  timeout 15s adb -s "$TV_SERIAL" shell settings get global "$key"
done
python3 scripts/tv_toolkit.py change conservative --serial "$TV_SERIAL" --animation animator_duration_scale
```

With explicit authorization, append `--apply --journal PATH` with a new private directory for each key. The underlying command is `timeout 15s adb -s "$TV_SERIAL" shell settings put global KEY 0.5`; confirm with `settings get global KEY`. Restore using the corresponding journal. The manual inverse for a previously recorded numeric value uses `settings put global KEY ORIGINAL_VALUE`. Delete a key only when your journal confirms it was absent. The CLI checks absence in the listing because `settings get` alone also prints `null` for a literal value of that name.

Shorter transitions change how quickly animations finish and may improve perceived responsiveness. CPU capacity, background load, memory and storage need separate measurements.
