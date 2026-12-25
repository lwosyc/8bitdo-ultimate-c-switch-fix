# Technical Analysis: 8BitDo Ultimate C 2.4G (`81HC`) USB Disconnect on Nintendo Switch

## 1. Hardware & Firmware Architecture

The **8BitDo Ultimate C 2.4G (`81HC`)** uses **Telink TC32** SoCs (`KNLT` signature at offset `+0x08` in decrypted firmware payloads) in both the wireless USB receiver and the controller:

| Component | USB PID (DInput / Bootloader) | USB PID (XInput) | Stock FW Version | Payload Size | Encryption |
|---|---|---|---|---|---|
| 2.4G Dongle | `0x3016` | `0x3106` | `v1.04` (`id=104`) | `48640` bytes (`48668` w/ 28B header) | Yichip |
| Controller | `0x3015` | `0x3106` (wired/radio) | `v1.09` (`id=109`) | `51200` bytes (`51228` w/ 28B header) | Yichip |

Stock `.dat` files are encrypted with 8BitDo's Yichip cipher and prefixed with a 28-byte section header (`version`, `addr=0x4000`, `payload_len`, `pid`).

---

## 2. Root Cause of the 8.8s Disconnect Loop (`0x0003228C`)

On Nintendo Switch running [`o0Zz/sys-con`](https://github.com/o0Zz/sys-con), connecting the `81HC` dongle or controller in XInput mode (`2DC8:3106`) produces an immediate disconnect loop roughly every ~8.8 seconds, with `sys-con` / `usb:hs` reporting `0x0003228C (TransactionError)`.

Disassembling the Telink TC32 firmware reveals why:

### A. `SET_CONFIGURATION` (`bRequest == 9`) calls `usb_stop()` + 8-second timer

In the USB control request handler for `SET_CONFIGURATION`:

* **Dongle (`0x3016` v1.04)** at `0x03A0E..0x03A32`
* **Controller (`0x3015` v1.09)** at `0x043DE..0x043FC`

The firmware checks a flag (`use_descriptor_record`) set during earlier USB string/OS descriptor probing (e.g. Windows `0xEE` MS OS descriptor / host fingerprinting). If `use_descriptor_record == 0`, the firmware:
1. Branches to a path that calls `usb_stop()`, dropping the USB connection immediately (`0x0003228C` on Switch).
2. Schedules an 8-second retry timer (`delay_init_usb_xinput` at `0x07765` in dongle / `0x0814D` in controller), causing the ~8.8s connect/disconnect loop.

Because Nintendo Switch (`usb:hs` / `sys-con`) does not perform the Windows-specific descriptor sequence that sets `use_descriptor_record`, stock firmware refuses to stay enumerated on Switch.

**Fix (`xinput-fix`, 1-byte patch):**
Patch the conditional jump (`tjne` / `0xC1EE`) to an unconditional jump (`tj` / `0x87EE`) to skip `usb_stop()` and the 8s timer:
* Dongle `0x3016` v1.04: `0x03A18: 0xC1EE -> 0x87EE` (`tj 0x039F8`, 1 byte changed at `0x3A19`)
* Controller `0x3015` v1.09: `0x043E8: 0xC1EE -> 0x87EE` (`tj 0x043C8`, 1 byte changed at `0x43E9`)

### B. Why `SetLED` (`0x01 0x03 0x02`) Must NOT Be Removed from `sys-con`

At `0x077A8..0x077B6` (dongle), the XInput state machine only transitions `usb_run_state = 2` (active input reporting) when it receives the XInput `SetLED` output report (`0x01 0x03 0x02`). Removing `SetLED` from `sys-con` prevents the controller from ever entering active reporting mode. Stock `o0Zz/sys-con` sends `SetLED` properly, so no `sys-con` binary patch is needed.

### C. `sys-con` `config.ini` Discovery Filter

Default `sys-con` configurations may have `discovery_mode=1` with a whitelist that does not include `2dc8-3106`. Setting:

```ini
[General]
discovery_mode=1
discovery_vidpid=2dc8-3106,054c-*
discovery_exclude_vidpid=057e-*
```

ensures `sys-con` claims `2DC8:3106` without interfering with native `057E:*` Nintendo controllers.

---

## 3. Experimental Native Switch Pro Mode (`057E:2009`) Notes

Both firmwares actually contain an internal Nintendo Switch Pro Controller USB stack (`init_usb_switch` at `0x08060` in dongle / `0x09AAC` in controller) disabled on retail `81HC` builds.

The `switch-experimental` profile patches:
* **Dongle (`0x3016` v1.04, 22 bytes):**
  * `0x03A18`: `SET_CONFIGURATION` `usb_stop()` bypass
  * `0x05B06`: `0xC030 -> 0x8033` (`tj 0x05B70`) — skip `string_descriptor_req_flag == 15` gate
  * `0x06080`: `0xC000 -> 0x46C0` (`tnop`) — ignore `SWITCH_DISCONNECT` radio kill
  * `0x06094`: `0xC0BB -> 0x87BB` (`tj 0x0600E`) — ignore `SWITCH_SLEEP` radio kill
  * `0x080F2`: `0x97FF 0x9EC3 -> 0x97FF 0x9FB5` (`tjl 0x08060`) — initial RF `B+Home` -> `init_usb_switch`
  * `0x08118`: `0xC028 -> 0x46C0` (`tnop`) — allow runtime mode switch out of Switch mode
  * `0x0814E`: `tmov r2, #2; tstorerb r2, [r4, #0]; tj 0x0816C; tnop; tnop; tnop` — RF mode switch `B+Home` -> `init_usb_switch`
* **Controller (`0x3015` v1.09, 7 bytes):**
  * `0x043E8`: `SET_CONFIGURATION` `usb_stop()` bypass
  * `0x098E6`: `0xA301 -> 0xA302` (`tmov r3, #2`) — `B+Home` sets `mcu_info[12] = 2`
  * `0x09282`: `0xAB01 -> 0xAB02` (`tcmp r3, #2`) — wired USB boot check
  * `0x09292`: `0x97FF 0x9FDB -> 0x9000 0x9C0B` (`tjl 0x09AAC`) — wired USB boot -> `init_usb_switch`

In live testing on Horizon OS 23.6.0, `B+Home` native `057E:2009` still dropped during handshake, whereas **`X+Home` (`xinput-fix`) + `sys-con` worked reliably**. Therefore `switch-experimental` is preserved only for further research/testing.
