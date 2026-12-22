#!/usr/bin/env python3
"""Add verified ARMv7 native libraries beside the original ARM64 payload."""
from __future__ import annotations

import argparse
import hashlib
import json
import struct
import zipfile
from pathlib import Path

ARM64_PREFIX = "lib/arm64-v8a/"
ARMV7_PREFIX = "lib/armeabi-v7a/"
REQUIRED_BASE_LIBRARIES = {
    ARM64_PREFIX + "libphira.so",
    ARM64_PREFIX + "libc++_shared.so",
}
NEW_LIBRARIES = {
    ARMV7_PREFIX + "libphira.so",
    ARMV7_PREFIX + "libc++_shared.so",
}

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
    output_apk.parent.mkdir(parents=True, exist_ok=True)

    with zipfile.ZipFile(base_apk, "r") as src:
        names = [item.filename for item in src.infolist()]
        if len(names) != len(set(names)):
            raise ValueError("Base APK contains duplicate ZIP entries")
        if "AndroidManifest.xml" not in names or "classes.dex" not in names:
            raise ValueError("Input is not the expected Android application APK")

        base_native = {name for name in names if name.startswith("lib/")}
        missing = REQUIRED_BASE_LIBRARIES - base_native
        if missing:
            raise ValueError(f"Base APK is missing native libraries: {sorted(missing)}")
        collisions = NEW_LIBRARIES & base_native
        if collisions:
            raise ValueError(f"Base APK already contains ARMv7 slots: {sorted(collisions)}")

        with zipfile.ZipFile(output_apk, "w") as dst:
            for info in src.infolist():
                if info.filename.startswith("META-INF/"):
                    continue  # Remove old signatures before re-signing.
                dst.writestr(info, src.read(info))
            for name, payload in replacements.items():
                # Stored entries are aligned by zipalign in the workflow.
                dst.writestr(name, payload, compress_type=zipfile.ZIP_STORED)

    expected_native = base_native | NEW_LIBRARIES
    with zipfile.ZipFile(output_apk, "r") as result:
        bad_entry = result.testzip()
        if bad_entry is not None:
            raise ValueError(f"APK ZIP CRC check failed at {bad_entry}")
        final_names = result.namelist()
        final_native = {name for name in final_names if name.startswith("lib/")}
        if final_native != expected_native:
            raise ValueError(f"Final APK native entries differ: {sorted(final_native)}")
        if any(name.startswith("META-INF/") for name in final_names):
            raise ValueError("Stale APK signature metadata remains in the output")
        for name, expected in replacements.items():
            if result.read(name) != expected:
                raise ValueError(f"Final APK does not contain the requested {name}")

    report = {
        "abiAdded": "armeabi-v7a",
        "abiPreserved": "arm64-v8a",
        "baseApk": base_apk.name,
        "outputApk": output_apk.name,
        "nativeLibrariesAdded": sorted(NEW_LIBRARIES),
        "nativeLibrariesPreserved": sorted(base_native),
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
