# Action rules and limits

Timings below are prototype defaults chosen for the requested demo, not certified driving limits. Hold actions continuously; gaps over 0.5 sec, face loss and face calibration reset the action timers/counters. Warnings clear when their condition clears; rolling-count warnings clear when enough events leave the window. Head angle default is 25 degrees, relative to face calibration.

| Visible evidence | Trigger | Display and sound |
| --- | --- | --- |
| Two clearly visible hands outside the marked wheel area | 0.7 sec | Hold the steering wheel; warning popup and double tone |
| Two hands visible, exactly one outside wheel area | 10 sec | Keep both hands on wheel; warning |
| Both visible hands near the face | 0.5 sec | Keep view clear; warning |
| Hand near chest, shoulders visible | 3 sec | Are you okay? prompt; no medical diagnosis |
| Head away from neutral by more than configured angle | 3 sec default | Look ahead; warning |
| Three distinct head-turn episodes in 10 sec | Each turn lasts at least 0.25 sec; return forward between episodes | Focus on driving; warning |
| Repeated hand-to-mouth motion | First five approaches allowed; sixth in rolling 60 sec warns. Each approach lasts 0.3 sec and hand withdraws between approaches | Avoid eating while driving; motion-based warning, NOT food identification |
| Cell phone detected near a visible hand in driver's region | 0.6 sec | Put phone away; stronger alternating critical sound |
| Same phone near side of face | 0.6 sec | Possible phone call; critical sound. Does not hear or prove a call |
| Bottle/cup detected near mouth and visible hand | 1.2 sec | Possible drinking; advisory popup/sound. No speed reading or automatic slowing |
| Existing prolonged eye closure | Existing configured delay; emergency DEMO after sustained closure | Eye warning / urgent demo |

## How evidence is obtained

- MediaPipe face, hand and pose landmark models are pretrained and bundled.
- EfficientDet-Lite0 int8 pretrained object model identifies cell phone, bottle and cup candidates. Score threshold 0.45, object sampling target about 5 Hz; boxes older than 0.35 sec are discarded. These are detector scores, not verified action probabilities.
- All action decisions combine spatial regions and elapsed time. They do not establish medical status, physical steering grip, gaze fixation, actual drinking/eating, or phone-call audio.
- A phone/bottle sitting in the background does not qualify without a nearby visible hand and location in the driver region. A hand near the face alone does not become a phone detection.
- Clothes adjustment is not a dedicated warning. If it matches another sustained pose pattern it may still cause a false positive; test and tune the camera setup.
- Camera position, lighting, occlusion, object size and detector misses can prevent correct recognition. A single-person, seated frontal camera demo is the intended scope. Performance with passengers or real road conditions is not validated.

## Sources and bundled model

- Object detector: https://developers.google.com/edge/mediapipe/solutions/vision/object_detector
- Official weights: https://storage.googleapis.com/mediapipe-models/object_detector/efficientdet_lite0/int8/1/efficientdet_lite0.tflite
- Landmark models and download URLs: setup_model.py. Upstream model/software licenses apply.

## Demo sequence

After face calibration and wheel selection: keep two hands in region; lift both; return; lift one for 10 sec; turn head for 3 sec; do three separate head turns within 10 sec; bring hands near face; hold hand near chest; do six separate hand-to-mouth cycles; then try a real visible phone, phone near ear, and bottle near mouth. Repeat the same neutral actions to find false positives. Test while seated, never while driving.
