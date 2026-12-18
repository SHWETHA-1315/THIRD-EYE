import tempfile
import unittest
from pathlib import Path
import numpy as np
from face_registry import FaceRegistry

class FaceRegistryListTests(unittest.TestCase):
    def test_lists_only_registered_names(self):
        with tempfile.TemporaryDirectory() as folder:
            registry=FaceRegistry(folder)
            registry.path.mkdir(parents=True)
            np.savez_compressed(registry.path/'sample.npz',name='Test Driver',embedding=np.array([0.1,0.2],dtype=np.float32))
            self.assertEqual(registry.list_registered(),['Test Driver'])

if __name__=='__main__': unittest.main()

class RegistryConcurrencyTests(unittest.TestCase):
    def test_status_never_waits_for_recognition_and_disable_is_immediate(self):
        import threading
        with tempfile.TemporaryDirectory() as folder:
            registry=FaceRegistry(folder);registry.enabled=True
            entered=threading.Event();release=threading.Event()
            def inference():
                with registry.lock:entered.set();release.wait(2)
            worker=threading.Thread(target=inference);worker.start()
            try:
                self.assertTrue(entered.wait(1))
                result=registry.snapshot()
                self.assertTrue(result['busy']);self.assertTrue(result['enabled'])
                registry.enabled=False
                self.assertFalse(registry.snapshot()['enabled'])
                self.assertIsNone(registry.snapshot()['name'])
            finally:release.set();worker.join()
