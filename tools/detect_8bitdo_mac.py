#!/usr/bin/env python3
"""Detect connected 8BitDo Ultimate C 2.4G / Switch Pro USB devices on macOS via ioreg."""

import argparse
import re
import subprocess
import sys
import time

TARGETS = {
    (0x057E, 0x2009): "Nintendo Switch Pro Controller (native Switch HID)",
    (0x2DC8, 0x3106): "8BitDo Ultimate C 2.4G Wireless (XInput / X+Home mode)",
    (0x2DC8, 0x3016): "8BitDo Ultimate C 2.4G Dongle (DInput / B+Home or bootloader)",
    (0x2DC8, 0x3015): "8BitDo Ultimate C 2.4G Controller (wired DInput / bootloader)",
    (0x2DC8, 0x3017): "8BitDo Ultimate C 2.4G (DInput alt)",
    (0x2DC8, 0x5006): "8BitDo Dongle / Bootloader",
}

BLOCK_RE = re.compile(r"\+\-o\s+([^\n]+?)\s+<class\s+[^>]+>\s*\n\s*\{(.*?)\n\s*\}", re.DOTALL)
VID_RE = re.compile(r'"idVendor"\s*=\s*(\d+)')
PID_RE = re.compile(r'"idProduct"\s*=\s*(\d+)')
PROD_RE = re.compile(r'"USB Product Name"\s*=\s*"([^"]*)"')
MFG_RE = re.compile(r'"USB Vendor Name"\s*=\s*"([^"]*)"')
BCD_RE = re.compile(r'"bcdDevice"\s*=\s*(\d+)')


def scan_usb():
    """Return list of matching USB device records from ioreg."""
    res = subprocess.run(
        ["ioreg", "-p", "IOUSB", "-l", "-w", "0"],
        capture_output=True,
        text=True,
        check=True,
    )
    found = []
    for match in BLOCK_RE.finditer(res.stdout):
        node_name, body = match.group(1), match.group(2)
        vid_m = VID_RE.search(body)
        pid_m = PID_RE.search(body)
        if not vid_m or not pid_m:
            continue
        vid = int(vid_m.group(1))
        pid = int(pid_m.group(1))
        if (vid, pid) not in TARGETS and vid not in (0x2DC8, 0x057E):
            continue
        prod = PROD_RE.search(body)
        mfg = MFG_RE.search(body)
        bcd = BCD_RE.search(body)
        found.append({
            "node": node_name,
            "vid": vid,
            "pid": pid,
            "product": prod.group(1) if prod else "",
            "vendor": mfg.group(1) if mfg else "",
            "bcd": int(bcd.group(1)) if bcd else None,
            "desc": TARGETS.get((vid, pid), "8BitDo / Nintendo USB device"),
        })
    return found


def format_devices(devices):
    """Format matched devices for terminal output."""
    if not devices:
        return "No 8BitDo / Switch Pro USB devices detected."
    lines = []
    for d in devices:
        bcd_str = f" bcd=0x{d['bcd']:04X}" if d["bcd"] is not None else ""
        lines.append(
            f"  [{d['vid']:04X}:{d['pid']:04X}]{bcd_str}  {d['desc']}  "
            f"(product={d['product']!r}, vendor={d['vendor']!r})"
        )
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--watch",
        action="store_true",
        help="Poll USB tree every 0.5s and print changes.",
    )
    args = parser.parse_args()

    if sys.platform != "darwin":
        sys.exit("This helper uses macOS ioreg and only supports darwin.")

    if not args.watch:
        print(format_devices(scan_usb()))
        return

    print("Watching IOUSB for 8BitDo / Switch Pro devices (Ctrl+C to stop)...")
    last_snapshot = None
    try:
        while True:
            devices = scan_usb()
            snapshot = tuple((d["vid"], d["pid"], d["product"], d["bcd"]) for d in devices)
            if snapshot != last_snapshot:
                ts = time.strftime("%H:%M:%S")
                print(f"\n[{ts}]")
                print(format_devices(devices))
                last_snapshot = snapshot
            time.sleep(0.5)
    except KeyboardInterrupt:
        print("\nStopped.")


if __name__ == "__main__":
    main()
