"""Pinned community weights, offline inference, no automatic download at runtime."""
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import hashlib
import time
from runtime_config import configure_torch, use_half
from trt_backend import Detector
from seatbelt import BELT_CLASSES, belt_evidence

MODEL_PATH = Path(__file__).resolve().parent / 'models' / 'driver_behaviour.pt'
MODEL_URL = 'https://huggingface.co/raj5517/safedrive-model/resolve/main/yolo_safedrive.pt'
SHA256 = '9a46d477e85b2a42ba976976d0b2bca4f0ec3fe787ea24095d957bc0d14e3215'
LABELS = {'cigarette':'cigarette','seatbelt_on':'seatbelt_fastened','seatbelt_off':'seatbelt_unfastened'}
MAX_AGE = 1.0


def verified(path):
    try:
        with Path(path).open('rb') as f:
            return hashlib.file_digest(f,'sha256').hexdigest() == SHA256
    except OSError:
        return False


def class_map(names):
    names = names if isinstance(names,dict) else dict(enumerate(names))
    found = {int(k):LABELS[str(v).strip().lower()] for k,v in names.items() if str(v).strip().lower() in LABELS}
    if set(found.values()) != set(LABELS.values()):
        raise ValueError('Checkpoint does not contain all required cigarette and seatbelt classes')
    # Phone is an optional extra class; legacy smoking/seatbelt requirements stay.
    found.update({int(k):'cell phone' for k,v in names.items() if str(v).strip().lower() in ('phone','cell phone')})
    return found


def load_model(path=MODEL_PATH):
    if not verified(path):
        raise ValueError('Missing or unverified SafeDrive weights; run DOWNLOAD_DRIVER_MODEL.cmd')
    from ultralytics import YOLO
    model = YOLO(str(path))
    return model, class_map(model.names)


class BehaviourMonitor:
    def __init__(self, path=MODEL_PATH):
        self.path = path
        self.executor = ThreadPoolExecutor(max_workers=1)
        self.future = None
        self.model = None
        self.device = None
        self.inference_ms=None
        self.labels = None
        self.boxes = []
        self.sample_at = None
        self.submit_at = -100
        self.submit_interval = .75
        self.max_age = MAX_AGE
        self.error = None
        self.status = 'Waiting for model' if path.is_file() else 'Model missing: run DOWNLOAD_DRIVER_MODEL.cmd'
    def __enter__(self): return self
    def __exit__(self,*args): self.executor.shutdown(wait=True,cancel_futures=True)
    def predict(self, frame, torso_region=None):
        if self.model is None:
            self.device = configure_torch()
            self.model,self.labels = load_model(self.path)
            self.model = Detector(self.path, self.device, self.model)
        inference_begin=time.monotonic()
        def detect(image, classes, threshold=.5):
            result=self.model.predict(image,imgsz=640,conf=.45,classes=classes,verbose=False,device=self.device,half=use_half(self.device))[0]
            detections=result.boxes.cpu()
            return [{'label':self.labels[int(cls)],'score':float(conf),'box':coords,'custom':True}
                    for cls,conf,coords in zip(detections.cls.tolist(),detections.conf.tolist(),detections.xyxyn.tolist())
                    if int(cls) in self.labels and float(conf)>=(.45 if self.labels[int(cls)]=='cell phone' else threshold)]
        boxes=detect(frame,list(self.labels))
        state,reason=belt_evidence(boxes,torso_region)
        # A small belt may be missed in the wide image. Retry only the driver's
        # upper-body crop, only when the full image gave no reliable belt box.
        if torso_region and state is None and reason=='No reliable belt detection':
            h,w=frame.shape[:2]
            x1,y1,x2,y2=torso_region
            pad=.12*(x2-x1)
            l=max(0,int((x1-pad)*w));r=min(w,int((x2+pad)*w))
            top=max(0,int((y1-.25*(y2-y1))*h));bottom=min(h,int(y2*h))
            if r-l>=64 and bottom-top>=64:
                crop=frame[top:bottom,l:r]
                ids=[i for i,label in self.labels.items() if label in BELT_CLASSES]
                for box in detect(crop,ids,.55):
                    if box['label'] not in BELT_CLASSES:
                        continue
                    a,b,c,d=box['box']
                    box['box']=[(l+a*(r-l))/w,(top+b*(bottom-top))/h,(l+c*(r-l))/w,(top+d*(bottom-top))/h]
                    box['source']='torso_crop'
                    boxes.append(box)
        self.inference_ms=round((time.monotonic()-inference_begin)*1000,1)
        return boxes
    def update(self, now, frame, torso_region=None):
        if self.future is not None and self.future.done():
            try:
                self.boxes = self.future.result()
                self.sample_at = self.submit_at
            except Exception as exc:
                self.error = str(exc); self.boxes=[]; self.sample_at=None
            self.future = None
        if self.error:
            self.status = 'Model error'; return [],False
        if not self.path.is_file():
            self.status = 'Model missing: run DOWNLOAD_DRIVER_MODEL.cmd'; return [],False
        if self.future is None and now-self.submit_at>=self.submit_interval:
            self.submit_at=now
            self.future=self.executor.submit(self.predict,frame.copy(),torso_region) if torso_region is not None else self.executor.submit(self.predict,frame.copy())
        fresh = self.sample_at is not None and 0 <= now-self.sample_at <= self.max_age
        self.status = 'Ready' if fresh else 'Loading / awaiting fresh inference'
        return (list(self.boxes) if fresh else []),fresh
