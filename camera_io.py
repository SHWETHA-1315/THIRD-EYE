"""Camera backend fallbacks; never report an open device as a working camera without a frame."""
import sys
import time


def open_camera(cv2, index, *, stopped=lambda: False, attempts=6, configure=True, preferred=None, strict=False):
    backends = [cv2.CAP_ANY]
    if sys.platform == 'win32':
        backends = [cv2.CAP_DSHOW, cv2.CAP_MSMF, cv2.CAP_ANY]
    if preferred in backends:
        backends.remove(preferred)
        backends.insert(0, preferred)
    if strict and preferred is not None:
        backends = [preferred]
    for backend in backends:
        if stopped(): break
        cap = None
        success = False
        try:
            cap = cv2.VideoCapture(index, backend)
            if not cap.isOpened(): continue
            if configure:
                cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
                cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
                cap.set(cv2.CAP_PROP_FPS, 38)  # Requested ceiling; actual camera FPS is measured, never assumed.
                if hasattr(cv2, 'CAP_PROP_BUFFERSIZE'):
                    cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)  # Some backends ignore this; latest_capture still drains frames.
            for _ in range(attempts):
                if stopped(): break
                ok, frame = cap.read()
                if ok and frame is not None and frame.size:
                    success = True
                    return cap, frame, backend
                time.sleep(.06)
        except Exception:
            pass
        finally:
            if cap is not None and not success: cap.release()
    raise RuntimeError(f'Camera {index} returned no frames. Close Windows Camera, Teams, OBS and other monitoring apps; enable desktop camera access in Windows Settings, then try another camera index.')


def named_cameras(cv2):
    """Use actual OS camera names and backend-specific capture IDs, without opening devices."""
    if sys.platform != 'win32':
        return []
    try:
        from cv2_enumerate_cameras import enumerate_cameras
    except ImportError:
        return []
    for backend in (cv2.CAP_DSHOW, cv2.CAP_MSMF):
        try:
            devices = []
            for info in enumerate_cameras(backend):
                index = int(info.index)
                # OpenCV encodes backend offset when enumerating camera indices.
                local_index = index - backend if index >= backend else index
                if not 0 <= local_index < 100:
                    continue
                devices.append({'id': backend + local_index, 'index': local_index,
                                'backend': backend, 'name': str(info.name or f'Camera {local_index}'),
                                'named': True})
            if devices:
                return devices
        except Exception:
            continue
    return []
