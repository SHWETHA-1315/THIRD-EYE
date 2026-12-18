"""Bounded asynchronous JPEG generation. At most one in-flight and one latest pending frame."""
import threading
import time

class PreviewWorker:
    def __init__(self, encode, publish):
        self.encode=encode; self.publish=publish; self.cv=threading.Condition()
        self.pending=None; self.closed=False; self.dropped=0; self.encoded=0; self.ms=0.; self.error=None
        self.thread=threading.Thread(target=self._run, name='preview-jpeg', daemon=True); self.thread.start()
    def submit(self, image, captured_at):
        with self.cv:
            if self.closed:return
            if self.pending is not None:self.dropped+=1
            self.pending=(image,captured_at);self.cv.notify()
    def _run(self):
        while True:
            with self.cv:
                self.cv.wait_for(lambda:self.closed or self.pending is not None)
                if self.closed:return
                image,at=self.pending;self.pending=None
            try:
                start=time.monotonic();jpeg=self.encode(image);ms=(time.monotonic()-start)*1000
                if jpeg is not None:self.publish(jpeg,at)
                with self.cv:self.ms=ms;self.encoded+=int(jpeg is not None);self.error=None if jpeg is not None else 'JPEG encoding failed'
            except Exception as exc:
                with self.cv:self.error=str(exc)
    def metrics(self):
        with self.cv:return {'jpeg_ms':round(self.ms,1),'encoded':self.encoded,'dropped':self.dropped,'error':self.error}
    def close(self):
        with self.cv:self.closed=True;self.pending=None;self.cv.notify_all()
        self.thread.join()
    def __enter__(self):return self
    def __exit__(self,*args):self.close()
