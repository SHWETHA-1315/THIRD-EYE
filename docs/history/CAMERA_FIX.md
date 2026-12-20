# Camera fix – 13 December 2026

The previous SafeDrive build had a hard-coded older frontend build check, so the dashboard rejected its own backend status. The HTML now receives the build identifier from the server. The core monitoring and optional SafeDrive model remain separate.

1. Close old dashboard consoles (Ctrl+C), old tabs and other webcam apps. Extract this ZIP into a new folder.
2. Run `SETUP_WINDOWS.cmd` for a new installation, then `RUN_WEBSITE.cmd`. Use the newly opened localhost tab.
3. Under Available Cameras, choose Camera 0 or another detected index; Start monitoring. If scanning finds no camera, you can try an index manually.
4. Camera-only diagnostics: close the server, run `TEST_CAMERA.cmd`, enter the camera index, and close the preview with Q or Esc before restarting the dashboard.
5. On Windows 11, open Settings > Privacy & security > Camera. Enable Camera access and Let desktop apps access your camera. Check the hardware privacy shutter and test in the Windows Camera app, then close it.
6. If camera-only preview works but the dashboard fails, copy the visible error and traceback from the server console. A failed optional SafeDrive download no longer blocks the core setup.

Windows capture tries DirectShow, Media Foundation and automatic backends. Camera opens are verified by actual frames. The UI shows capture or model errors rather than a generic idle state. This package is a prototype; no live camera or driving safety validation was possible in the build environment.

Validation: 72 Python unit tests (including mocked camera backends and HTTP build consistency), 24 JavaScript state checks, JS syntax check. Physical Windows webcam verification still required.
