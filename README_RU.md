# 8BitDo Ultimate C 2.4G (`81HC`) — фикс для Nintendo Switch

[English version](README.md)

Фикс ~8.8-секундного обрыва USB (`0x0003228C TransactionError`) на **8BitDo Ultimate C 2.4G Wireless (`81HC`)** при подключении к Nintendo Switch через `sys-con` — с помощью **патча прошивки в 1 байт**.

> [!CAUTION]
> **ТОЛЬКО для 8BitDo Ultimate C 2.4G (`81HC`, Telink TC32): донгл `0x3016` v1.04 и геймпад `0x3015` v1.09.**
> **НИКОГДА** не прошивайте этими патчами `Ultimate 2.4g` (`type 43/44`), `Ultimate 2C` и другие модели — это может превратить устройство в кирпич.

---

## Статус

| Профиль | Режим | Статус |
|---|---|---|
| `xinput-fix` | **`X + Home` (`2DC8:3106`) через `sys-con`** | **Проверено, работает** (Horizon OS 23.6.0, Atmosphère 1.12.3, `o0Zz/sys-con 2.1.3+0-7303bf6`, `sys-patch 1.6.3.0`) |
| `switch-experimental` | `B + Home` (`057E:2009` нативный Switch Pro) | **Экспериментальный / WIP** (на Switch всё ещё отваливается на рукопожатии; только для исследований) |

---

## Почему не работало на стоковой прошивке

В обработчике `SET_CONFIGURATION` (`bRequest == 9`) стоковая прошивка `81HC` проверяет флаг `use_descriptor_record`, который выставляется при Windows-пробинге USB-дескрипторов. На Nintendo Switch (`usb:hs` / `sys-con`) этот флаг остаётся `0`, из-за чего прошивка вызывает `usb_stop()` и запускает 8-секундный таймер `delay_init_usb_xinput` — отсюда цикл переподключения каждые ~8.8 секунды (`0x0003228C TransactionError`).

Профиль `xinput-fix` заменяет один условный переход (`0xC1EE -> 0x87EE`), чтобы `SET_CONFIGURATION` не сбрасывал USB:
* Донгл `0x3016` v1.04: `0x03A18` (изменён 1 байт)
* Геймпад `0x3015` v1.09: `0x043E8` (изменён 1 байт)

Подробный разбор дизассемблера — в [docs/TECHNICAL_ANALYSIS.md](docs/TECHNICAL_ANALYSIS.md).

---

## Содержимое репозитория

* `patch_8bitdo.py` — воспроизводимый патчер с проверкой стокового MD5, заголовков, инструкций и round-trip верификацией каждого байта отличий.
* `tools/cryptdo8.py` — `8CryptDo v2.0` (MIT, `AeroModes`) для разбора, расшифровки и пересборки `.dat`.
* `tools/detect_8bitdo_mac.py` — монитор USB VID:PID для macOS через `ioreg` (`--watch`).
* `docs/TECHNICAL_ANALYSIS.md` — полный технический отчёт.

*(Проприетарные `.dat` / `.bin` файлы в репозитории не хранятся — патчер работает поверх ваших стоковых `.dat` из 8BitDo Firmware Updater.)*

---

## Инструкция по применению

### 1. Получить стоковые `.dat`
Скачайте через **8BitDo Firmware Updater** (macOS / Windows) стоковые прошивки для:
* Ultimate C 2.4G Adapter **v1.04** (`0x3016`, MD5 `1d94d12871b970154f41b8d83a7c7748`)
* Ultimate C 2.4G Controller **v1.09** (`0x3015`, MD5 `bbc9d1b12937dcee32d232a896496435`)

### 2. Собрать патченные `.dat`
```bash
python3 patch_8bitdo.py \
  --dongle /path/to/stock_0x3016_dongle_v1.04.dat \
  --controller /path/to/stock_0x3015_controller_v1.09.dat \
  --profile xinput-fix \
  -o ./patched
```
*(Если нужны также экспериментальные сборки, укажите `--profile all`.)*

### 3. Прошить через 8BitDo Firmware Updater (безопасный способ через кэш)
Прошивка через официальный **8BitDo Firmware Updater** сохраняет нативную проверку CRC-16 (`Flash_CRC`) и режим восстановления bootloader (`L1 + R1` на геймпаде; выключенный геймпад для донгла).

1. Выберите **v1.04** (донгл) или **v1.09** (геймпад) в 8BitDo Firmware Updater, чтобы он скачал `.dat` в локальный кэш (на macOS обычно `~/Library/Caches/com.8bitdo.*` или временная папка апдейтера).
2. Подмените кэшированный стоковый `.dat` на ваш `patched/*_xinput_fix.dat` (с тем же именем файла).
3. Нажмите **Update** в 8BitDo Firmware Updater.

### 4. Настроить `sys-con` на Switch
Используйте стоковый [`o0Zz/sys-con`](https://github.com/o0Zz/sys-con) (**не** вырезайте `SetLED` — донглу нужен пакет `SetLED 0x01 0x03 0x02` для перехода в активный режим передачи ввода).

Проверьте, что в `/config/sys-con/config.ini` на SD-карте Switch разрешён `2dc8-3106`:
```ini
[General]
discovery_mode=1
discovery_vidpid=2dc8-3106,054c-*
discovery_exclude_vidpid=057e-*
```

### 5. Подключить к Switch
1. Вставьте прошитый **2.4G донгл** в док-станцию Switch (или переходник USB-C).
2. Включите геймпад в режиме **XInput (`X + Home`)**.
3. Геймпад связывается с донглом и держит соединение без обрывов.

---

## Восстановление (Recovery)
Если при прошивке что-то пошло не так:
* **Геймпад:** зажмите `L1 + R1` и подключите по USB — запустится bootloader, можно залить стоковую `v1.09`.
* **Донгл:** выключите геймпад, вставьте донгл в ПК/Mac и перепрошейте стоковой `v1.04`.

## Благодарности
* `tools/cryptdo8.py` — `8CryptDo v2.0` (MIT, `AeroModes`)
* [`o0Zz/sys-con`](https://github.com/o0Zz/sys-con) — sysmodule для USB-контроллеров на Nintendo Switch
