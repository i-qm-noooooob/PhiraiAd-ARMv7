import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from scripts.package_armv7 import (  # noqa: E402
    ARM64_PREFIX,
    ARMV7_PREFIX,
    package_apk,
    read_armv7_elf,
)


def fake_arm_elf(payload: bytes) -> bytes:
    header = bytearray(20)
    header[:6] = b"\x7fELF\x01\x01"
    header[18:20] = (40).to_bytes(2, "little")
    return bytes(header) + payload


class PackageArmv7Tests(unittest.TestCase):
    def test_rejects_non_arm_elf(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "wrong.so"
            data = bytearray(fake_arm_elf(b"native"))
            data[18:20] = (183).to_bytes(2, "little")
            path.write_bytes(data)
            with self.assertRaises(ValueError):
                read_armv7_elf(path, "wrong.so")

    def test_adds_armv7_and_keeps_arm64_shell_and_libraries(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            base = root / "base.apk"
            out = root / "armv7.apk"
            old_native = fake_arm_elf(b"old native")
            old_cxx = fake_arm_elf(b"old runtime")
            new_native = fake_arm_elf(b"new native")
            new_cxx = fake_arm_elf(b"new runtime")

            with zipfile.ZipFile(base, "w") as apk:
                apk.writestr("AndroidManifest.xml", b"manifest")
                apk.writestr("classes.dex", b"dex")
                apk.writestr(ARM64_PREFIX + "libphira.so", old_native)
                apk.writestr(ARM64_PREFIX + "libc++_shared.so", old_cxx)
                apk.writestr("assets/keep.bin", b"keep")
                apk.writestr("META-INF/CERT.RSA", b"old-signature")

            report = package_apk(base, new_native, new_cxx, out)

            with zipfile.ZipFile(out) as apk:
                names = set(apk.namelist())
                self.assertIn(ARM64_PREFIX + "libphira.so", names)
                self.assertIn(ARM64_PREFIX + "libc++_shared.so", names)
                self.assertIn(ARMV7_PREFIX + "libphira.so", names)
                self.assertIn(ARMV7_PREFIX + "libc++_shared.so", names)
                self.assertNotIn("META-INF/CERT.RSA", names)
                self.assertEqual(apk.read("assets/keep.bin"), b"keep")
                self.assertEqual(apk.read(ARM64_PREFIX + "libphira.so"), old_native)
                self.assertEqual(apk.read(ARM64_PREFIX + "libc++_shared.so"), old_cxx)
                self.assertEqual(apk.read(ARMV7_PREFIX + "libphira.so"), new_native)
                self.assertEqual(apk.read(ARMV7_PREFIX + "libc++_shared.so"), new_cxx)
            self.assertEqual(report["abiAdded"], "armeabi-v7a")
            self.assertEqual(report["abiPreserved"], "arm64-v8a")
            self.assertTrue(report["zipVerified"])


if __name__ == "__main__":
    unittest.main()
