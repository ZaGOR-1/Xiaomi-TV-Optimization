# Захищені пакети та функції

[Головна](../../README.uk.md) · [English](../en/protected-packages.md) · [Українська](../uk/protected-packages.md)

Ідентифікатори знайдено в інвентаризації 14 грудня для MiTV-MOOR2 / RTM5.220609.003.1300. Це обережний реєстр захисту, який доповнює незалежний вузький список дозволених записів. Зберігайте платформні пакети, vendor і overlays із невідомою роллю. Наявність і enabled state не підтверджують роботу функції.

| Функція, яку потрібно зберегти | Локально знайдені Package ID |
| --- | --- |
| Ядро Android, налаштування й дозволи | `android`, `com.android.systemui`, `com.android.providers.settings`, `com.android.settings.intelligence`, `com.android.tv.settings`, `com.xiaomi.gtv.settings`, `com.google.android.permissioncontroller`, `com.android.shell` |
| Google Play Services, Store й офіційний YouTube | `com.google.android.gms`, `com.android.vending`, `com.google.android.youtube.tv` |
| Google TV HOME, початкове налаштування, відновлення й партнерська інтеграція | `com.google.android.apps.tv.launcherx`, `com.google.android.tungsten.setupwraith`, `com.duokan.factorytest`, `com.mediatek.android.leanbacklauncher.partnercustomizer`, `com.xiaomi.android.tvsetup.partnercustomizer` |
| Chromecast і Google Assistant / голос | `com.google.android.apps.mediashell`, `com.google.android.katniss`, `com.google.android.tv.assistant`, `com.google.android.tts` |
| Bluetooth, пульт, клавіатура й accessibility | `com.android.bluetooth`, `com.mi.bluetooth`, `com.google.android.tv.remote.service`, `com.google.android.inputmethod.latin`, `com.google.android.marvin.talkback` |
| TV-входи й OEM-служби, включно із залежностями політики HDMI / CEC | `com.mediatek.tvinput`, `com.mitv.livetv`, `com.mitv.livetv.ci_mediatek`, `com.android.providers.tv`, `mitv.service`, `com.mitv.overseaservice` |
| Dolby Audio | `com.dolby.android.audio.service` |
| Оновлення системи | `com.mitv.ABUpdateStatus`, `com.xiaomi.mitv.updateservice`, `com.mitv.upgrader` |
| WebView | `com.google.android.webview`, `com.mediatek.wwtv.webview` |
| Мережеві компоненти | `com.android.networkstack.inprocess`, `com.android.networkstack.tethering.inprocess`, `com.android.networkstack.permissionconfig` |

### Доповнення захисту R04

Грудневий знімок підтверджує наявність цих пакетів. Захист враховує їх можливий вплив на системні функції й інтеграції виробника. R04.1 підтвердив наявність усіх 51 захищених ID для user 0. П’ятдесят пакетів були ефективно увімкнені. Для `com.duokan.factorytest` зберігся наявний override disable-user. Роботу функцій не тестували.

| Функція, яку потрібно зберегти | Додаткові захищені ID |
| --- | --- |
| Встановлення й завантаження застосунків | `com.google.android.packageinstaller`, `com.android.providers.downloads` |
| Зберігання та індексування медіа | `com.android.providers.media`, `com.android.providers.media.module` |
| Доступ до мереж із captive portal | `com.android.captiveportallogin` |
| Служби Google, налаштування й партнерська інтеграція | `com.google.android.gsf`, `com.google.android.onetimeinitializer`, `com.google.android.partnersetup` |
| ТБ-функції MediaTek і початкове налаштування | `com.mediatek.tv.service`, `com.mediatek.wwtv.setupwizard` |
| Google TV Movies, збереження на прохання власника | `com.google.android.videos` |

Google TV Movies (`com.google.android.videos`) мав стан explicit enabled. ADB також показав чинний WebView provider, зареєстровані TV-входи й увімкнений Bluetooth. Це спостереження за компонентами та конфігурацією. Factory test уже був вимкнений у власника й захищений від нових змін toolkit до індивідуального аудиту запасного HOME. HDMI/CEC, HDR, Dolby, Cast і перемикання входів залежать від кількох застосунків та апаратних служб. Окремий точний ідентифікатор CEC не встановлено. Перевірте резолв штатного HOME і функції за [чеклістом відновлення](factory-reset-recovery.md). Машиночитний реєстр міститься в [описі пристрою](../../devices/mitv-moor2/device.json).
