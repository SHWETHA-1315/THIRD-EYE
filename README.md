# THIRD EYE — R19

**Offline-first, camera-based driver monitoring and alerting prototype.**

THIRD EYE analyzes camera frames and visual driver cues locally, presents live monitoring metrics and warnings, and can communicate with a paired Android relay app.

## Features

- Eye closure, blink counts, PERCLOS, yawning, gaze and head posture indicators
- Fatigue score, driver identification, live risk graph and actual processing FPS/latency
- Possible phone use, smoking, earbuds, hand position and other behavior cues
- **R18 fire / visible smoke:** offline full-frame YOLOv8n ONNX inference for flame and smoke, including still visual examples. Face visibility is not required. Separate smoke reminder and fire warning, with an explicitly limited visual fallback if weights are unavailable.
- Configurable unified warning sounds
- Bluetooth/COM-port Android relay with a chest-gesture-only, opt-in trusted-contact call and location SMS workflow

## Windows dashboard setup

1. Clone this repository.
2. Copy the `models/` weight files from the original THIRD EYE R17 project ZIP into the repository's `models/` directory. This source repository does not redistribute the model binaries. See [model notes](#model-files).
3. Run `OPEN_NEW_DASHBOARD.cmd` (or first run `SETUP_WINDOWS.cmd`). The launcher repairs missing core models and attempts one-time setup of the new fire/smoke ONNX model and runtime. Internet is needed for first-time setup. To retry manually run `SETUP_FIRE_SMOKE.cmd`.
4. Select the camera and start monitoring. Enable Smoking / visible smoke and Fire / flames under Alarm Settings. Smoke has a 3-second beep interval and fire a 1-second interval while active; fire takes the highest priority.
5. For the Android relay, see [relay README](relay-android-source/README.md) and run `relay-android-source/BUILD_RELAY_APP.cmd` on a Windows machine with the Android build tools installed.

After dependencies and models have been installed, camera processing is local. The optional phone relay requires suitable permissions, pairing and mobile service for call/SMS delivery.

## Model files

The original R17 ZIP contains these model artifacts. Place them under `models/` (do not commit private data or model binaries):

- `face_landmarker.task`, `hand_landmarker.task`, `pose_landmarker_lite.task`, `efficientdet_lite0.tflite` — downloadable via `python setup_model.py`
- `driver_behaviour.pt` — see [MODEL_SOURCE.md](MODEL_SOURCE.md) and `DOWNLOAD_DRIVER_MODEL.cmd`
- `earbud-best.pt`, `face_detection_yunet.onnx`, `face_recognition_sface.onnx` — copy from your existing project ZIP

### R18 fire/smoke model
- Export: [tanzfisch/fire-smoke-yolov8n-onnx](https://huggingface.co/tanzfisch/fire-smoke-yolov8n-onnx)
- Upstream: [rabahdev/fire-smoke-yolov8n](https://huggingface.co/rabahdev/fire-smoke-yolov8n), trained on D-Fire, class 0 smoke / class 1 fire, upstream AGPL-3.0.
- The installer checks the published SHA-256 before accepting the ONNX file. The model is not redistributed in this source repository.
- Inference uses a background CPU worker (one thread, sampled every 400 ms). Two independent model results confirm a cue; stale model results are not reused. The visual fallback can flag localized haze changes and flame-like colors, but does not classify static white smoke.
- Camera-only alerts operate even if no person is detected. Test with recorded examples or images on a stationary camera. Do not create smoke or start a fire for testing. No automatic emergency calls or SMS for these new alerts.

Review third-party model and library licenses before distribution.

## Train your own fire/smoke detector

Use `TRAIN_FIRE_SMOKE.cmd --epochs 50 --batch 8 --device 0` for local GPU fine-tuning. This uses a separate training environment, the D-Fire YOLO dataset, a held-out test evaluation, and an automatic verified local ONNX export. The dashboard prefers the locally trained model. See [FIRE_SMOKE_TRAINING.md](FIRE_SMOKE_TRAINING.md) for dataset preparation, custom white-smoke examples and setup instructions. Weights are not committed to GitHub.

## Tests

Run after setting up the Python environment:

```powershell
python -m unittest discover -v
node test_unified_alarm.js
node test_action_dashboard.js
node test_dashboard.js
node test_dashboard_r2.js
```

The R18 tests cover synthetic model outputs, alert state, stale results, and dashboard/alarm logic. The external ONNX checkpoint and real-world camera accuracy have not been independently tested here. Fire or smoke images on a screen may trigger the detector. Steam, fog, bright lights, reflections and orange objects can cause false positives; real hazards can be missed.

## Safety and privacy

This is a student prototype, not a certified driver safety or medical diagnostic system. Do not rely on it to make driving or emergency decisions. Test with a stationary camera and a consenting trusted contact. Camera-based cues are estimates; the chest gesture does not diagnose a cardiac event. Ordinary visual warnings do not call or send SMS. Bluetooth/SMS/GPS delivery requires compatible hardware, permissions, reliable connectivity and validation.

See [START_HERE.md](START_HERE.md), [R16_DASHBOARD_BUILD_FIX.txt](R16_DASHBOARD_BUILD_FIX.txt) and [ACTION_RULES.md](ACTION_RULES.md).
