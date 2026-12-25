# 8BitDo Ultimate C 2.4G (`81HC`) — Nintendo Switch Fix

[Русская версия](README_RU.md)

Fix for the **8BitDo Ultimate C 2.4G Wireless (`81HC`)** ~8.8-second USB disconnect loop (`0x0003228C TransactionError`) on Nintendo Switch (`sys-con`), using a **1-byte firmware patch** on the dongle/controller.

> [!CAUTION]
> **ONLY for 8BitDo Ultimate C 2.4G (`81HC`, Telink TC32): Dongle `0x3016` v1.04 & Controller `0x3015` v1.09.**
> **NEVER** flash these patches onto `Ultimate 2.4g` (`type 43/44`), `Ultimate 2C`, or any other model. Flashing the wrong firmware can brick your device.

---

## Status

| Profile | Mode | Status |
|---|---|---|
| `xinput-fix` | **`X + Home` (`2DC8:3106`) via `sys-con`** | **Tested & Working** (Horizon OS 23.6.0, Atmosphère 1.12.3, `o0Zz/sys-con 2.1.3+0-7303bf6`, `sys-patch 1.6.3.0`) |
| `switch-experimental` | `B + Home` (`057E:2009` native Switch Pro) | **Experimental / WIP** (still disconnects during Switch handshake; for research only) |

---

## Why It Failed on Stock Firmware

In `SET_CONFIGURATION` (`bRequest == 9`), stock `81HC` firmware checks whether Windows-style USB descriptor probing occurred (`use_descriptor_record`). On Nintendo Switch (`usb:hs` / `sys-con`), that flag stays `0`, causing the firmware to call `usb_stop()` and schedule an 8-second `delay_init_usb_xinput` retry timer (`0x0003228C TransactionError` every ~8.8s).

The `xinput-fix` profile replaces a single conditional jump (`0xC1EE -> 0x87EE`) so `SET_CONFIGURATION` never tears down USB:
* Dongle `0x3016` v1.04: `0x03A18` (1 byte changed)
* Controller `0x3015` v1.09: `0x043E8` (1 byte changed)

See [docs/TECHNICAL_ANALYSIS.md](docs/TECHNICAL_ANALYSIS.md) for full disassembly details.

---

## Repository Contents

* `patch_8bitdo.py` — reproducible Python patcher with strict stock MD5, header, halfword, and round-trip diff verification.
* `tools/cryptdo8.py` — `8CryptDo v2.0` (MIT, `AeroModes`) firmware parser/decryptor/re-encryptor.
* `tools/detect_8bitdo_mac.py` — macOS `ioreg` USB VID:PID monitor (`--watch`).
* `docs/TECHNICAL_ANALYSIS.md` — full technical write-up.

*(No proprietary `.dat` / `.bin` binaries are distributed in this repo. You supply your own stock `.dat` files from 8BitDo Firmware Updater.)*

---

## How to Use

### 1. Obtain Stock `.dat` Files
Download the stock firmware via **8BitDo Firmware Updater** (macOS / Windows) for:
* Ultimate C 2.4G Adapter **v1.04** (`0x3016`, MD5 `1d94d12871b970154f41b8d83a7c7748`)
* Ultimate C 2.4G Controller **v1.09** (`0x3015`, MD5 `bbc9d1b12937dcee32d232a896496435`)

### 2. Build Patched `.dat` Files
```bash
python3 patch_8bitdo.py \
  --dongle /path/to/stock_0x3016_dongle_v1.04.dat \
  --controller /path/to/stock_0x3015_controller_v1.09.dat \
  --profile xinput-fix \
  -o ./patched
```
*(Use `--profile all` if you also want the `switch-experimental` builds.)*

### 3. Flash via 8BitDo Firmware Updater (Safe Cache Method)
Flashing through the official **8BitDo Firmware Updater** preserves native CRC-16 checks (`Flash_CRC`) and bootloader recovery (`L1 + R1` on controller; controller OFF on dongle).

1. Select **v1.04** (dongle) or **v1.09** (controller) in 8BitDo Firmware Updater so it caches the `.dat` locally (on macOS, check `~/Library/Caches/com.8bitdo.*` or the updater temp directory).
2. Replace the cached stock `.dat` with your `patched/*_xinput_fix.dat` (keeping the exact cached filename).
3. Click **Update** in 8BitDo Firmware Updater.

### 4. Configure `sys-con` on Switch
Use stock [`o0Zz/sys-con`](https://github.com/o0Zz/sys-con) (do **not** remove `SetLED` — the dongle requires `SetLED 0x01 0x03 0x02` to enter active reporting mode).

Ensure `/config/sys-con/config.ini` on your Switch SD card includes `2dc8-3106`:
```ini
[General]
discovery_mode=1
discovery_vidpid=2dc8-3106,054c-*
discovery_exclude_vidpid=057e-*
```

### 5. Connect to Switch
1. Plug the patched **2.4G dongle** into the Switch dock (or USB-C adapter).
2. Turn on the controller in **XInput mode (`X + Home`)**.
3. It pairs and stays connected without dropping.

---

## Recovery
If anything goes wrong during flashing:
* **Controller:** hold `L1 + R1` while plugging into USB to enter bootloader mode, then flash stock `v1.09`.
* **Dongle:** ensure controller is OFF, plug dongle into PC/Mac, and re-flash stock `v1.04`.

## Credits
* `tools/cryptdo8.py` — `8CryptDo v2.0` (MIT, `AeroModes`)
* [`o0Zz/sys-con`](https://github.com/o0Zz/sys-con) — Nintendo Switch USB controller sysmodule
