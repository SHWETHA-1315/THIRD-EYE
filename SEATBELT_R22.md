# R22 seat belt camera fix

R21 required both hip landmarks in frame and overlapping a belt box. On common
driver-facing webcams, hips may be outside the frame. R22 uses visible
shoulders and projected chest region, with a face-local upper-body fallback.
The existing verified SafeDrive YOLO model (seatbelt_on / seatbelt_off) runs
on the full frame first. When it returns no matching belt detection, a
bounded driver-torso crop is checked with the same model; coordinates are
translated back into the full frame. Both diagonal belt orientations use
the same detection path. Conflicting labels, low confidence and missing
detections remain unknown rather than being treated as an unfastened belt.

## Setup and stationary test

1. Pull the current main branch. Run `DOWNLOAD_DRIVER_MODEL.cmd` if the
   status says model missing or model verification fails.
2. Run `RUN_WEBSITE.cmd`, start monitoring and complete calibration.
3. Frame the driver's shoulders and chest clearly; hips need not be visible.
4. Check the Live Readings Seat belt state and Alarm Settings. While
   stationary, compare the state wearing and not wearing the belt; confirm
   that obscuring the chest produces unknown rather than an unfastened warning.
   Explicit unfastened evidence sustained for two seconds raises a local
   warning. No call or SMS is triggered by a seat belt detection.

The crop fallback runs in the existing background inference worker; it may
increase secondary inference time. The dashboard continues to report actual
FPS. Automated tests use synthetic geometry and mocked model outputs; real
camera/model accuracy, throughput and both belt orientations have not been
validated on vehicle footage. A camera cannot verify latch engagement.
