#!/usr/bin/env python3
"""Reproducible firmware patcher for 8BitDo Ultimate C 2.4G (81HC) on Nintendo Switch."""

import argparse
import hashlib
import os
import struct
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT_DIR / "tools"))

from cryptdo8 import build_section, decrypt_section, detect_cipher, parse_sections  # noqa: E402

SPECS = {
    "dongle": {
        "name": "Ultimate C 2.4G Dongle (0x3016 v1.04)",
        "md5": "1d94d12871b970154f41b8d83a7c7748",
        "size": 48668,
        "id": 104,
        "addr": 0x4000,
        "payload_len": 48640,
        "pid": 0x3016,
        "profiles": {
            "xinput-fix": {
                "filename": "dongle_0x3016_v1.04_xinput_fix.dat",
                "expected_diff_bytes": [0x3A19],
                "patches": [
                    (0x03A18, [0xC1EE], [0x87EE], "Bypass SET_CONFIGURATION usb_stop() + 8s timer"),
                ],
            },
            "switch-experimental": {
                "filename": "dongle_0x3016_v1.04_xinput_fix_plus_switch_exp.dat",
                "expected_diff_bytes": [
                    0x3A19,
                    0x5B06, 0x5B07,
                    0x6080, 0x6081,
                    0x6095,
                    0x80F4, 0x80F5,
                    0x8118, 0x8119,
                    0x814E, 0x814F, 0x8150, 0x8151, 0x8152, 0x8153,
                    0x8154, 0x8155, 0x8156, 0x8157, 0x8158, 0x8159,
                ],
                "patches": [
                    (0x03A18, [0xC1EE], [0x87EE], "Bypass SET_CONFIGURATION usb_stop() + 8s timer"),
                    (0x05B06, [0xC030], [0x8033], "Skip string_descriptor_req_flag == 15 gate"),
                    (0x06080, [0xC000], [0x46C0], "Ignore SWITCH_DISCONNECT radio kill"),
                    (0x06094, [0xC0BB], [0x87BB], "Ignore SWITCH_SLEEP radio kill"),
                    (0x080F2, [0x97FF, 0x9EC3], [0x97FF, 0x9FB5], "Initial RF B+Home -> init_usb_switch"),
                    (0x08118, [0xC028], [0x46C0], "Allow runtime mode switch out of Switch mode"),
                    (
                        0x0814E,
                        [0x0A0D, 0x4293, 0x97FF, 0x9E93, 0x4823, 0x87EB],
                        [0xA202, 0x4022, 0x800B, 0x46C0, 0x46C0, 0x46C0],
                        "RF mode switch B+Home -> init_usb_switch",
                    ),
                ],
            },
        },
    },
    "controller": {
        "name": "Ultimate C 2.4G Controller (0x3015 v1.09)",
        "md5": "bbc9d1b12937dcee32d232a896496435",
        "size": 51228,
        "id": 109,
        "addr": 0x4000,
        "payload_len": 51200,
        "pid": 0x3015,
        "profiles": {
            "xinput-fix": {
                "filename": "controller_0x3015_v1.09_xinput_fix.dat",
                "expected_diff_bytes": [0x43E9],
                "patches": [
                    (0x043E8, [0xC1EE], [0x87EE], "Bypass SET_CONFIGURATION usb_stop() + 8s timer"),
                ],
            },
            "switch-experimental": {
                "filename": "controller_0x3015_v1.09_xinput_fix_plus_switch_exp.dat",
                "expected_diff_bytes": [0x43E9, 0x9282, 0x9292, 0x9293, 0x9294, 0x9295, 0x98E6],
                "patches": [
                    (0x043E8, [0xC1EE], [0x87EE], "Bypass SET_CONFIGURATION usb_stop() + 8s timer"),
                    (0x098E6, [0xA301], [0xA302], "B+Home sets mcu_info[12] = 2"),
                    (0x09282, [0xAB01], [0xAB02], "Wired USB boot checks mcu_info[12] == 2"),
                    (0x09292, [0x97FF, 0x9FDB], [0x9000, 0x9C0B], "Wired USB boot -> init_usb_switch"),
                ],
            },
        },
    },
}


def md5_hex(data: bytes) -> str:
    return hashlib.md5(data).hexdigest()


def verify_and_decrypt_stock(path: Path, spec: dict) -> tuple[bytes, object, dict]:
    raw = path.read_bytes()
    actual_md5 = md5_hex(raw)
    if len(raw) != spec["size"]:
        raise ValueError(f"{path}: expected {spec['size']} bytes, got {len(raw)}")
    if actual_md5 != spec["md5"]:
        raise ValueError(f"{path}: MD5 mismatch (expected {spec['md5']}, got {actual_md5})")

    sections = parse_sections(raw)
    if len(sections) != 1:
        raise ValueError(f"{path}: expected 1 firmware section, got {len(sections)}")
    sec = sections[0]
    for field in ("id", "addr", "payload_len", "pid"):
        if sec[field] != spec[field]:
            raise ValueError(f"{path}: section {field}=0x{sec[field]:x}, expected 0x{spec[field]:x}")

    cipher = detect_cipher(raw, sec)
    payload = decrypt_section(raw, sec, cipher)
    if payload[8:12] != b"KNLT":
        raise ValueError(f"{path}: decrypted payload missing Telink KNLT signature at +0x08")
    return payload, cipher, sec


def apply_and_verify_profile(
    stock_payload: bytes,
    cipher: object,
    sec: dict,
    profile_name: str,
    profile_spec: dict,
    out_dir: Path,
) -> Path:
    patched = bytearray(stock_payload)
    for offset, orig_words, new_words, desc in profile_spec["patches"]:
        if len(orig_words) != len(new_words):
            raise ValueError(f"Patch {desc}: word count mismatch")
        fmt = "<" + "H" * len(orig_words)
        actual_words = list(struct.unpack_from(fmt, patched, offset))
        if actual_words != orig_words:
            raise ValueError(
                f"{profile_name} @ 0x{offset:05X} ({desc}): expected {[hex(x) for x in orig_words]}, "
                f"got {[hex(x) for x in actual_words]}"
            )
        struct.pack_into(fmt, patched, offset, *new_words)

    out_bytes = build_section(
        bytes(patched),
        cipher,
        sec["id"],
        sec["addr"],
        sec["payload_len"],
        sec["pid"],
    )

    # Round-trip verification: re-parse, decrypt, and compare byte-for-byte against stock.
    rt_sections = parse_sections(out_bytes)
    if len(rt_sections) != 1:
        raise AssertionError("Round-trip section count mismatch")
    rt_sec = rt_sections[0]
    rt_cipher = detect_cipher(out_bytes, rt_sec)
    rt_payload = decrypt_section(out_bytes, rt_sec, rt_cipher)

    diffs = [i for i, (a, b) in enumerate(zip(stock_payload, rt_payload)) if a != b]
    if diffs != profile_spec["expected_diff_bytes"]:
        raise AssertionError(
            f"{profile_name}: round-trip diff bytes {[hex(x) for x in diffs]} != "
            f"expected {[hex(x) for x in profile_spec['expected_diff_bytes']]}"
        )

    out_path = out_dir / profile_spec["filename"]
    out_path.write_bytes(out_bytes)
    print(f"  [OK] {out_path.name}: {len(diffs)} diff bytes verified, MD5={md5_hex(out_bytes)}")
    return out_path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dongle", type=Path, help="Path to stock 0x3016 v1.04 .dat file")
    parser.add_argument("--controller", type=Path, help="Path to stock 0x3015 v1.09 .dat file")
    parser.add_argument(
        "--profile",
        choices=["xinput-fix", "switch-experimental", "all"],
        default="all",
        help="Patch profile to generate (default: all)",
    )
    parser.add_argument(
        "-o",
        "--out-dir",
        type=Path,
        default=Path("patched"),
        help="Output directory for patched .dat files (default: ./patched)",
    )
    args = parser.parse_args()

    if not args.dongle and not args.controller:
        parser.error("Provide at least one of --dongle or --controller.")

    args.out_dir.mkdir(parents=True, exist_ok=True)
    selected_profiles = (
        ["xinput-fix", "switch-experimental"] if args.profile == "all" else [args.profile]
    )

    inputs = []
    if args.dongle:
        inputs.append(("dongle", args.dongle))
    if args.controller:
        inputs.append(("controller", args.controller))

    for kind, path in inputs:
        spec = SPECS[kind]
        print(f"Verifying {spec['name']} from {path}...")
        stock_payload, cipher, sec = verify_and_decrypt_stock(path, spec)
        for profile_name in selected_profiles:
            apply_and_verify_profile(
                stock_payload,
                cipher,
                sec,
                profile_name,
                spec["profiles"][profile_name],
                args.out_dir,
            )


if __name__ == "__main__":
    main()
