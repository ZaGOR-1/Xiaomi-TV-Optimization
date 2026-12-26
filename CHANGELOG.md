# Changelog / Журнал змін

## v0.3.0 — Full Audit & Diagnostics Update (unreleased)

- Add structured read-only TV audits, historical reference comparison, private JSON and Markdown reports, and manual acceptance records.
- Measure CPU busy and I/O wait, D-state processes and threads, PSS, ZRAM, thermal information, and bounded log markers.
- Add opt-in DNS over UDP/TCP and read-only OpenWrt checks. Record resolver results, list matches and interception evidence separately.
- Final acceptance hardening adds explicit package and configuration comparison, sampling context, readable Markdown, opt-in local report paths, and separate DNS response and attribution results.
- Support Windows 11 PowerShell 7 and Linux diagnostics. Keep journaled apply and rollback on Linux and preserve the owner profile.

- Додано структурований аудит TV у режимі читання, порівняння історичних даних, приватні звіти JSON і Markdown та функціональне приймання.
- Додано заміри CPU busy та I/O wait, підрахунок процесів і потоків D-state, PSS, ZRAM, температуру й маркери обмежених журналів.
- Додано опційний DNS через UDP/TCP і читання OpenWrt. Відповіді, збіги у списку й ознаки перехоплення фіксуються окремо.
- Діагностика підтримує Windows 11 PowerShell 7 і Linux. Зміни й відкат через журнал залишаються на Linux. Профіль власника збережено.
- Оновлення за результатами приймання додає зведення станів пакетів і конфігурації, умови замірів, читабельний Markdown, опційний шлях до звіту й окремі висновки щодо відповіді DNS та атрибуції.

## v0.2.0 — Verified Device Baseline & Recovery Documentation / Перевірена конфігурація та відновлення

- Live audit of 132 installed packages, including 23 disabled, and expansion of the protected registry from 40 to 51 IDs.
- Stock Google TV Launcher assessment, privacy filtering for diagnostics, network and DNS audit, and 31 mocked tests.
- One normal restart preserved the documented configuration. Updated bilingual Factory Reset recovery and rollback guidance.
- Physical functional acceptance is PARTIAL. End-to-end Factory Reset recovery is NOT RUN. Apps Only Mode comparison is DEFERRED.

- Аудит 132 встановлених пакетів, зокрема 23 вимкнених. Реєстр захисту розширено з 40 до 51 ID.
- Перевірка штатного лаунчера, фільтрація приватних даних у діагностиці, аудит мережі й DNS та 31 тест з імітацією ADB.
- Одне звичайне перезавантаження зберегло конфігурацію. Оновлено двомовні інструкції Factory Reset і відкату.
- Функціональне приймання PARTIAL. Наскрізне відновлення після Factory Reset NOT RUN. Порівняння Apps Only Mode DEFERRED.

## v0.1.0 — Initial pre-release / Перший попередній випуск

- R01 adds paired EN/UK documentation, an owner evidence register, four profiles and a Factory Reset runbook.
- Read-only diagnostics, hashed snapshots and selective ADB changes with exact journal rollback are available for local evaluation.
- R02 tightens explicit apply, ADB transport selection, package and animation state checks and interrupted rollback.
- CI checks use synthetic data. Initial remote CI passed. The physical recovery rehearsal remains pending.

- R01 додає документацію EN/UK, реєстр доказів власника, чотири профілі та інструкцію Factory Reset.
- Для локальної оцінки доступні read-only діагностика, знімки з контрольними сумами й поодинокі зміни ADB з точним відкатом за журналом.
- R02 посилює вимоги до явного застосування, вибору транспорту ADB, перевірки стану пакетів та анімацій і повторних спроб відкату.
- Перевірки CI використовують синтетичні дані. Перший віддалений CI пройшов. Повна перевірка відновлення на TV ще попереду.

See [project home](README.md) / [головна](README.uk.md).
