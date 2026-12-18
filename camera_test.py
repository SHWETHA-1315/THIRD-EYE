"""Independent webcam test; no AI models or browser required. Run while stationary."""
import argparse
import cv2
from camera_io import open_camera

p=argparse.ArgumentParser()
p.add_argument('--camera',type=int,default=0)
a=p.parse_args()
cap,frame,backend=open_camera(cv2,a.camera)
print(f'Camera {a.camera} opened using backend {backend}: {frame.shape[1]}x{frame.shape[0]}',flush=True)
print('Press Q or Esc to close the preview before opening the dashboard.',flush=True)
try:
    while True:
        cv2.imshow('THIRD EYE - camera-only test',cv2.flip(frame,1))
        if cv2.waitKey(1)&255 in (ord('q'),27): break
        if cv2.getWindowProperty('THIRD EYE - camera-only test',cv2.WND_PROP_VISIBLE)<1: break
        ok,frame=cap.read()
        if not ok or frame is None: raise RuntimeError('Camera stopped returning frames')
finally:
    cap.release()
    cv2.destroyAllWindows()
