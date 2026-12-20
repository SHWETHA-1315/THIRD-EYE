HISTORICAL NOTES — R15 supersedes previous relay behavior. See R15_CHANGES.txt.

# THIRD EYE — T3-02 monitoring capabilities

This document describes the detector/backend retained under the new Figma THIRD EYE interface. The dashboard is a local prototype; the readings are estimates and are not safety-certified.

## Monitoring scope

- Eye closure, prolonged closure / possible microsleep proxy, blink frequency and duration, PERCLOS, slow blinks and fatigue indicators.
- Yawning and yawn counts, calibrated head pose, head-away timing, gaze proxy, missing-face and image-quality status.
- Phone, food and drink object cues; dual-earbud cues; hand/face/chest proximity; raised-hands and steering-wheel-region checks when the wheel region is configured.
- Torso posture and slumping proxies, repeated head-turn tracking, fatigue trend and recovery observation.
- Session history, India-time telemetry, local SQLite Black Box, CSV/JSON report export and four groups of live feature readings.
- Smoking and seat-belt readings require the optional verified SafeDrive weights. Run `DOWNLOAD_DRIVER_MODEL.cmd` separately if those readings are unavailable; the normal setup script installs Python packages and does not download that optional model. The adapter verifies the expected SHA256 and class labels. Missing, stale, conflicting or cropped belt readings remain Unknown. Smoking is a cigarette-near-mouth proxy, not proof of smoking.

## Camera and calibration

1. Extract the ZIP, run `SETUP_WINDOWS.cmd`, then `RUN_WEBSITE.cmd`.
2. Start monitoring while stationary and look forward with eyes open and mouth relaxed for the 10-second calibration.
3. The camera frame should include the face, shoulders, torso and hands for the applicable detectors.
4. For wheel-area hand-position rules, open Advanced camera setup, click Set wheel area and select two opposite corners of the visible wheel. This is a manually configured image region, not a physical steering-wheel sensor.
5. Camera darkness, blur, occlusion, frame rate and camera angle can cause Unknown readings or false positives. A normal reading does not establish driving safety.

## Alerts and phone relay

- The 31 alert switches control sound only. They do not disable detection or visual warnings. Extra rules, tones, volume and thresholds are under More alert sounds and thresholds.
- Face identification is opt-in and local. Register only with informed consent. Templates, attendance and snapshots are not encrypted; matches can be wrong and require human review.
- The Relay App Connection opens a COM-port dialog for the THIRD EYE Relay app. When connected and explicitly armed, a forward-slump estimate starts a 5-second recovery window; if the driver does not visibly recover, the phone receives an emergency SMS/call request. Actual dialing additionally requires the separate auto-call toggle and CALL_PHONE permission in the phone app. SMS includes the phone's latest available GPS fix. Consent-gated snapshots transfer over Bluetooth; WhatsApp sharing requires the owner to confirm Send.
- The phone relay does not silently send WhatsApp messages. It opens a user-confirmed WhatsApp share with the transferred image and location text. No vehicle braking or steering control is implemented.

## Validation and limitations

Automated Python unit/API tests and JavaScript state/alert checks pass in the build environment. Actual Windows camera operation, live detector accuracy, model startup, FPS/latency, audio, face matching, Bluetooth and phone delivery still need testing on the target laptop and phone. No accuracy percentage or FPS target is guaranteed. This prototype is for stationary testing only and must not be relied on while driving or for emergency response.
