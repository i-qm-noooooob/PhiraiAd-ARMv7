# PhiraiAd ARMv7

A separate dual-ABI Android test build pipeline for **PhiraiAd v1.6.0**. It adds `armeabi-v7a` native libraries while preserving the original `arm64-v8a` libraries.

Upstream source: [Adai-add/PhiraiAd](https://github.com/Adai-add/PhiraiAd)  
Pinned upstream commit: `3b7443058f371798a7c9737d261703f63b7073e8`  
Base Android shell: upstream v1.6.0 release (SHA-256 checked by CI).

## Build an APK

1. Open the **Actions** tab.
2. Select **Build ARMv7 APK**.
3. Press **Run workflow** (a push to `main` also starts a build).
4. Open the completed run and download artifact **PhiraiAd-v1.6.0-Android-armeabi-v7a-test**.

The workflow installs Android NDK r27d and Build Tools 35, compiles the Rust `phira` library for `armv7-linux-androideabi` with video enabled, verifies the ELF architecture, adds the 32-bit native libraries alongside the upstream ARM64 payload, aligns and test-signs the result, then uploads the APK.

## Installing the test build

- The APK includes both `arm64-v8a` and `armeabi-v7a`; a 32-bit Android device can select the 32-bit libraries.
- This APK is **test-signed with a temporary CI key**, not signed with the upstream production key.
- Android will not install it as an update over an app with a different signing certificate. Back up any app data, uninstall the currently installed PhiraiAd copy, then install the test APK.
- The CI signing key is generated on the runner and is not stored in this repository or uploaded as an artifact.
- A successful workflow verifies compilation, APK structure, ABI, alignment and signature. It does **not** prove installation or gameplay on a physical device; device testing is still required.

This repository is separate from the upstream project and does not modify its releases. The upstream project is GPL-3.0; retain its notices and license when redistributing builds.
