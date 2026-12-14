# Benchmark worksheet / Шаблон benchmark

Read [performance methodology](../docs/en/performance.md) / [Методика вимірювань](../docs/uk/performance.md).

```bash
umask 077
python3 scripts/tv_toolkit.py performance --serial "$TV_SERIAL" > "$HOME/tv-private/idle-01.txt"
```

Use an existing private directory and a fresh filename per sample. / Використовуйте наявний приватний каталог і нове ім’я файлу для кожного зразка.

| Field / Поле | Record / Запис |
| --- | --- |
| Device and software / Пристрій і ПЗ | Model, build, apps, time since reboot / Модель, збірка, застосунки, час від перезапуску |
| Scenario / Сценарій | Idle HOME, fixed playback, navigation script, screen mode / Idle HOME, фіксоване відтворення, навігація, режим екрана |
| Environment / Умови | Update state, network and attached devices / Стан оновлень, мережа й під'єднані пристрої |
| Measurements / Показники | CPU busy, frequency, thermal, MemAvailable, ZRAM, PSS, storage, load / Зайнятість CPU, частота, температура, MemAvailable, ZRAM, PSS, сховище, load |
| Outcome / Результат | Median, range, functional outcome, unavailable readings / Медіана, діапазон, результат функціональних перевірок, недоступні показники |
