# THIRD EYE — R17

**Offline-first, camera-based driver monitoring and alerting prototype.**

THIRD EYE analyzes camera frames and visual driver cues locally, presents live monitoring metrics and warnings, and can communicate with a paired Android relay app.

## Features

- Eye closure, blink counts, PERCLOS, yawning, gaze and head posture indicators
- Fatigue score, driver identification, live risk graph and actual processing FPS/latency
- Possible phone use, smoking, earbuds, hand position and other behavior cues
- **R17 smoke reminder:** experimental localized visual haze detection; cigarette and smoke cues share a single local warning and alarm
- Configurable unified warning sounds
- Bluetooth/COM-port Android relay with a chest-gesture-only, opt-in trusted-contact call and location SMS workflow

## Windows dashboard setup

1. Clone this repository.
2. Copy the `models/` weight files from the original THIRD EYE R17 project ZIP into the repository's `models/` directory. This source repository does not redistribute the model binaries. See [model notes](#model-files).
3. Run `SETUP_WINDOWS.cmd` to install dependencies, then `OPEN_NEW_DASHBOARD.cmd` to start the local dashboard.
4. Select the camera and start monitoring. Enable the Smoking / visible smoke alarm to hear its reminder.
5. For the Android relay, see [relay README](relay-android-source/README.md) and run `relay-android-source/BUILD_RELAY_APP.cmd` on a Windows machine with the Android build tools installed.

After dependencies and models have been installed, camera processing is local. The optional phone relay requires suitable permissions, pairing and mobile service for call/SMS delivery.

## Model files

The original R17 ZIP contains these model artifacts. Place them under `models/` (do not commit private data or model binaries):

- `face_landmarker.task`, `hand_landmarker.task`, `pose_landmarker_lite.task`, `efficientdet_lite0.tflite` — downloadable via `python setup_model.py`
- `driver_behaviour.pt` — see [MODEL_SOURCE.md](MODEL_SOURCE.md) and `DOWNLOAD_DRIVER_MODEL.cmd`
- `earbud-best.pt`, `face_detection_yunet.onnx`, `face_recognition_sface.onnx` — copy from your existing project ZIP

Review third-party model and library licenses before distribution.

## Tests

Run after setting up the Python environment:

```powershell
python -m unittest discover -v
node test_unified_alarm.js
node test_action_dashboard.js
node test_dashboard.js
node test_dashboard_r2.js
```

R17's local test run passed 149 Python tests and the JavaScript dashboard/alarm checks. The smoke cue was validated on synthetic test images, not real camera footage. Steam, fog and reflections can cause false positives; faint or stationary smoke can be missed.

## Safety and privacy

This is a student prototype, not a certified driver safety or medical diagnostic system. Do not rely on it to make driving or emergency decisions. Test with a stationary camera and a consenting trusted contact. Camera-based cues are estimates; the chest gesture does not diagnose a cardiac event. Ordinary visual warnings do not call or send SMS. Bluetooth/SMS/GPS delivery requires compatible hardware, permissions, reliable connectivity and validation.

See [START_HERE.md](START_HERE.md), [R16_DASHBOARD_BUILD_FIX.txt](R16_DASHBOARD_BUILD_FIX.txt) and [ACTION_RULES.md](ACTION_RULES.md).
