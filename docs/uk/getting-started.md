# Початок роботи

[Головна](../../README.uk.md) · [English](../en/getting-started.md) · [Українська](../uk/getting-started.md)

Задокументований пристрій — MiTV-MOOR2 (venom / flipped), Android 11, API 30, firmware RTM5.220609.003.1300. Дати й рівні підтвердження наведено в [реєстрі доказів](optimization-history.md). Toolkit потребує Linux, Python 3.10+ і Android SDK Platform Tools. Для діагностики стануть у пригоді GNU coreutils і DNS-клієнт.

1. Виконайте [налаштування ADB](adb-setup.md) і задайте в змінній `TV_SERIAL` фактичний ідентифікатор авторизованого транспорту.
2. Звірте пристрій, створіть [приватний baseline](backup-restore.md) і порівняйте модель, firmware та можливості з [профілем пристрою](../../devices/mitv-moor2/device.json).
3. Перегляньте [профіль](profiles.md) офлайн, звірте залежності й [реєстр захищених пакетів](protected-packages.md).
4. Повний порядок перевірок наведено в [посібнику відновлення](factory-reset-recovery.md). Запишіть результат для кожної потрібної вам функції.

```bash
python3 scripts/tv_toolkit.py preview conservative
python3 scripts/tv_toolkit.py connectivity --serial "$TV_SERIAL"
python3 scripts/tv_toolkit.py inventory --serial "$TV_SERIAL"
```

Для запису потрібен збіг моделі, продукту, кодової назви, номера збірки й API. Історичні докази стосуються одного пристрою і firmware. Локальні тести імітують відповіді ADB для запису й відкату. Збережіть штатний Google TV Launcher і заводський ланцюг завантаження, застосовуйте лише розглянуті оборотні зміни.
