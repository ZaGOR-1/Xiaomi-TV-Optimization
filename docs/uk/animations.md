# Масштаби анімацій

[Головна](../../README.uk.md) · [English](../en/animations.md) · [Українська](../uk/animations.md)

Deep Audit від 14 грудня зафіксував `1.0 / 1.0 / null` для window / transition / animator. Власник повідомив про пізніший цільовий стан `0.5 / 0.5 / 0.5`. R04.1 зчитав ці значення на TV, а R07/R08 підтвердив збереження всіх трьох після перезавантаження. Збережіть свіжий [baseline](backup-restore.md) і перевірте три ключі.

```bash
for key in window_animation_scale transition_animation_scale animator_duration_scale; do
  timeout 15s adb -s "$TV_SERIAL" shell settings get global "$key"
done
python3 scripts/tv_toolkit.py change conservative --serial "$TV_SERIAL" --animation animator_duration_scale
```

За окремим дозволом додайте `--apply --journal PATH`, вибираючи новий приватний каталог для кожного ключа. Відповідна команда — `timeout 15s adb -s "$TV_SERIAL" shell settings put global KEY 0.5`. Результат перевіряє `settings get global KEY`. Для відновлення використайте відповідний журнал. Для раніше записаного числового значення вручну використайте `settings put global KEY ORIGINAL_VALUE`. Видаляйте ключ лише тоді, коли журнал підтверджує його початкову відсутність. CLI звіряє перелік налаштувань, оскільки `settings get` також виводить `null` для однойменного рядкового значення.

Коротші переходи швидше завершуються й можуть поліпшити суб’єктивну чутливість інтерфейсу. Продуктивність CPU, фонове навантаження, пам’ять і сховище потребують окремих вимірювань.
