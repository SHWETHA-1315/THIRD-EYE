"""Independent, offline driver-torso classifier. Unknown never means unfastened."""
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import math
import time

ROOT=Path(__file__).resolve().parent
MODEL=ROOT/'models'/'seatbelt_custom.onnx'
LABELS={'belt_ltr','belt_rtl','no_belt','unknown'}
SIZE=224

def crop_square(frame,region):
    import cv2
    import numpy as np
    if region is None:return None
    h,w=frame.shape[:2]
    x1,y1,x2,y2=region
    l,t,r,b=int(x1*w),int(y1*h),int(x2*w),int(y2*h)
    l,t,r,b=max(0,l),max(0,t),min(w,r),min(h,b)
    if r-l<64 or b-t<64:return None
    crop=frame[t:b,l:r]
    scale=min(SIZE/crop.shape[1],SIZE/crop.shape[0])
    nw,nh=max(1,round(crop.shape[1]*scale)),max(1,round(crop.shape[0]*scale))
    resized=cv2.resize(crop,(nw,nh),interpolation=cv2.INTER_AREA if scale<1 else cv2.INTER_LINEAR)
    out=np.full((SIZE,SIZE,3),114,dtype=np.uint8)
    x,y=(SIZE-nw)//2,(SIZE-nh)//2
    out[y:y+nh,x:x+nw]=resized
    return out

def interpret(scores,labels,threshold=.80,margin=.15):
    """Return (belt state, diagnosis, orientation). Require a clear class prediction."""
    if len(scores)!=len(labels) or set(labels)!=LABELS or not all(math.isfinite(float(x)) for x in scores):
        return None,'Invalid classifier output',None
    rank=sorted(range(len(scores)),key=lambda i:float(scores[i]),reverse=True)
    k=rank[0];confidence=float(scores[k])
    if confidence<threshold or confidence-float(scores[rank[1]])<margin:
        return None,'Uncertain belt view',None
    name=labels[k]
    if name=='unknown':return None,'Obscured / ambiguous belt view',None
    if name=='no_belt':return False,'Possible unfastened',None
    return True,'Appears fastened', 'Upper-left to lower-right' if name=='belt_ltr' else 'Upper-right to lower-left'

def load_session(path):
    import onnxruntime as ort
    metadata=json.loads(path.with_suffix('.json').read_text(encoding='utf-8'))
    labels=metadata['labels']
    if len(labels)!=4 or set(labels)!=LABELS or metadata.get('imgsz')!=SIZE:
        raise ValueError('Invalid seat belt model metadata')
    if hashlib.sha256(path.read_bytes()).hexdigest()!=metadata.get('sha256'):
        raise ValueError('Seat belt model checksum mismatch')
    options=ort.SessionOptions();options.intra_op_num_threads=2;options.inter_op_num_threads=1
    session=ort.InferenceSession(str(path),sess_options=options,providers=['CPUExecutionProvider'])
    return session,labels

def predict_crop(session,crop):
    import numpy as np
    pixels=np.ascontiguousarray(crop[:,:,::-1].transpose(2,0,1)[None],dtype=np.float32)/255.
    result=session.run(None,{session.get_inputs()[0].name:pixels})[0]
    return np.asarray(result).reshape(-1).tolist()

class SeatbeltMonitor:
    def __init__(self,path=MODEL):
        self.path=Path(path);self.session=None;self.labels=None;self.executor=ThreadPoolExecutor(max_workers=1)
        self.future=None;self.submitted=-100.;self.sample_at=-100.;self.result=(None,'Awaiting model',None);self.error=None
    def __enter__(self):return self
    def __exit__(self,*args):self.executor.shutdown(wait=True,cancel_futures=True)
    @property
    def installed(self):return self.path.is_file() and self.path.with_suffix('.json').is_file()
    def _predict(self,crop):
        if self.session is None:self.session,self.labels=load_session(self.path)
        return interpret(predict_crop(self.session,crop),self.labels)
    def update(self,now,frame,region):
        if not self.installed:return None,'Custom seat belt model not installed',None,False
        if self.future is not None and self.future.done():
            try:self.result=self.future.result();self.sample_at=self.submitted
            except Exception as exc:self.error=str(exc);self.result=(None,'Custom seat belt model error',None)
            self.future=None
        if self.error:return None,'Custom belt model error: '+self.error,None,False
        if region is None:return None,'Show driver shoulders / chest',None,False
        if self.future is None and now-self.submitted>=.55:
            crop=crop_square(frame,region)
            if crop is None:return None,'Show more of driver chest',None,False
            self.submitted=now;self.future=self.executor.submit(self._predict,crop)
        if now-self.sample_at<=1.4:return (*self.result,True)
        return None,'Waiting for custom belt inference',None,False
