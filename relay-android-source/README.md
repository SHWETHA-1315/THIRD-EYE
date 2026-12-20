# THIRD EYE Android Relay — R21

The Android app receives trusted Bluetooth serial requests from the THIRD EYE desktop PoC. It can request a configured call and send a reason/location SMS when permissions, connectivity and readiness permit. It also reports fresh accelerometer/gyroscope indications for experimental crash SOS. It is not a certified emergency system.

## Download and install
- [Latest debug APK](https://github.com/SHWETHA-1315/THIRD-EYE/releases/latest/download/THIRD-EYE-Relay.apk)
- [Successful build artifact (fallback)](https://github.com/SHWETHA-1315/THIRD-EYE/actions/runs/50605307418)
- Android API 26+; debug signing. A conflicting signature requires uninstalling the older app (saved data will be lost).

## Setup
1. Pair the Android phone and Windows laptop over Bluetooth.
2. Select the paired laptop, enter a consenting trusted contact, enable automatic calling for the controlled test, save settings, and start relay.
3. Grant required Nearby devices, Phone, SMS and Location permissions; enable location and select an SMS SIM.
4. Launch the desktop using `RUN_WEBSITE.cmd`, connect the outgoing COM port, and check SOS readiness. See the [main README](../README.md#android-relay--setup-and-operation).
5. Explicitly arm the relevant SOS feature. A chest gesture is separate from experimental crash SOS; the latter requires fresh phone-sensor evidence, coincident camera motion and a cancellable countdown.
6. Confirm the phone's actual call/SMS log, not merely desktop queue status.

## Build
Install JDK 17 and Android SDK platform/build-tools 35. Run `BUILD_RELAY_APP.cmd` on Windows or `bash gradlew --no-daemon testDebugUnitTest assembleDebug` from this directory. Gradle produces `app/build/outputs/apk/debug/app-debug.apk`. The Windows script copies it to `THIRD-EYE-Relay.apk`.

## Test limitations
Use stationary controlled tests and consenting contacts. No real collisions or public emergency service test calls. The R21 CI build runs unit tests and verifies debug APK signature; real Bluetooth, GPS and mobile delivery require independent physical validation. No WhatsApp or image transfer is implemented in this relay.
