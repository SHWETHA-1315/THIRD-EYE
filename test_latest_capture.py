import queue
import threading
import unittest
from types import SimpleNamespace
from latest_capture import LatestCapture

class Camera:
    def __init__(self):self.frames=queue.Queue();self.released=False
    def read(self):
        try:return True,self.frames.get(timeout=.05)
        except queue.Empty:return False,None
    def release(self):self.released=True

class LatestFrameTests(unittest.TestCase):
    def test_reader_replaces_backlog_and_returns_only_new_frames(self):
        cap=Camera();reader=LatestCapture(cap,SimpleNamespace(size=1,value=0))
        try:
            cap.frames.put(SimpleNamespace(size=1,value=1))
            cap.frames.put(SimpleNamespace(size=1,value=2))
            with reader.condition:
                self.assertTrue(reader.condition.wait_for(lambda:reader.sequence>=3,timeout=1))
            frame,at,seq,dropped,read_ms=reader.read()
            self.assertEqual(frame.value,2);self.assertEqual(seq,3)
            self.assertGreaterEqual(dropped,2)
            cap.frames.put(SimpleNamespace(size=1,value=3))
            frame,_,newseq,_,_=reader.read()
            self.assertEqual(frame.value,3);self.assertGreater(newseq,seq)
            self.assertGreater(at,0)
        finally:reader.close()
        self.assertTrue(cap.released)
    def test_frame_failure_is_explicit_not_previous_frame_reuse(self):
        cap=Camera();reader=LatestCapture(cap,SimpleNamespace(size=1))
        reader.read()
        with self.assertRaisesRegex(RuntimeError,'fresh camera frame'):
            reader.read(timeout=.01)
        reader.close()
        self.assertTrue(cap.released)
    def test_close_unblocks_waiting_consumer(self):
        cap=Camera();reader=LatestCapture(cap,SimpleNamespace(size=1));reader.read()
        reader.close()
        with self.assertRaises(RuntimeError):reader.read()
