# PhiraiAd ARMv7 (32-bit only)

A separate Android build pipeline for **PhiraiAd v1.6.0**, targeting only `armeabi-v7a`. The generated APK deliberately does not contain ARM64 native libraries, so Android selects a 32-bit process on supported devices.

Upstream source: [Adai-add/PhiraiAd](https://github.com/Adai-add/PhiraiAd)  
Pinned upstream commit: `3b7443058f371798a7c9737d261703f63b7073e8`  
Base Android shell: upstream v1.6.0 release (SHA-256 checked by CI).

## Build an APK

1. Open the **Actions** tab.
2. Select **Build ARMv7 APK**.
3. Press **Run workflow**.
4. Open the completed run and download artifact **PhiraiAd-v1.6.0-Android-armeabi-v7a-test**.

A push to `main` also starts a build. The workflow installs Android NDK r27d and Build Tools 35, compiles the Rust `phira` library for `armv7-linux-androideabi` with video enabled, verifies the ELF architecture, replaces the upstream ARM64 native payload with the ARMv7 libraries, aligns and test-signs the APK, then uploads it.

## Installing the test build

- This is an **ARMv7-only 32-bit APK**. It is intended for Android devices whose OS supports the `armeabi-v7a` ABI.
- This APK is **test-signed with a temporary CI key**, not signed with the upstream production key.
- Android will not install it as an update over an app with a different signing certificate. Back up app data, uninstall the currently installed PhiraiAd copy, then install the test APK.
- The CI signing key is generated on the runner and is not stored in this repository or uploaded as an artifact.
- A successful workflow verifies compilation, APK structure, ABI, alignment and signature. It does **not** prove installation or gameplay on a physical device; device testing is still required.

This repository is separate from the upstream project and does not modify its releases. The upstream project is GPL-3.0; retain its notices and license when redistributing builds.
