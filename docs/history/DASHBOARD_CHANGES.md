# THIRD EYE UI merge — 15 December 2026

- Replaced the prior dashboard layout with the supplied Figma THIRD EYE design: cream surfaces, orange action buttons, deep-green header, Manrope-first typography, live camera/readings, driver identification, activity/history, connection panels, alert categories and the four monitoring feature groups.
- Preserved the existing local camera/AI backend, `/api/status`, `/frame.jpg`, model status, report export, alert thresholds, 31 sound toggles, wheel-area calibration, face consent flow, Bluetooth relay and telemetry Black Box.
- Added a token-protected local registered-driver name list for the Figma **View Drivers** control. No face embeddings are exposed by this endpoint.
- Kept unavailable readings as Unknown/— rather than fabricating a result.
- Added Figma-exported alert waveform and live-status assets to `static/assets`.

## Figma design tokens

- Deep green header: `#062919`
- Page background: `#FFF6EC`
- Card surface: `#FBEADD`
- Primary action orange: `#B85605`
- Status green: `#14994D`
- Divider: `#E3D1BD`
- Text / muted text: `#171D1B` / `#5D5A53`
- Typeface: Manrope (with Segoe UI/system fallback when the laptop is offline).

## R2 — date/time, camera names and warning indicators
- Separate date and 12-hour time in IST (Asia/Kolkata), refreshed every second.
- Automatically enumerate named Windows cameras at startup; Refresh rescans when monitoring is stopped. SETUP_WINDOWS.cmd installs the optional cv2-enumerate-cameras package. DirectShow names/indices are preferred; Media Foundation is tried when DirectShow enumeration is unavailable. Manual camera indices remain available if enumeration fails. A detected name does not guarantee a working video stream; Start must obtain frames.
- Fatigue condition and active warning status are independently displayed; low fatigue does not suppress phone, rest-break, or other warnings. Fatigue display bands: 0–34 normal, 35–64 elevated, 65–84 high, 85–100 critical. These are heuristic UI classifications, not medical or safety certification. Unknown/stale readings remain unknown.
- Refreshed face-analysis FPS and latency boxes. No model weights or underlying detection/alert thresholds changed.
- Validation: 90 Python unit/API tests, 38 JavaScript checks and inline script syntax checks passed. Native Windows webcam enumeration, live inference and SMS relay remain unverified. Browser navigation was blocked in the development environment. Test while stationary.
