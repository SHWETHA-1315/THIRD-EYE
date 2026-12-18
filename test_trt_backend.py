import unittest
from unittest.mock import Mock, patch
from trt_backend import Detector

class DetectorTests(unittest.TestCase):
    def test_disabled(self):
        with patch.dict('os.environ', {'THIRD_EYE_TRT':'0'}):
            pt=Mock(); d=Detector('missing.pt',0,pt); d.predict('frame'); pt.predict.assert_called_once(); self.assertEqual(d.backend,'PyTorch CUDA')
    def test_missing_engine(self):
        with patch.dict('os.environ', {'THIRD_EYE_TRT':'1'}):
            pt=Mock(); d=Detector('missing.pt',0,pt); self.assertEqual(d.backend,'PyTorch CUDA')
    def test_engine_exception(self):
        with patch.dict('os.environ', {'THIRD_EYE_TRT':'0'}):
            pt=Mock(); d=Detector('missing.pt',0,pt); d.active=Mock(); d.active.predict.side_effect=RuntimeError('bad engine'); d.backend='TensorRT FP16'; d.predict('frame'); self.assertEqual(d.backend,'PyTorch CUDA'); pt.predict.assert_called_once()
    def test_cpu(self):
        with patch.dict('os.environ', {'THIRD_EYE_TRT':'1'}):
            d=Detector('missing.pt','cpu',Mock()); self.assertEqual(d.backend,'PyTorch CPU')
if __name__=='__main__': unittest.main()
