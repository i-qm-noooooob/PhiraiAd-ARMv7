#!/usr/bin/env python3
"""Replace the two ARM64 native payloads with verified ARMv7 libraries."""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
import struct
import zipfile
from pathlib import Path

ARM64_PREFIX = "lib/arm64-v8a/"
ARMV7_PREFIX = "lib/armeabi-v7a/"
EXPECTED_LIBRARIES = {"libphira.so", "libc++_shared.so"}

VIDEO_MARKER = b"PHIRA_REPLICA_VIDEO_ENABLED_FFMPEG_V1\0"
PRACTICE_LAYOUT_MARKER = b"PHIRAIAD_PRACTICE_LAYOUT_70_SHIFT10_BN_ROWS_V2\0"


def read_armv7_elf(path: Path, label: str) -> bytes:
    data = path.read_bytes()
    if len(data) < 20 or data[:6] != b"\x7fELF\x01\x01":
        raise ValueError(f"{label}: expected a 32-bit little-endian ELF file")
    machine = struct.unpack_from("<H", data, 18)[0]
    if machine != 40:  # EM_ARM
        raise ValueError(f"{label}: expected EM_ARM (40), found ELF machine {machine}")
    return data


def package_apk(base_apk: Path, native_lib: bytes, cxx_lib: bytes, output_apk: Path) -> dict:
    replacements = {
        ARMV7_PREFIX + "libphira.so": native_lib,
        ARMV7_PREFIX + "libc++_shared.so": cxx_lib,
    }
    old_paths = {ARM64_PREFIX + name for name in EXPECTED_LIBRARIES}
    output_apk.parent.mkdir(parents=True, exist_ok=True)

    with zipfile.ZipFile(base_apk, "r") as src:
        names = [item.filename for item in src.infolist()]
        if len(names) != len(set(names)):
            raise ValueError("Base APK contains duplicate ZIP entries")
        if "AndroidManifest.xml" not in names or "classes.dex" not in names:
            raise ValueError("Input is not the expected Android application APK")

        native_entries = {name for name in names if name.startswith("lib/")}
        if native_entries != old_paths:
            raise ValueError(
                "Unexpected native library layout in base APK: "
                f"expected {sorted(old_paths)}, found {sorted(native_entries)}"
            )

        with zipfile.ZipFile(output_apk, "w") as dst:
            for info in src.infolist():
                name = info.filename
                if name.startswith("META-INF/"):
                    continue
                if name.startswith("lib/"):
                    new_name = ARMV7_PREFIX + name.rsplit("/", 1)[-1]
                    updated = copy.copy(info)
                    updated.filename = new_name
                    updated.compress_type = zipfile.ZIP_STORED
                    dst.writestr(updated, replacements[new_name])
                else:
                    dst.writestr(info, src.read(info))

    with zipfile.ZipFile(output_apk, "r") as result:
        bad_entry = result.testzip()
        if bad_entry is not None:
            raise ValueError(f"APK ZIP CRC check failed at {bad_entry}")
        final_names = result.namelist()
        final_native = {name for name in final_names if name.startswith("lib/")}
        if final_native != set(replacements):
            raise ValueError(f"Final APK has unexpected native libraries: {sorted(final_native)}")
        if any(name.startswith("META-INF/") for name in final_names):
            raise ValueError("Stale APK signature metadata remains in the output")
        if result.read(ARMV7_PREFIX + "libphira.so") != native_lib:
            raise ValueError("Final APK does not contain the requested libphira.so")
        if result.read(ARMV7_PREFIX + "libc++_shared.so") != cxx_lib:
            raise ValueError("Final APK does not contain the requested libc++_shared.so")

    report = {
        "abi": "armeabi-v7a",
        "baseApk": base_apk.name,
        "outputApk": output_apk.name,
        "nativeLibraries": sorted(replacements),
        "libphiraSha256": hashlib.sha256(native_lib).hexdigest(),
        "libcxxSha256": hashlib.sha256(cxx_lib).hexdigest(),
        "apkSha256": hashlib.sha256(output_apk.read_bytes()).hexdigest(),
        "zipVerified": True,
    }
    output_apk.with_suffix(".verification.json").write_text(
        json.dumps(report, indent=2) + "\n", encoding="utf-8"
    )
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-apk", type=Path, required=True)
    parser.add_argument("--native-lib", type=Path, required=True)
    parser.add_argument("--cxx-lib", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()

    native = read_armv7_elf(args.native_lib, "libphira.so")
    cxx = read_armv7_elf(args.cxx_lib, "libc++_shared.so")
    if VIDEO_MARKER not in native:
        raise ValueError("libphira.so was not built with the video feature")
    if PRACTICE_LAYOUT_MARKER not in native:
        raise ValueError("libphira.so is missing the expected practice-layout build marker")

    report = package_apk(args.base_apk, native, cxx, args.out)
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
