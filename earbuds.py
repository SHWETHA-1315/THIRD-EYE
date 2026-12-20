"""Local trained earbud detector; asynchronous, single or dual earbud confirmation."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import math
import time
from runtime_config import configure_torch

MODEL_PATH = Path(__file__).resolve().parent / 'models' / 'earbud-best.pt'
MODEL_SIZE = 960  # checkpoint training resolution, not a 640px TensorRT engine
CONFIDENCE = .20
MAX_AGE = 5.0
CONFIRM_FRAMES = 2

def ear_regions(face, shape):
    height,width=shape[:2]
    left,right=sorted((face[234],face[454]),key=lambda p:p.x)
    span=(right.x-left.x)*width
    if span<24:return None
    mid=(left.x+right.x)*width/2
    regions=[]
    for side,p in ((-1,left),(1,right)):
        x=p.x*width+side*.10*span;y=p.y*height
        x1=max(0,int(x-.46*span));x2=min(width,int(x+.46*span))
        if side<0:x2=min(x2,int(mid))
        else:x1=max(x1,int(mid))
        y1=max(0,int(y-.65*span));y2=min(height,int(y+.60*span))
        regions.append((x1,y1,x2,y2) if x2-x1>=12 and y2-y1>=12 else None)
    return regions

def classify_boxes(boxes,regions):
    """Associate each predicted centre with one driver ear, not background objects."""
    hits=[False,False]
    for x1,y1,x2,y2 in boxes:
        x,y=(x1+x2)/2,(y1+y2)/2
        candidates=[]
        for i,r in enumerate(regions):
            if r and r[0]<=x<=r[2] and r[1]<=y<=r[3]:
                cx,cy=(r[0]+r[2])/2,(r[1]+r[3])/2
                candidates.append(((x-cx)**2+(y-cy)**2,i))
        if candidates:hits[min(candidates)[1]]=True
    return hits

def head_crop(regions,shape):
    """Keep face/ear context; the checkpoint was trained on full images."""
    valid=[r for r in regions if r]
    if not valid:return None
    h,w=shape[:2]
    l,t,r,b=min(q[0] for q in valid),min(q[1] for q in valid),max(q[2] for q in valid),max(q[3] for q in valid)
    pad=max(12,int(.18*max(r-l,b-t)))
    return max(0,l-pad),max(0,t-pad),min(w,r+pad),min(h,b+pad)

def confirmed_alert(count):
    if count not in (1,2):return None
    return {'code':'BOTH_EARBUDS' if count==2 else 'SINGLE_EARBUD','severity':'WARNING','priority':130 if count==2 else 125,
            'message':('Both earbuds detected. Remove before driving.' if count==2 else 'AirPod / earbud detected. Remove before driving.'),
            'seconds':0,'object_only':True}

class EarbudMonitor:
    def __init__(self):
        self.executor=ThreadPoolExecutor(max_workers=1)
        self.model=None;self.device=None;self.backend=None;self.inference_ms=None
        self.pending=None;self.epoch=0;self.last_visible=False
        self.last_submit=-1e9;self.submit_interval=.45;self.last_at=-1e9
        self.side_streak=[0,0];self.sides=[False,False];self.streak=0
        self.status='Starting trained earbud model';self.error=None;self.retry_at=0
        self.confirmed_count=0
    def __enter__(self):return self
    def __exit__(self,*args):self.executor.shutdown(wait=False,cancel_futures=True)
    def clear(self):
        self.side_streak=[0,0];self.sides=[False,False];self.streak=0;self.confirmed_count=0
    def _load(self):
        if self.model is not None:return
        from ultralytics import YOLO
        self.device=configure_torch()
        self.model=YOLO(str(MODEL_PATH),task='detect')
        names=self.model.names
        labels=names.values() if isinstance(names,dict) else names
        if not any(str(label).lower().strip()=='earbud' for label in labels):
            self.model=None
            raise ValueError('Wrong checkpoint: expected class earbud')
        self.backend='PyTorch CPU' if str(self.device)=='cpu' else 'PyTorch CUDA'
    def _boxes(self,bgr):
        # Recover from CUDA/driver incompatibility; keep actual model, never fake hits.
        try:
            result=self.model.predict(source=bgr,imgsz=MODEL_SIZE,conf=CONFIDENCE,verbose=False,device=self.device,half=False)[0]
        except Exception:
            if str(self.device)=='cpu':raise
            self.device='cpu';self.backend='PyTorch CPU fallback'
            result=self.model.predict(source=bgr,imgsz=MODEL_SIZE,conf=CONFIDENCE,verbose=False,device='cpu',half=False)[0]
        if result.boxes is None:return []
        names=result.names
        coords=result.boxes.xyxy.cpu().tolist();classes=result.boxes.cls.cpu().tolist()
        return [box for box,cls in zip(coords,classes) if str(names[int(cls)]).lower().strip()=='earbud']
    def predict(self,frame,regions):
        import numpy as np
        self._load()
        before=time.monotonic()
        # Original full frame first (matches training context); enlarge head for small buds
        # only if neither side was detected. One worker; no blocking face loop.
        bgr=np.ascontiguousarray(frame[:,:,::-1])
        sides=classify_boxes(self._boxes(bgr),regions)
        crop=head_crop(regions,bgr.shape)
        if not any(sides) and crop:
            l,t,r,b=crop
            if r-l>=24 and b-t>=24 and (r-l)*(b-t)<.85*bgr.shape[0]*bgr.shape[1]:
                boxes=self._boxes(np.ascontiguousarray(bgr[t:b,l:r]))
                sides=classify_boxes([(x1+l,y1+t,x2+l,y2+t) for x1,y1,x2,y2 in boxes],regions)
        self.inference_ms=round((time.monotonic()-before)*1000,1)
        return sides
    def update(self,now,rgb,regions,frontal=True):
        if not MODEL_PATH.is_file():
            self.clear();self.status='Trained model missing: models/earbud-best.pt';return False
        visible=regions is not None and any(regions)
        if not visible:
            if self.last_visible:self.epoch+=1
            self.clear()
        self.last_visible=visible
        if self.pending is not None and self.pending.done():
            future,self.pending=self.pending,None
            try:
                sides=future.result();self.error=None
                if visible and self.job_epoch==self.epoch and now-self.last_submit<=MAX_AGE:
                    self.sides=sides
                    self.side_streak=[n+1 if hit else 0 for n,hit in zip(self.side_streak,sides)]
                    self.streak=min(self.side_streak);self.last_at=now
            except Exception as e:
                self.error=str(e);self.retry_at=now+4;self.clear()
        if now-self.last_at>MAX_AGE:self.clear()
        if visible and rgb is not None and self.pending is None and now-self.last_submit>=self.submit_interval and now>=self.retry_at:
            self.last_submit=now;self.job_epoch=self.epoch
            self.pending=self.executor.submit(self.predict,rgb.copy(),regions)
        self.confirmed_count=sum(n>=CONFIRM_FRAMES for n in self.side_streak) if visible else 0
        if not visible:self.status='Ear area not visible — face camera'
        elif self.error:self.status='Earbud model error: '+self.error
        elif self.model is None:self.status='Loading trained earbud model'
        elif self.confirmed_count==2:self.status='Both earbuds detected'
        elif self.confirmed_count==1:self.status='AirPod / earbud detected (1)'
        elif any(self.sides):self.status='Possible earbud — confirming'
        else:self.status='Scanning; no confirmed earbud detection'
        # Legacy return is dual detection; caller uses confirmed_count for single/dual alerts.
        return self.confirmed_count==2
