"""One camera reader and one latest-frame slot; never build a processing backlog."""
import threading
import time
from collections import deque

class LatestCapture:
    def __init__(self, cap, first_frame, clock=time.monotonic):
        self.cap=cap; self.clock=clock; self.condition=threading.Condition()
        self.stopped=threading.Event(); self.frame=first_frame
        self.captured_at=clock(); self.sequence=1; self.consumed=0
        self.recent=deque(maxlen=180); self.recent.append(self.captured_at)
        self.dropped=0; self.error=None; self.done=False; self.read_ms=0.
        self.worker=threading.Thread(target=self._run,name='camera-latest',daemon=True)
        self.worker.start()
    def _run(self):
        failures=0
        try:
            while not self.stopped.is_set():
                begin=self.clock(); ok, frame=self.cap.read(); now=self.clock()
                if not ok or frame is None or not frame.size:
                    failures+=1
                    if failures>=6: raise RuntimeError('Camera stopped providing frames. Restart monitoring.')
                    self.stopped.wait(.08);continue
                failures=0
                with self.condition:
                    if self.sequence>self.consumed:self.dropped+=1
                    self.frame=frame;self.captured_at=now
                    self.read_ms=(now-begin)*1000;self.sequence+=1
                    self.recent.append(now)
                    while self.recent and now-self.recent[0]>5:self.recent.popleft()
                    self.condition.notify_all()
        except Exception as exc:
            with self.condition:self.error=str(exc)
        finally:
            try:self.cap.release()
            finally:
                with self.condition:self.done=True;self.condition.notify_all()
    def read(self, timeout=2.):
        deadline=self.clock()+timeout
        with self.condition:
            while self.sequence<=self.consumed and not self.done and not self.stopped.is_set():
                remaining=deadline-self.clock()
                if remaining<=0:raise RuntimeError('Timed out waiting for a fresh camera frame')
                self.condition.wait(remaining)
            if self.error:raise RuntimeError(self.error)
            if self.sequence<=self.consumed:raise RuntimeError('Camera capture stopped')
            self.consumed=self.sequence
            return self.frame,self.captured_at,self.sequence,self.dropped,self.read_ms
    def metrics(self):
        with self.condition:
            span=self.recent[-1]-self.recent[0] if len(self.recent)>1 else 0
            return {'delivered_fps':round((len(self.recent)-1)/span,2) if span>0 else 0.,'captured_frames':self.sequence,'dropped_frames':self.dropped}
    def close(self):
        self.stopped.set()
        with self.condition:self.condition.notify_all()
        # Only the reader calls release(), so shutdown cannot race a native read.
        self.worker.join(timeout=3.)
