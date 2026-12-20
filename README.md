# THIRD EYE
**Offline-first AI driver monitoring and experimental emergency response | Working proof of concept**

THIRD EYE combines camera-based driver monitoring, local alerts and an Android emergency relay. It is designed to explore safer driving and faster trusted-contact notification without requiring a cloud AI service during monitoring.

**Current implementation:** R25 Windows dashboard + R21 Android Relay.  
**Theme:** Emergency Care that Saves Crash Victims — pre-crash risk warnings and experimental post-event notifications.

> **Research prototype:** Not a certified driver-assistance, medical, crash-detection or emergency-dispatch system. Test while stationary with consenting participants and simulated events. Never rely on the PoC during real driving or a real emergency.

## Downloads

| Package | Download |
| --- | --- |
| Latest source package (ZIP) | [THIRD-EYE-Source.zip](https://github.com/SHWETHA-1315/THIRD-EYE/releases/latest/download/THIRD-EYE-Source.zip) |
| Latest Android Relay (debug APK) | [THIRD-EYE-Relay.apk](https://github.com/SHWETHA-1315/THIRD-EYE/releases/latest/download/THIRD-EYE-Relay.apk) |
| File integrity | [SHA256SUMS.txt](https://github.com/SHWETHA-1315/THIRD-EYE/releases/latest/download/SHA256SUMS.txt) |
| Latest tested release | [GitHub Releases](https://github.com/SHWETHA-1315/THIRD-EYE/releases/latest) |
| Current Git source (alternative ZIP) | [Download main branch ZIP](https://github.com/SHWETHA-1315/THIRD-EYE/archive/refs/heads/main.zip) |
| Android build fallback | [Successful CI build / APK artifact](https://github.com/SHWETHA-1315/THIRD-EYE/actions/runs/50605307418) |

Release assets are published by CI after the automated dashboard checks, Android unit tests and APK signature verification pass. If a new release is still building, use the alternative source ZIP and the successful Actions artifact (sign-in and extraction may be required; artifacts expire). The APK is debug-signed; a differently signed installed build may have to be uninstalled first, which erases its saved configuration. The ZIP is source plus bundled earbud checkpoint fragments, **not** a preinstalled offline Windows executable. Initial model/dependency setup needs internet.

## Problem and novelty

- Fatigue, distracted driving and unsafe cabin behaviours can go unnoticed until risk increases.
- A buckle or other sensor alone may not confirm the actual visible behaviour. Visual cues complement hardware sensing rather than proving compliance.
- THIRD EYE locally analyses several visual indicators in a single dashboard and provides audible/visual warnings.
- An opt-in phone relay explores emergency notifications using existing Bluetooth, phone sensors and available GPS/mobile service.

## How it works

```mermaid
flowchart TD
    A[Driver-facing camera] --> B[Local frame capture and AI]
    B --> C[Face, eye, head, hand and behaviour cues]
    B --> D[Fire and visible smoke model]
    C --> E[Risk state and live dashboard]
    D --> E
    E --> F[Local visual and audible warnings]
    B --> G[Experimental camera motion cue]
    H[Android accelerometer and gyroscope] --> I[Bluetooth serial relay]
    G --> J[Coincidence and readiness checks]
    I --> J
    J --> K[Opt-in crash SOS and cancellable countdown]
    C --> L[Opt-in sustained chest gesture SOS]
    K --> M[Paired Android phone]
    L --> M
    M --> N[Trusted-contact call request and GPS SMS]
```

1. **Capture:** the selected camera supplies live frames to the Windows dashboard.
2. **Analyse:** local landmark, object and behaviour models produce visual cues, with asynchronous workers for selected detectors.
3. **Alert:** the risk/alert logic updates the dashboard and local sound; live FPS and latency are measured, not simulated.
4. **Emergency relay:** the explicitly armed chest-gesture or experimental crash path requests a call and SMS through the paired phone when readiness checks pass.
5. **Notify:** the phone uses configured contact, permissions, SIM/mobile service and available location. If recent coordinates are unavailable, the SMS can still contain the reason; check actual delivery on the phone.

## Features and current scope

| Feature | Current PoC |
| --- | --- |
| Driver fatigue | Eye closure, blink count/duration, yawning, PERCLOS, head posture and fatigue trends |
| Driver distraction | Possible phone use, off-road gaze/head turns, eating/drinking cues and hand-position cues |
| Cabin safety | Seat-belt visual cues; smoking, visible smoke and fire alerts; earbud detection |
| Live dashboard | Camera preview, state/score, risk graph, actual FPS, latency and session history; local face registry where configured |
| Emergency gesture | Sustained hand-near-chest cue for 10 seconds when armed; not a diagnosis |
| Crash SOS | Experimental camera-motion plus fresh phone accelerometer/gyroscope evidence; 10-second cancellable countdown, one dispatch per arm |
| Android relay | Bluetooth serial, readiness checks, trusted-contact call request and GPS/Maps SMS |
| Offline processing | Local AI after required setup; mobile service is still needed for outbound calls/SMS |

R25 includes the original approved earbud checkpoint reconstructed from 37 tracked fragments and verified by SHA-256, 960 input size, full-frame and crop fallback, CPU fallback, and two independent positive frames for warning confirmation. Seat-belt direction classification supports optional custom training; community weights are a fallback. Optional detectors may be unavailable until their models are installed. Camera interpretation is probabilistic and may miss events.

## Quick start — Windows

**Requirements:** Windows 10/11, 64-bit Python 3.12 recommended, a built-in/USB camera, initial internet access, and a compatible Android phone for optional relay. Node.js is useful for JS tests; Android SDK 35/JDK 17 are needed only to build the APK. NVIDIA GPU acceleration is optional.

### Option A — ZIP

1. Download the source ZIP above and extract **all files** into a new folder.
2. Close previous THIRD EYE dashboard instances.
3. Double-click `RUN_WEBSITE.cmd` in the extracted project root.
4. Wait for first-run dependency installation, model downloads and checksum verification. Open the local dashboard URL printed by the launcher.
5. Select the camera, calibrate while stationary and start monitoring. Check model status before demonstrating optional features.

### Option B — Git

```powershell
git clone https://github.com/SHWETHA-1315/THIRD-EYE.git
cd THIRD-EYE
.\RUN_WEBSITE.cmd
```

To update an existing clean checkout, close the dashboard, run `git pull origin main`, then relaunch. No Apache or external web server is necessary. The dashboard is served locally by `web_app.py`.

**Troubleshooting:** use `SETUP_WINDOWS.cmd` if initial setup fails, `TEST_CAMERA.cmd` to check camera access and `CHECK_EARBUD_MODEL.cmd` to verify the earbud checkpoint. Keep the console output when reporting errors. If required models fail checksum verification, rerun setup with internet. An existing custom earbud checkpoint is preserved rather than silently overwritten.

## Android Relay — setup and operation

1. Install the current R21 debug APK from Downloads. Pair phone and PC through Bluetooth.
2. On the phone, select the paired laptop, configure a **consenting trusted contact**, enable automatic calling only for a controlled test, save settings and start the relay service.
3. Grant the required nearby-device, phone, SMS and location permissions. Enable location and configure a default SMS SIM.
4. In the PC dashboard, select the outgoing Bluetooth COM port and connect. Confirm readiness rather than relying only on Bluetooth's connected status.
5. While stationary, explicitly enable the relevant SOS option. The chest cue and crash SOS are separate. Crash SOS needs a securely mounted phone, supported sensors and fresh sensor responses; cancel countdown if the indication is false.
6. Confirm actual call/SMS results on the phone. A queued request is not proof of delivery.

Do not create collisions, drop equipment, generate smoke/fire or send test alerts to public emergency services. Use simulated/recorded sensor evidence.

Build from source with `BUILD_RELAY_APP.cmd` or see [Android Relay instructions](relay-android-source/README.md). Android 8.0+ (API 26) is the declared minimum.

## Technology and models

| Layer | Implementation |
| --- | --- |
| Camera and local server | Python, OpenCV, HTTP server |
| Face, hands and pose | MediaPipe landmark models |
| Behaviour/object cues | EfficientDet-Lite0, community SafeDrive model, trained earbud checkpoint |
| Fire/smoke and seat belt | ONNX Runtime, optional custom models |
| UI | HTML, CSS, JavaScript |
| Connectivity | PySerial, Bluetooth serial; Android Java relay |
| Build and verification | GitHub Actions, Gradle, Python unittest, Node.js |

`setup_all_models.py` installs/checks the manifest in `models/MODEL_MANIFEST.json`. The approved earbud model is reconstructed locally from `model-assets/earbud/`; training photographs and datasets are not published. Other manifest weights are downloaded from the documented external sources during setup. Optional custom training weights must be supplied separately and validated. See [model source](MODEL_SOURCE.md), [fire/smoke training](FIRE_SMOKE_TRAINING.md), [seat-belt training](SEATBELT_R23_TRAINING.md). Review upstream licenses, dataset terms and consent requirements before redistribution.

## Validation and road safety impact

The [R25 CI run](https://github.com/SHWETHA-1315/THIRD-EYE/actions/runs/50605307418) passed dashboard mock/synthetic checks, Android unit tests, APK assembly and signature verification. CI release publishing requires both existing check jobs to pass. These checks **do not** establish camera accuracy, real-world crash sensitivity or actual Bluetooth/GPS/call/SMS delivery.

```powershell
.\.venv\Scripts\python.exe -m unittest -v test_crash_detection test_phone_readiness test_emergency_sender test_seatbelt_classifier
node test_action_dashboard.js
node test_unified_alarm.js
```

| Target outcome | Proposed measurement |
| --- | --- |
| Safer driver behaviour | Labelled test clips: precision/recall; risk-event rates before/after |
| Timely warnings | Trigger latency, alert acknowledgement and recovery time |
| Improved cabin safety | Seat-belt, phone, smoke/fire and earbud detection accuracy |
| Faster emergency notification | Simulated trigger-to-call/SMS time and successful delivery rate |
| Offline reliability | Actual FPS, median/P95 processing latency and tests with network disabled after setup |
| Reduced false alarms | False positives per test session or simulated trip |

No project-wide validated accuracy, response-time guarantee or crash reduction result is published. Record actual setup and test conditions when reporting results.

## Deployment and future roadmap

Current hardware: an existing Windows laptop, driver-facing camera and optional Android phone. The intended next phase is a compact embedded edge-AI enclosure with higher-quality camera and ESP32-based sensor interface, followed by controlled pilot trials with transport/logistics operators. Future vehicle-control concepts (automatic braking/parking, safe emergency stopping) require OEM partnerships, automotive-grade engineering and independent safety validation; they are **not implemented** in this PoC. No certified commercial price or bill of materials has been established.

## Repository guide

| File / directory | Purpose |
| --- | --- |
| `RUN_WEBSITE.cmd`, `SETUP_WINDOWS.cmd` | One-click Windows setup and launch |
| `web_app.py`, `static/` | Local dashboard and monitoring orchestration |
| `engine.py`, `risk.py`, `driving.py`, `advanced.py` | Monitoring and risk logic |
| `earbuds.py`, `behaviour_model.py`, `seatbelt_classifier.py`, `fire_smoke_model.py` | Visual detector modules |
| `crash_detection.py`, `emergency_cues.py`, `phone_link.py` | Experimental SOS and relay |
| `models/`, `model-assets/`, `setup_all_models.py` | Model manifest, bundled fragments and installer |
| `relay-android-source/` | Android app, Gradle wrapper and relay tests |
| `test_*.py`, `test_*.js` | Automated tests |
| `docs/history/` | Superseded revision notes (reference only) |

Additional guides: [Crash SOS](CRASH_SOS_R20.md) · [Action rules](ACTION_RULES.md) · [Controlled demo](JUDGES_DEMO.md) · [Android Relay](relay-android-source/README.md).

## Safety and privacy

Use a consenting participant and trusted contact. Do not publish identifiable video, face embeddings, phone numbers or GPS records. No vehicle actuator, ambulance dispatch, hospital selection or verified medical diagnosis is implemented. Safe driving practices and certified emergency systems take precedence.
