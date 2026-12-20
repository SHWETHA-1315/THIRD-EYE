# Implementation notes

web_app.py captures local webcam frames, applies optional low-light gamma correction, and runs MediaPipe Face/Hand/Pose Landmarker and EfficientDet-Lite0 object detection. No cloud calls occur at runtime.

engine.py retains calibrated EAR, MAR, head pose, observed-window PERCLOS and the heuristic fatigue score. driving.py extracts spatial signals from fresh landmarks/object boxes and applies temporal action rules. gestures.py retains the legacy chest/face gesture display; driving.py controls the new warning thresholds and popups.

Data flow: webcam -> model landmarks/boxes -> face quality + calibrated metrics -> temporal action rules -> active alerts sorted by priority -> local HTTP status/frame endpoints -> browser popup, state labels, audio and manual report export.

Phone detection requires an object detection near a visible hand in the driver's region; a hand alone is insufficient. Possible-call status adds side-of-face position. Bottle/cup near mouth and hand supports possible-drinking status. Repeated hand-to-mouth motion is deliberately labeled as a pattern, not food recognition.

The user marks a normalized wheel rectangle. Visible palm/wrist overlap estimates hand placement. Missing hands are unknown, never assumed off the wheel. Face loss/calibration and processing gaps reset temporal rules. Stored completed head/mouth episodes use rolling time windows. Model errors, partial occlusion and another person entering frame can still cause false readings; no driver identity association is implemented.

Only current-frame boxes or boxes no more than 0.35 seconds old are used. Object detector inference is requested at most once per 0.2 seconds. Overall throughput depends on all four models and the CPU; there is no guaranteed frame rate. Inference time includes the models run on that frame. The browser frame refresh rate is separate from the processing-loop FPS.

An HTTP session token protects POSTs; server listens on 127.0.0.1. There is no login or remote/mobile camera stream. Wheel area is kept in memory and resets at each camera start. Report export is manual JSON containing signals and event history, not video.

This package uses pretrained weights and rules; it does not contain a newly trained action classifier. See ACTION_RULES.md, MODEL_MANIFEST.json and VALIDATION.md.
