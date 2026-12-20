# THIRD EYE R23 - train a directional seat belt model

R23 adds an independent 224x224 torso classifier. It does not require the
SafeDrive behaviour checkpoint to be installed. The old detector remains
the fallback when no new model is installed. The new classifier is offline
ONNX CPU inference in a background worker, with four explicit classes:

- belt_ltr: visible shoulder strap from upper left to lower right of preview (\).
- belt_rtl: visible shoulder strap from upper right to lower left of preview (/).
- no_belt: clearly visible chest with no seat belt worn.
- unknown: ambiguous/occluded, diagonal bag straps or similar confusing cases.

The preview is mirrored; label the direction **as shown**. Train both directions,
dark belts against light and dark clothes, lighting, body sizes and vehicle
interiors. Do not treat a dark clothing line or bag strap as a fastened belt.
A camera estimates appearance only; it cannot establish latch engagement.

## Collect locally with consent; vehicle stationary, engine off

Close the dashboard. Run these separately in PowerShell from the repository.
Choose different recording sessions for each split (different people or trips
and backgrounds where possible). Press 1 / 2 / 3 / 4 to select the class, Space
to save one crop, A to toggle automatic captures (review each saved label),
Q to exit. Use a passenger or stationary setup only. Never drive unbelted.

    .\COLLECT_SEATBELT.cmd --split train --session train-day1
    .\COLLECT_SEATBELT.cmd --split val --session val-day2
    .\COLLECT_SEATBELT.cmd --split test --session test-day3

Repeat with distinct session names. Target 100-200 varied crops per class for
training and 30-50 per class each in validation and test; the script minimum
is 20/5/5 to check the pipeline only, not an accuracy guarantee. Use distinct
people and scenarios in held-out sets, not adjacent console frames. Keep only
correctly labeled crops in each local folder. All four classes are mandatory.
Optional licensed public images can be manually labeled and cropped to match
the collection format: 224x224 letterboxed driver torso, both directions
explicitly reviewed. Do not infer the orientation from bounding-box shape.
A public candidate from Roboflow Universe is seatbelttraining/seatbelt-detection-lb1ec
(CC BY 4.0): https://universe.roboflow.com/seatbelttraining-7yh0f/seatbelt-detection-lb1ec .
Review source, class definitions, consent, license and interior camera domain;
it is not automatically imported or assumed compatible.

## Train and deploy

    .\TRAIN_SEATBELT.cmd --epochs 50 --batch 16 --device 0

Reuses the separate CUDA training environment from the fire/smoke project.
The first run may download the YOLO classification starting checkpoint.
If CUDA runs out of memory, retry batch 8. No dashboard dependency changes.
The exporter verifies ONNX/PyTorch prediction parity and tests independent
held-out data, including worn/unworn false positives at the runtime threshold.
A failed gate does not install a new model. Read seatbelt_validation.json in
training_runs/seatbelt/ for actual metrics and improve your data if needed.

Successful training installs models/seatbelt_custom.onnx and
models/seatbelt_custom.json with its verified checksum and class order.
Restart RUN_WEBSITE.cmd. Live Readings displays belt state and confident
direction; a sustained no_belt prediction triggers the existing local beep
after two seconds. Unknown or stale results cannot create belt warnings.
No SMS/call for belt and no APK update required.

## Suggested one-week work plan

Days 1-3 collect varied stationary clips and review classes; Day 4 train;
Day 5 review confusion matrix and improve challenging examples; Days 6-7
validate on entirely new stationary recordings and measure dashboard FPS.
This is a prototype plan, not a promised trained accuracy or deadline.
All model weights and training data remain local and git-ignored.
