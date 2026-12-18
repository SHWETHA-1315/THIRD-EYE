# Verification — 13 December 2026

- assembleDebug: passed; APK version 2 / 2.0-relay, Android API 26 minimum and API 35 target.
- Android unit tests: 6 passed, 0 failures.
- Laptop sender tests: 6 passed, 0 failures (fake serial transport; no actual SMS sent).
- lintDebug: passed with 0 errors and 9 warnings. Warnings concern synchronous preference writes, English UI strings, backup policy and required telephony hardware.
- APK signature verification (v2) and zip alignment: passed.
- Manifest includes Bluetooth, SMS and connected-device foreground-service permissions; no camera, microphone, internet or location permission.
- APK contains no phone-camera models or face detection native libraries.
- This APK uses a different debug certificate from the earlier camera-based SafeDrive.apk. Uninstall that earlier app before installing this version.
- Hardware Bluetooth pairing/COM-port access, SIM/carrier SMS sending and recipient delivery have NOT been tested in this environment. Test on the intended phone and Windows laptop.
- The existing laptop detection source was not provided. Its confirmed emergency branch must call the included AlertBridge.trigger hook. The sender console supports an intentional manual SOS test and a no-SMS PING check.
