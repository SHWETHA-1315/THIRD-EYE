# THIRD EYE — Road Safety PoC (R25 Dashboard + R21 Relay)

**Offline-first, camera-based driver monitoring and experimental crash-alert prototype.**

THIRD EYE is a Windows desktop proof of concept that analyses a live camera feed for visual indicators associated with driver fatigue and distraction. It presents monitoring metrics and warnings locally. An optional Android relay communicates with the desktop over Bluetooth/serial and can send a trusted-contact call/SMS workflow when the relevant feature is explicitly armed and the phone is configured.

> **Prototype status and safety:** THIRD EYE is a student research prototype, not a certified driver-assistance, crash-detection, medical, or emergency-response system. Do not rely on it while driving or in a real emergency. Its crash SOS path is experimental and has no established real-world detection accuracy, sensitivity, response-time guarantee, or delivery guarantee. Demonstrations and tests must be performed while stationary, with consenting contacts and simulated/recorded inputs.

## Latest paired release

R25 restores the original trained earbud checkpoint input resolution (960), full-frame inference with head-context crop fallback, CPU fallback for incompatible CUDA, independent single/dual confirmation and an explicit earbud warning. The original user-approved earbud checkpoint is included as binary fragments in Git and is automatically reconstructed and checked against its SHA256. No training photographs or dataset are included. Run CHECK_EARBUD_MODEL.cmd to verify model load/inference, or CHECK_EARBUD_MODEL.cmd --image "path-to-photo.jpg" for a real image diagnostic. Two independent positive frames are required for a driver earbud warning. Camera accuracy must be tested on actual footage; no guarantee.

R24/R21 adds outgoing COM-port discovery, PING-only retries, explicit paired-laptop selection, per-ear cropped inference, independent fire and smoke notifications, and continuous in-session location updates for opt-in SOS. SMS contains the reason, available recent Maps location and call request status; if location is unavailable the reason still goes out, without invented coordinates. Real hardware validation remains necessary.

- Dashboard: R25 (R24 relay/hazards and R23 seat-belt pipeline preserved), including seat-belt warning and the optional four-class directional seat-belt training pipeline (both diagonal directions, no belt, unknown). The custom ONNX model must be trained and validated before use; the existing community model is the fallback. See [SEATBELT_R23_TRAINING.md](SEATBELT_R23_TRAINING.md).
- Android: R21 Relay, including accelerometer/gyroscope evidence for the experimental crash-SOS protocol. Download the signed debug APK from the **THIRD-EYE-Relay-APK** artifact on the [GitHub Actions build page](https://github.com/SHWETHA-1315/THIRD-EYE/actions/workflows/build-relay.yml). Extract the artifact archive before installing. Existing installations signed with another debug key may require uninstalling first (settings are erased).
- Start the dashboard on Windows with `RUN_WEBSITE.cmd`. Dependencies and pinned models are installed automatically. First run needs internet; subsequent verified runs work offline. No ZIP extraction or Apache server is needed. Keep training images, private recordings, contact data and additional custom checkpoints out of Git.
- Automated checks cover mocked/synthetic crash fusion, relay readiness, emergency packets, seat-belt classification logic, dashboard alerts, and the Android build/signature. They do not exercise real sensors, road crashes, calls or SMS delivery.

## Quick start (Windows PowerShell)

```powershell
cd "$env:USERPROFILE\THIRD-EYE"
git pull origin main
.\RUN_WEBSITE.cmd
```

For a new installation, clone this repository first. Install 64-bit Python 3.12 if no supported Python is present. The launcher opens a new local URL. Optional model download failures are reported rather than silently claimed as working.

## 1. Theme and problem

**Proposed hackathon alignment: Theme 03 — Emergency Care that Saves Crash Victims**, with an important distinction: the current project is primarily a *pre-crash driver-monitoring PoC* plus an *experimental post-event alert path*. It does not yet provide a validated ambulance-dispatch or hospital-triage system.

Driver fatigue and distraction can reduce a driver's ability to respond to changing road conditions. If a road incident occurs, delayed notification can also delay assistance. THIRD EYE explores two connected questions:

1. Can camera-based cues associated with fatigue or distraction be surfaced to the driver as timely warnings?
2. Can an opt-in, paired-phone prototype forward an experimental incident indication to a trusted contact?

The project is intended for research, demonstration and further validation. It does not claim to prevent every crash or guarantee rescue.

## 2. Solution overview

THIRD EYE provides:

- Local camera-based indicators for eye closure, blink count, PERCLOS, yawning, gaze and head posture.
- A fatigue score, driver identification, live risk graph, actual processing FPS and latency indicators.
- Visual behaviour cues such as possible phone use, smoking, earbuds and hand position.
- Fire/visible-smoke visual alerts using an optional YOLOv8n ONNX model.
- An optional Bluetooth/COM-port Android relay for configured trusted-contact workflows.
- An experimental R20 crash-SOS path using desktop camera-motion indications together with recent phone accelerometer/gyroscope evidence. When armed and configured, coincident cues can start a cancellable countdown before a single relay request is queued.

**Intended users:** researchers, student teams, road-safety demonstrators and evaluators testing driver-monitoring concepts in controlled stationary conditions.

## 3. How it works

### High-level architecture

```text
Laptop camera
    |
    v
Frame capture and preprocessing
    |
    +--> Face / eye / head / hand / behaviour cues
    |          |
    |          v
    |     Fatigue and behaviour state
    |          |
    |          v
    |     Dashboard metrics + local warnings
    |
    +--> Fire / visible-smoke model (optional)
    |          |
    |          v
    |     Separate visual warning
    |
    +--> Camera-motion indication (experimental)
               |
               +----------------------+
                                      |
Android phone sensors                 |
(accelerometer + gyroscope)           |
    |                                 |
    v                                 v
Bluetooth / serial relay <--- coincidence and readiness checks
    |
    v
Cancellable countdown
    |
    v
Opt-in trusted-contact call / location SMS request
```

### Processing notes

- Camera frames are analysed on the Windows computer after initial dependency/model setup; core camera processing is intended to operate offline.
- The dashboard reports measured processing performance; values depend on the computer, camera, resolution, enabled models and scene.
- Fire/smoke inference uses an ONNX model in a background CPU worker. The README and training notes describe its limitations and model provenance.
- R20 crash SOS is experimental: camera motion alone is only a local advisory. The crash path requires coincident motion indications, fresh phone-sensor evidence, an armed feature and a ready relay. It uses a cancellable countdown and is limited to one dispatch per arm.
- The Android relay requires Bluetooth pairing, compatible app version, permissions, trusted-contact configuration, mobile service and location availability. A Bluetooth connection alone does not prove call/SMS readiness.

More implementation details: [CRASH_SOS_R20.md](CRASH_SOS_R20.md), [ACTION_RULES.md](ACTION_RULES.md), [FIRE_SMOKE_TRAINING.md](FIRE_SMOKE_TRAINING.md), and [relay Android README](relay-android-source/README.md).

## 4. Setup and run

### Requirements

- Windows 10/11 computer.
- Built-in or USB camera.
- Python environment compatible with the pinned project dependencies.
- Android phone for optional relay testing.
- Bluetooth serial connection / outgoing COM port for the relay.
- Android SDK/JDK/Gradle only if building the Android app from source.

### Desktop dashboard

1. Clone the repository:
   ```powershell
   git clone https://github.com/SHWETHA-1315/THIRD-EYE.git
   cd THIRD-EYE
   ```
2. Create and activate a virtual environment:
   ```powershell
   py -3.11 -m venv .venv
   .\.venv\Scripts\Activate.ps1
   python -m pip install --upgrade pip
   pip install -r requirements.txt
   ```
3. Obtain the required model files as described in [Model files](#model-files). Do not assume a clean clone contains every binary weight.
4. Run the project setup/launcher scripts supplied in the repository. The current README documents `SETUP_WINDOWS.cmd`, `OPEN_NEW_DASHBOARD.cmd` and `SETUP_FIRE_SMOKE.cmd`; follow the prompts and check their logs if setup fails.
5. Select the camera and start monitoring. Enable optional visual detectors in Alarm Settings only when their model files are installed.

### Android relay

1. Read [relay-android-source/README.md](relay-android-source/README.md).
2. Build using `BUILD_RELAY_APP.cmd` on a Windows machine with the required Android build tools.
3. Install the generated APK on a test phone, or use the signed debug APK artifact from GitHub Actions (see Latest paired release).
4. Pair the phone with the laptop; select the outgoing COM port in the dashboard.
5. Configure a consenting trusted contact and grant only the permissions required for the test.
6. For R20 experimental Crash SOS, follow [CRASH_SOS_R20.md](CRASH_SOS_R20.md) and explicitly arm the feature. Old relay APKs do not support the R20 crash-SOS protocol.

**Do not test by creating a collision, dropping a device, driving unsafely, creating smoke or starting a fire.** Use recorded footage, images and simulated sensor events in a controlled stationary test.

## 5. Data, models and components

### Software and models

- Python application and Windows launcher scripts.
- OpenCV for camera/frame handling.
- MediaPipe-based face/hand/pose landmark components as configured by the project.
- ONNX Runtime / YOLOv8n-based fire-smoke inference where enabled.
- PySerial for Bluetooth serial communication.
- Android relay source under `relay-android-source/`.

### Model files

The repository README records that several model weights are **not redistributed in this Git repository** and must be obtained separately:

- `face_landmarker.task`, `hand_landmarker.task`, `pose_landmarker_lite.task`, `efficientdet_lite0.tflite` — setup/download instructions are referenced through `setup_model.py`.
- `driver_behaviour.pt` — see [MODEL_SOURCE.md](MODEL_SOURCE.md) and `DOWNLOAD_DRIVER_MODEL.cmd`.
- `earbud-best.pt`, `face_detection_yunet.onnx`, `face_recognition_sface.onnx` — copy from the original project package as documented by the project.
- Fire/smoke ONNX model — source and training details are in [FIRE_SMOKE_TRAINING.md](FIRE_SMOKE_TRAINING.md). The project installer verifies the published SHA-256 before accepting the downloaded model.

Do not upload private, personal or consent-sensitive face data. Review third-party model and library licences before redistribution. The upstream fire/smoke model notes identify D-Fire and an AGPL-3.0 upstream licence; check the source files for current terms.

### Physical components and indicative cost

| Component | Purpose | Cost |
|---|---|---:|
| Windows laptop/PC | Camera processing and dashboard | Existing device; not priced |
| Built-in/USB webcam | Driver-facing visual input | Existing / varies |
| Android phone | Optional sensor and relay endpoint | Existing device; not priced |
| Bluetooth serial link | Desktop-to-phone communication | Depends on device/adapter |

No verified bill of materials or purchase-cost study is currently published. Replace the cost notes with actual purchase receipts/quotes if the hardware is expanded.

### Dataset sources

- Fire/smoke training documentation refers to the D-Fire dataset.
- Other model assets are downloaded or copied according to the individual model setup instructions.
- The repository does not currently publish a complete, versioned, consent-cleared project-wide dataset with a unified train/validation/test split. Do not imply that all detectors were trained on one common dataset.

## 6. Results, tests and limitations

### Tests available in the repository

Run after the dependencies and required model assets are installed:

```powershell
python -m unittest discover -v
node test_unified_alarm.js
node test_action_dashboard.js
node test_dashboard.js
node test_dashboard_r2.js
```

R20-specific tests documented by the project:

```powershell
python -m unittest test_crash_detection test_phone_readiness test_emergency_sender
```

The R20 tests use synthetic timestamps and mocks; they do not place real calls or send real messages. The R18 fire/smoke tests cover synthetic model outputs, alert state, stale results and dashboard/alarm logic. These software tests are not a substitute for independent real-world validation.

### Measured results

No complete, independently reproducible benchmark report is currently included in this repository. Therefore this submission does **not** claim a verified detection accuracy, crash-detection sensitivity, false-alarm rate, end-to-end emergency delivery rate or guaranteed latency.

Record and publish the following before final evaluation:

| Metric | Test method | Result |
|---|---|---|
| Camera FPS | Actual dashboard measurement; specify laptop, camera and resolution | To be measured |
| Processing latency | Record repeated frame timings; report median and P95 | To be measured |
| Fatigue/eye cue performance | Labelled, consented test clips; report precision/recall and false alerts | To be measured |
| Fire/smoke performance | Held-out labelled test set; report per-class precision/recall and confusion matrix | To be measured |
| Crash SOS | Safe recorded video + simulated phone-sensor events; report trigger and false-trigger outcomes | Experimental; not validated |
| Relay delivery | Stationary test with consenting contact; record call/SMS/location success and failures | Device/network dependent |
| Offline operation | Disconnect network after setup and repeat supported local tests | To be verified per feature |

### Known limitations and failure conditions

- Lighting, camera angle, occlusion, eyewear, face position and motion can affect face/eye/hand cues.
- Camera-based cues are estimates, not proof of fatigue, distraction or intent.
- Steam, fog, reflections, bright lights and orange objects can cause fire/smoke false positives; real hazards may be missed.
- The external ONNX checkpoint and real-world camera accuracy have not been independently validated in the current project notes.
- Camera motion and phone inertial sensors can be ambiguous. Some crashes may not create detectable cues; normal road/device motion can create misleading cues.
- A disconnected/stale relay, unavailable GPS fix, denied permissions, poor mobile coverage, SIM configuration or incompatible APK can prevent delivery.
- The prototype does not control the vehicle, dispatch an ambulance, select a hospital or provide medical diagnosis.

## 7. Demo and pitch links

- **Source repository:** https://github.com/SHWETHA-1315/THIRD-EYE
- **Demo video (maximum 2 minutes):** To be added before submission.
- **Pitch deck (PPT/PDF):** To be added before submission.
- **Additional demo instructions:** [JUDGES_DEMO.md](JUDGES_DEMO.md)

Use public, reviewer-accessible links. Do not leave private Drive links or links requiring an access request in the final submission.

## 8. Team and contributions

Add the actual participating members and confirm each contribution before submission. Do not submit placeholder names.

| Team member | Contribution |
|---|---|
| [Member 1 — name] | Project coordination, problem definition and integration |
| [Member 2 — name] | Computer vision and driver-monitoring modules |
| [Member 3 — name] | Dashboard and performance instrumentation |
| [Member 4 — name] | Android relay and Bluetooth integration |
| [Member 5 — name] | Testing, datasets and validation |
| [Member 6 — name] | Documentation, demo and pitch |

Replace the rows with the real team roster and actual work split. Remove unused rows if the team has fewer members.

## Repository map

- `web_app.py` — dashboard application entry point (see launcher instructions).
- `OPEN_NEW_DASHBOARD.cmd`, `SETUP_WINDOWS.cmd` — Windows setup/launch scripts.
- `relay-android-source/` — Android relay source and build instructions.
- `CRASH_SOS_R20.md` — experimental crash-SOS setup and limitations.
- `FIRE_SMOKE_TRAINING.md` — fire/smoke model training and dataset instructions.
- `MODEL_SOURCE.md` — driver model provenance/setup notes.
- `JUDGES_DEMO.md` — controlled demonstration guide.
- `test_*.py`, `test_*.js` — project test scripts.

## Safety, privacy and responsible use

Use only with informed consent. Avoid storing or publishing identifiable camera footage, face embeddings, phone numbers, GPS traces or emergency-contact details. Keep credentials and personal data out of Git. This PoC is not certified for deployment in a moving vehicle and must not replace safe driving practices, certified safety equipment or emergency services.

