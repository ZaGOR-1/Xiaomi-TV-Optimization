# Xiaomi TV Optimization

[English](README.md)

Двомовний посібник та інструментарій для аудиту, діагностики й відновлення штатного Xiaomi Google TV. Проєкт зберігає штатний лаунчер і ланцюжок завантаження та працює без root. v0.3.0 додає аудит і діагностику в режимі читання для Windows 11 PowerShell 7 і Linux. Підтверджений профіль оптимізації збережено.

| Пристрій і функції | Статус |
| --- | --- |
| Xiaomi MiTV-MOOR2 (venom / flipped, MediaTek m7632) | Досліджено один пристрій на Android 11 / API 30, firmware RTM5.220609.003.1300 |
| Стан власника | 132 встановлені, 109 увімкнених, 23 вимкнені. Штатний HOME у звичайному режимі, шкали 0.5 / 0.5 / 0.5 |
| Скрипти | Read-only діагностика й поодинокі зміни з типовим dry-run, перевірені на mocks |
| Factory Reset | Збереження після перезавантаження PASS. Функціональне приймання PARTIAL. Наскрізне відновлення після Factory Reset NOT RUN. |

Скористайся [повним аудитом](docs/uk/full-audit.md) для збору й порівняння звітів. Дані від 26 грудня містять 134 встановлені, 111 увімкнених і ті самі 23 вимкнені пакети. Перед зміною параметрів підготуй [приватний знімок](docs/uk/backup-restore.md). Для пошуку звіту додай `--show-saved-path`.

```bash
python3 scripts/tv_toolkit.py preview conservative
python3 scripts/tv_toolkit.py inventory --serial "$TV_SERIAL"
```

Для TCP ADB потрібен довірений шлях у мережі. Перевірте firmware й [захищені пакети](docs/uk/protected-packages.md). Список вимкнених пакетів відображає потреби одного власника. Стримінг, HDMI, голос, Bluetooth і Dolby потребують окремих функціональних перевірок. Короткі вимірювання HOME до й після перезавантаження зроблено за різного часу від запуску. Вони не доводять приросту швидкодії. DNS-фільтр охоплює запити через налаштований резолвер. Apps Only Mode, визначення джерел телеметрії й витрати на журнали виробника описано в [експериментальному профілі](docs/uk/profiles.md).

| Тема | Документація |
| --- | --- |
| Налаштування й відновлення | [Початок роботи](docs/uk/getting-started.md) · [Відновлення після Factory Reset](docs/uk/factory-reset-recovery.md) · [Усунення несправностей](docs/uk/troubleshooting.md) |
| Оптимізація | [Профілі](docs/uk/profiles.md) · [Debloat](docs/uk/debloat-guide.md) · [Анімації](docs/uk/animations.md) · [Продуктивність](docs/uk/performance.md) · [Аудит пакетів і приймання](docs/uk/package-audit.md) |
| Мережа й докази | [Мережева безпека](docs/uk/network-security.md) · [Приватність](docs/uk/privacy.md) · [Відомі проблеми](docs/uk/known-issues.md) · [Історія](docs/uk/optimization-history.md) · [Дослідження лаунчера](docs/uk/launcher-research.md) |
| Розробка | [Співпраця](CONTRIBUTING.md) · [Журнал змін](CHANGELOG.md) · [Дорожня карта](ROADMAP.md) · [Безпека](SECURITY.md) |

[Ліцензія MIT](LICENSE). Незалежний проєкт без офіційного зв’язку з Xiaomi чи Google.
