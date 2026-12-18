import unittest
from threading import Event
from preview_worker import PreviewWorker
class PreviewTests(unittest.TestCase):
    def test_overwrites_pending_frame(self):
        started=Event();release=Event();done=Event();published=[]
        def encode(value):
            if value==1:started.set();release.wait(2)
            return bytes([value])
        def publish(value,at):
            published.append((value,at))
            if at==3:done.set()
        with PreviewWorker(encode,publish) as worker:
            worker.submit(1,1);self.assertTrue(started.wait(1))
            worker.submit(2,2);worker.submit(3,3);release.set()
            self.assertTrue(done.wait(1));self.assertEqual(worker.metrics()['dropped'],1)
        self.assertEqual(published,[(b'\x01',1),(b'\x03',3)])
    def test_error_does_not_stop_next_encode(self):
        from time import sleep
        done=Event()
        def encode(value):
            if value==1:raise RuntimeError('test error')
            return b'ok'
        with PreviewWorker(encode,lambda *_:done.set()) as worker:
            worker.submit(1,1)
            for _ in range(100):
                if worker.metrics()['error']:break
                sleep(.01)
            self.assertIn('test error',worker.metrics()['error'])
            worker.submit(2,2);self.assertTrue(done.wait(1))
