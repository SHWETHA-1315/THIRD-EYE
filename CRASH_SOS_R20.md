# THIRD EYE R20 – Experimental crash SOS

This is an opt-in research prototype, not a validated crash detector. Camera
movement by itself never requests a call. The desktop uses a low-resolution
global image-motion estimate, and the updated Android Relay app exposes recent
accelerometer/gyroscope impact evidence over the existing trusted Bluetooth
connection. Coincident cues can trigger a 10-second cancellable countdown.

## Setup (Windows)

1. Close the old dashboard. In your existing THIRDEYE checkout, run
   `git pull origin main`. Existing fire/smoke model files are not changed.
2. Run `BUILD_RELAY_APP.cmd` (Android SDK/JDK and Gradle must be installed).
   Install the newly built APK on the phone; the build prints its output path.
3. Set your consenting trusted contact; allow phone, SMS, and location access,
   enable automatic emergency calls, and start the Bluetooth Relay service.
4. Run `RUN_WEBSITE.cmd`. Connect the phone using the outgoing COM port; start
   monitoring. Securely mount the camera and phone.
5. In Relay App Connection, explicitly arm **Crash SOS**. A working accelerometer
   and gyroscope, fresh sensor responses, and ready emergency relay are required.
   A 10-second cancellation banner appears for coincident motion indications.
   If not cancelled and a fresh relay remains available, a single request is
   queued for the saved primary trusted contact, using the original call and GPS
   SMS workflow. Check the phone log for the actual outcome.

Camera motion alone produces a local advisory. Old Relay APKs remain compatible
with chest SOS but cannot arm crash SOS. Each crash arm permits at most one
dispatch; cancelling or stopping monitoring disarms it. A stale sensor response,
camera processing failure, or disconnected relay cannot be treated as a crash.
The original chest arm and 10-second chest trigger remain separate. Slump
remains local only. No images are sent and there is no synthetic FPS.

## Test safely

`python -m unittest test_crash_detection test_phone_readiness test_emergency_sender`.
The tests use synthetic timestamps and mocks; they do not call or text anyone.
Do not create a collision, drop a device, or induce unsafe driving to test.
Replay safe recorded footage and simulated sensor events in a test environment.
No real-world detection accuracy, crash sensitivity, response latency or phone
delivery guarantee has been established. Some collisions may produce no
usable camera movement, and ordinary motion can produce misleading cues.
A lost or obscured camera can prevent notification altogether. Never rely on
this prototype in place of certified vehicle safety or emergency systems.
