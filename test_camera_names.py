import sys
import unittest
from unittest.mock import patch
from types import SimpleNamespace
from camera_io import named_cameras, open_camera
from test_camera_io import Capture, cv

class CameraNamesTests(unittest.TestCase):
    @patch('camera_io.sys.platform','win32')
    def test_encoded_directshow_indices(self):
        mock=SimpleNamespace(enumerate_cameras=lambda backend:[SimpleNamespace(index=700,name='Integrated Camera'),SimpleNamespace(index=701,name='HD USB Camera')])
        with patch.dict(sys.modules,{'cv2_enumerate_cameras':mock}):
            result=named_cameras(SimpleNamespace(CAP_DSHOW=700,CAP_MSMF=1400))
        self.assertEqual([(x['id'],x['index'],x['name']) for x in result],[(700,0,'Integrated Camera'),(701,1,'HD USB Camera')])
    @patch('camera_io.sys.platform','win32')
    def test_msmf_fallback(self):
        mock=SimpleNamespace(enumerate_cameras=lambda backend:[] if backend==700 else [SimpleNamespace(index=1401,name='USB Camera')])
        with patch.dict(sys.modules,{'cv2_enumerate_cameras':mock}):
            result=named_cameras(SimpleNamespace(CAP_DSHOW=700,CAP_MSMF=1400))
        self.assertEqual(result[0]['backend'],1400);self.assertEqual(result[0]['index'],1)
    @patch('camera_io.sys.platform','win32')
    def test_missing_optional_library(self):
        with patch.dict(sys.modules,{'cv2_enumerate_cameras':None}):
            self.assertEqual(named_cameras(SimpleNamespace(CAP_DSHOW=700,CAP_MSMF=1400)),[])
    @patch('camera_io.sys.platform','win32')
    @patch('camera_io.time.sleep')
    def test_named_camera_never_silently_changes_backend(self,_):
        a=Capture(False); b=Capture(reads=[(True,SimpleNamespace(size=1))]); c=Capture(False)
        with self.assertRaises(RuntimeError):open_camera(cv({700:a,1400:b,0:c}),0,preferred=700,strict=True)
        self.assertTrue(a.released);self.assertFalse(b.released)
