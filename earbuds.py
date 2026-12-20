"""Experimental custom earbud detector; inference never blocks video capture."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import time
from runtime_config import configure_torch, use_half
from trt_backend import Detector

MODEL_PATH = Path(__file__).resolve().parent / 'models' / 'earbud-best.pt'
MAX_AGE = 3.0


def ear_regions(face, shape):
    height, width = shape[:2]
    left, right = sorted((face[234], face[454]), key=lambda p:p.x)
    span = (right.x-left.x)*width
    if span < 32:
        return None
    regions=[]
    for side, p in ((-1,left),(1,right)):
        x=p.x*width+side*.10*span
        y=p.y*height-.03*span
        half=.34*span
        x1,y1=max(0,int(x-half)),max(0,int(y-half))
        x2,y2=min(width,int(x+half)),min(height,int(y+half))
        regions.append((x1,y1,x2,y2) if x2-x1>15 and y2-y1>15 else None)
    return regions


def classify_boxes(boxes, regions):
    """Associate at most one detection per screen side using its centre."""
    hits=[False,False]
    for x1,y1,x2,y2 in boxes:
        x,y=(x1+x2)/2,(y1+y2)/2
        candidates=[]
        for i,r in enumerate(regions):
            if r and r[0]<=x<=r[2] and r[1]<=y<=r[3]:
                cx,cy=(r[0]+r[2])/2,(r[1]+r[3])/2
                candidates.append(((x-cx)**2+(y-cy)**2,i))
        if candidates:
            hits[min(candidates)[1]]=True
    return hits


class EarbudMonitor:
    def __init__(self):
        self.executor=ThreadPoolExecutor(max_workers=1)
        self.model=None
        self.device=None
        self.inference_ms=None
        self.pending=None
        self.epoch=0
        self.last_visible=False
        self.last_submit=0
        self.submit_interval=.30
        self.last_at=0
        self.streak=0
        self.side_streak=[0,0]
        self.sides=[False,False]
        self.status='Starting trained earbud model'

    def __enter__(self): return self
    def __exit__(self,*args): self.executor.shutdown(wait=False,cancel_futures=True)

    def predict(self,frame,regions):
        import numpy as np
        if self.model is None:
            self.device=configure_torch()
            from ultralytics import YOLO
            self.model=Detector(MODEL_PATH,self.device,YOLO(str(MODEL_PATH)))
        # Crop each ear independently: small earbuds are easily lost in full-frame resize.
        inference_begin=time.monotonic()
        sides=[False,False]
        for i,region in enumerate(regions):
            if region is None: continue
            x1,y1,x2,y2=region
            crop=np.ascontiguousarray(frame[y1:y2,x1:x2,::-1])
            if min(crop.shape[:2])<16: continue
            result=self.model.predict(source=crop,imgsz=640,conf=.25,verbose=False,device=self.device,half=use_half(self.device))[0]
            sides[i]=len(result.boxes)>0
        self.inference_ms=round((time.monotonic()-inference_begin)*1000,1)
        return sides

    def update(self,now,rgb,regions,frontal=True):
        if not MODEL_PATH.is_file():
            self.status='Trained model missing from models folder'
            return False
        visible=regions is not None and any(regions)
        if not visible:
            if self.last_visible: self.epoch+=1
            self.streak=0
            self.side_streak=[0,0]
            self.sides=[False,False]
        self.last_visible=visible
        if self.pending is not None and self.pending.done():
            future,self.pending=self.pending,None
            try: sides=future.result()
            except Exception as e:
                self.status='Earbud detector offline: '+str(e)
                self.streak=0
                self.side_streak=[0,0]
                self.sides=[False,False]
                return False
            if visible and self.job_epoch==self.epoch and now-self.last_submit<=MAX_AGE:
                self.sides=sides
                self.side_streak=[n+1 if hit else 0 for n,hit in zip(self.side_streak,sides)]
                self.streak=min(self.side_streak)
                self.last_at=now
        if now-self.last_at>MAX_AGE:
            self.streak=0
            self.side_streak=[0,0]
            self.sides=[False,False]
        if visible and self.pending is None and now-self.last_submit>=self.submit_interval and not self.status.startswith('Earbud detector offline'):
            self.last_submit=now
            self.job_epoch=self.epoch
            self.job_frontal=frontal
            self.pending=self.executor.submit(self.predict,rgb.copy(),regions)
        if not visible:
            self.status='Face not clear enough for earbud tracking'
        elif self.model is None:
            self.status='Loading trained earbud model'
        elif self.streak>=2:
            self.status='Both earbuds detected — remove before driving'
        elif max(self.side_streak)>=2:
            self.status='Single earbud detected'
        elif any(self.sides):
            self.status='Possible earbud — confirming'
        else:
            self.status='Scanning; no confirmed earbud detection'
        return visible and self.streak>=2
