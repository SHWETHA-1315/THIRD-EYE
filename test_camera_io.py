import unittest
from unittest.mock import patch
from types import SimpleNamespace
from camera_io import open_camera

class Capture:
    def __init__(self, opened=True, reads=()):
        self.opened=opened; self.reads=iter(reads); self.released=False
    def isOpened(self): return self.opened
    def set(self,*args): pass
    def read(self): return next(self.reads,(False,None))
    def release(self): self.released=True

def cv(captures):
    return SimpleNamespace(CAP_ANY=0,CAP_DSHOW=700,CAP_MSMF=1400,CAP_PROP_FRAME_WIDTH=3,CAP_PROP_FRAME_HEIGHT=4,CAP_PROP_FPS=5,VideoCapture=lambda index,backend:captures[backend])

class CameraTests(unittest.TestCase):
    @patch('camera_io.sys.platform','win32')
    @patch('camera_io.time.sleep')
    def test_fallback_on_no_frames(self,_):
        a=Capture(); b=Capture(reads=[(False,None),(True,SimpleNamespace(size=1))]); c=Capture(False)
        cap,frame,backend=open_camera(cv({700:a,1400:b,0:c}),0,attempts=2)
        self.assertEqual(backend,1400); self.assertTrue(a.released); self.assertFalse(b.released)
    @patch('camera_io.sys.platform','win32')
    @patch('camera_io.time.sleep')
    def test_all_fail_release(self,_):
        caps={i:Capture(False) for i in (700,1400,0)}
        with self.assertRaisesRegex(RuntimeError,'Camera 3 returned no frames'): open_camera(cv(caps),3)
        self.assertTrue(all(c.released for c in caps.values()))
    @patch('camera_io.sys.platform','win32')
    def test_preferred_backend(self):
        a=Capture(reads=[(True,SimpleNamespace(size=1))]); b=Capture()
        _,_,backend=open_camera(cv({700:b,1400:a,0:b}),0,preferred=1400)
        self.assertEqual(backend,1400);self.assertFalse(b.released)
