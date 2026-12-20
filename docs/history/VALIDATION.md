HISTORICAL NOTES — R15 supersedes previous relay behavior. See R15_CHANGES.txt.

# Validation for the action-alert package

Completed in Linux/Python 3.12:

- 53 Python unit/HTTP tests: existing face timing, gestures, action timers, repeated cycles, negative cases, wheel validation and authenticated API responses.
- 11 JavaScript dashboard state checks.
- 11 JavaScript popup/status/region-coordinate/sound-scheduling checks using a simulated DOM and audio context.
- All four real pretrained models loaded; blank-image inference executed for face, hand, pose and object detection.
- Full Monitor camera worker executed with five synthetic blank frames through the four real models, metric/status assembly and JPEG generation. This checks integration, not action-recognition accuracy.
- Python and JavaScript syntax, HTML nesting, archive integrity checked.

Not completed:

- Live webcam recognition accuracy, actual phone/bottle/gesture recall, false-alert rates or end-to-end latency on the target Windows laptop.
- Actual speaker loudness or sound quality. Audio scheduling was checked programmatically.
- Rendered browser testing: Chromium binaries were absent and browser download was blocked (HTTP 403). No screenshot or visual acceptance test is claimed.
- Windows batch launchers were reviewed, not executed.

No dataset was supplied or recorded and no new model training was performed. The bundled pretrained models plus spatial/temporal rules implement the requested prototype. Run ACTION_RULES.md cases on the target laptop and record misses/false alerts before judging performance. This package is preparation/reference; competition work must follow the onsite-development rules.

Update 2 adds a visible build label, auto-port launch, version endpoint, wrong-build check, and explicit sound test. All Python/JavaScript checks were rerun after these changes. Live webcam/Windows/audio/browser-rendering limits still apply.

## T3-02 dashboard update

The current package passed 53 Python tests, 22 JavaScript checks, and targeted simulated checks for camera discovery, observed action labels, report retention, and per-alert buzzer selection. Physical Windows webcam and speaker verification remains pending. The current build reuses the four bundled pretrained models and adds observation logic. Custom training requires labelled driver-action footage.

## R9 adaptive FPS target update (2026-12-16)

- Updated measured 20–38 FPS governor floor and retained the 38 FPS ceiling to the main camera-analysis loop.
- Requests 38 FPS from the camera where supported and caps faster analysis loops at 38.
- Sustained sub-25 FPS triggers adaptive face-input scaling (640 → 480 → 416 px), smaller preview encoding, and slower optional detector sampling with freshness expiry.
- Recovery to full detail is gradual after sustained FPS >=29.
- Dashboard shows actual measured FPS and a live target status; it does not clamp or invent FPS values.
- Added six focused FPS governor tests. Full Python test discovery: 117 tests passed. JavaScript syntax check, Python compilation, and ZIP integrity check passed.
- Actual FPS floor and detection accuracy still require a live test on the target Windows laptop/camera. A 25 FPS minimum cannot be guaranteed if camera hardware, thermal limits, CPU load, or inference time cannot sustain it.

## R10 alarm and owner-relay update (2026-12-16)

- Removed the Target FPS badge; header displays actual measured Face Analysis FPS and Face Latency only.
- Dashboard displays measured FPS only. Internal adaptive scheduling remains a controller; no FPS value is fabricated or clamped for display.
- Added live monitoring waveform below Driver Identification (explicitly not a heart-rate measurement).
- Moved Alarm Settings directly below Relay App Connection.
- Added opt-in owner SMS alerts for new warning/critical events through the paired phone.
- Yawn: two beeps; eye closure: three-beep repeating alert; phone: repeated alert; dual earbuds: repeat every 3 seconds; one-hand warning after 1.5 seconds; both hands away: critical.
- Anonymous driver snapshots are stored locally after explicit face-identification opt-in, then transferred over acknowledged Bluetooth chunks to the updated companion app private gallery when owner alerts are enabled. No MMS/WhatsApp/SMS image attachment is sent.

- R10 test run: 121 Python unit/API/protocol tests passed; 12 JavaScript dashboard-state checks and 12 popup/status/region/sound checks passed; 3 inline JS blocks and 195 unique HTML IDs validated. Android APK compilation and hardware testing remain pending because Android SDK and target devices are not available in this environment.
