"""Visual fire/smoke prototype. Local asynchronous ONNX inference, no uploads."""
from pathlib import Path
import hashlib
import json
import queue
import threading
import time
import numpy as np

MODEL_PATH = Path(__file__).resolve().parent / 'models' / 'fire-smoke-yolov8n.onnx'
CUSTOM_MODEL_PATH=MODEL_PATH.with_name('fire-smoke-custom.onnx')
CUSTOM_MANIFEST=CUSTOM_MODEL_PATH.with_suffix('.json')
MODEL_URL = 'https://huggingface.co/tanzfisch/fire-smoke-yolov8n-onnx/resolve/main/fire-smoke-yolov8n.onnx'
MODEL_CARD = 'https://huggingface.co/tanzfisch/fire-smoke-yolov8n-onnx'
MODEL_SHA = 'e0f424ebecedd80ba9be95e06d22a68015098762ceecade0eebfd3029a35f48c'
LABELS = ('smoke', 'fire')


def sha256_file(path):
    p=Path(path)
    if not p.is_file():
        return None
    digest = hashlib.sha256()
    with p.open('rb') as f:
        for chunk in iter(lambda: f.read(1024*1024), b''):
            digest.update(chunk)
    return digest.hexdigest()


def verified(path=MODEL_PATH):
    return sha256_file(path)==MODEL_SHA


def custom_model_info(path=CUSTOM_MODEL_PATH, manifest=None):
    p=Path(path);m=Path(manifest) if manifest else p.with_suffix('.json')
    try:
        data=json.loads(m.read_text(encoding='utf-8'))
        if (data.get('schema')!=1 or data.get('size')!=640 or data.get('letterbox')!='center'
            or sorted(data.get('labels',[]))!=['fire','smoke']
            or not p.is_file() or sha256_file(p)!=data.get('sha256')):
            return None
        return data
    except (OSError,TypeError,ValueError):
        return None


def decode_predictions(output, w, h, scale, confidence=(.30, .35), labels=LABELS, pad=(0,0)):
    """YOLOv8 raw output (1,6,8400), top-left letterbox, class-wise NMS."""
    rows = np.asarray(output)
    if rows.ndim != 3 or rows.shape[0] != 1 or rows.shape[1] != 6:
        raise ValueError('Unexpected fire/smoke ONNX output shape')
    rows = rows[0].T
    classes = np.argmax(rows[:,4:], axis=1)
    scores = rows[np.arange(len(rows)), 4+classes]
    keep = np.isfinite(rows).all(axis=1) & (scores >= np.asarray(confidence)[classes])
    rows, classes, scores = rows[keep], classes[keep], scores[keep]
    if not len(rows):
        return []
    boxes = np.column_stack((rows[:,0]-rows[:,2]/2, rows[:,1]-rows[:,3]/2,
                             rows[:,0]+rows[:,2]/2, rows[:,1]+rows[:,3]/2))/scale
    boxes[:,[0,2]] = np.clip(boxes[:,[0,2]]-pad[0]/scale,0,w)
    boxes[:,[1,3]] = np.clip(boxes[:,[1,3]]-pad[1]/scale,0,h)
    out = []
    for cls in (0,1):
        indices = np.flatnonzero((classes==cls)&(boxes[:,2]>boxes[:,0])&(boxes[:,3]>boxes[:,1]))
        indices = indices[np.argsort(scores[indices])[::-1][:100]]
        while len(indices) and len(out)<20:
            i = indices[0]
            x1,y1,x2,y2 = boxes[i]
            out.append({'label':labels[cls], 'confidence':round(float(scores[i]),3),
                        'box':[round(float(x1/w),4),round(float(y1/h),4),
                               round(float(x2/w),4),round(float(y2/h),4)]})
            rest = indices[1:]
            if not len(rest):
                break
            b=boxes[rest]
            overlap=np.maximum(0,np.minimum(x2,b[:,2])-np.maximum(x1,b[:,0]))*np.maximum(0,np.minimum(y2,b[:,3])-np.maximum(y1,b[:,1]))
            union=(x2-x1)*(y2-y1)+(b[:,2]-b[:,0])*(b[:,3]-b[:,1])-overlap
            indices=rest[overlap/np.maximum(union,1e-6)<.45]
    return out


class FireSmokeDetector:
    def __init__(self, path=None):
        manifest=custom_model_info() if path is None else None
        if manifest:
            path=CUSTOM_MODEL_PATH
            self.labels=tuple(manifest['labels'])
            self.center=True
            self.source_name='locally trained YOLOv8n'
        else:
            path=MODEL_PATH if path is None else Path(path)
            if not verified(path):
                raise RuntimeError('Fire/smoke weights missing or invalid; train with TRAIN_FIRE_SMOKE.cmd or run SETUP_FIRE_SMOKE.cmd')
            self.labels=LABELS
            self.center=False
            self.source_name='downloaded YOLOv8n'

        import onnxruntime as ort
        options=ort.SessionOptions()
        options.intra_op_num_threads=1
        options.inter_op_num_threads=1
        self.session=ort.InferenceSession(str(path),sess_options=options,providers=['CPUExecutionProvider'])
        inp=self.session.get_inputs()[0]
        self.input_name=inp.name
        self.size=640
        if list(inp.shape) != [1,3,640,640]:
            raise RuntimeError(f'Unexpected fire/smoke model input: {inp.shape}')

    def __call__(self, frame):
        import cv2
        h,w=frame.shape[:2]
        scale=min(self.size/h,self.size/w)
        # Locally trained Ultralytics models use centered letterbox; the
        # previously supplied ONNX keeps its published top-left convention.
        rw=max(1,round(w*scale) if self.center else int(w*scale))
        rh=max(1,round(h*scale) if self.center else int(h*scale))
        resized=cv2.resize(frame,(rw,rh))
        px=(self.size-rw)//2 if self.center else 0
        py=(self.size-rh)//2 if self.center else 0
        padded=np.full((self.size,self.size,3),114,dtype=np.float32)
        padded[py:py+rh,px:px+rw]=resized[:,:,::-1]
        tensor=np.ascontiguousarray((padded/255).transpose(2,0,1)[None])
        output=self.session.run(None,{self.input_name:tensor})[0]
        return decode_predictions(output,w,h,scale,confidence=tuple(.30 if l=='smoke' else .35 for l in self.labels),labels=self.labels,pad=(px,py))


class SceneModelWorker:
    """Single latest-job worker, never blocks face analysis. Results expire."""
    def __init__(self, detector_factory=FireSmokeDetector, interval=.4, max_age=2.0):
        self.factory=detector_factory
        self.interval=interval
        self.max_age=max_age
        self.pending=queue.Queue(maxsize=1)
        self.stop=threading.Event()
        self.lock=threading.Lock()
        self.status='Loading fire/smoke AI'
        self.result=None
        self.finished_at=None
        self.last_submit=-float('inf')
        self.thread=threading.Thread(target=self._run,name='FireSmokeAI',daemon=True)
        self.thread.start()

    def __enter__(self):
        return self

    def __exit__(self,*args):
        self.stop.set()
        self.thread.join(timeout=.1)

    def _run(self):
        try:
            detector=self.factory()
        except Exception as exc:
            with self.lock:
                self.status=f'AI unavailable: {exc}'
            return
        with self.lock: self.status='Fire/smoke AI ready · '+getattr(detector,'source_name','ONNX')
        while not self.stop.is_set():
            try:
                token,frame=self.pending.get(timeout=.2)
            except queue.Empty:
                continue
            try:
                boxes=detector(frame)
                with self.lock:
                    self.result=(token, boxes)
                    self.finished_at=time.monotonic()
            except Exception as exc:
                with self.lock:
                    self.status=f'AI inference failed: {exc}'
                    self.result=None
                return

    def update(self, now, frame):
        with self.lock:
            status=self.status
            result=self.result
            at=self.finished_at
        if status.startswith('Fire/smoke AI ready') and now-self.last_submit>=self.interval:
            self.last_submit=now
            if not self.pending.full():
                self.pending.put_nowait((now, frame.copy()))
        if not result or at is None or now-result[0]>self.max_age:
            result=None
        return result,status


class SceneEvidence:
    """Two distinct inference results to confirm; two negatives to clear."""
    def __init__(self):
        self.last_token=None
        self.hits={k:0 for k in LABELS}
        self.misses={k:0 for k in LABELS}
        self.active={k:False for k in LABELS}

    def update(self,result):
        if result is None:
            self.__init__()
            return {k:None for k in LABELS}
        token,boxes=result
        if token!=self.last_token:
            self.last_token=token
            present={b['label'] for b in boxes}
            for k in LABELS:
                if k in present:
                    self.hits[k]+=1
                    self.misses[k]=0
                    if self.hits[k]>=2:
                        self.active[k]=True
                else:
                    self.hits[k]=0
                    self.misses[k]+=1
                    if self.misses[k]>=2:
                        self.active[k]=False
        return dict(self.active)


def possible_flame_colors(frame):
    """Limited fallback: orange/red hot region plus yellow/bright core.
    This is not fire recognition; colorful objects/screens may mimic it.
    """
    if frame is None or frame.ndim!=3 or frame.shape[2]<3:
        return False
    ys=np.linspace(0,frame.shape[0]-1,72).astype(int)
    xs=np.linspace(0,frame.shape[1]-1,96).astype(int)
    b,g,r=frame[ys[:,None],xs[None,:],:3].astype(np.float32).transpose(2,0,1)
    warm=(r>175)&(r-g>26)&(g-b>25)&(g>65)
    core=(r>215)&(g>175)&(b<160)&(r-b>65)
    # Yellow cores must be near the orange region, not unrelated across frame.
    for y in range(0,72,12):
        for x in range(0,96,12):
            a=warm[y:y+12,x:x+12]; c=core[y:y+12,x:x+12]
            if a.sum()>=8 and c.sum()>=4 and (a|c).sum()>=18:
                return True
    return False


class SceneMonitor:
    def __init__(self, worker=None):
        from smoke_visual import SmokeVisual
        self.worker=worker or SceneModelWorker()
        self.evidence=SceneEvidence()
        self.haze=SmokeVisual(full_frame=True)
        self.last_sample=-float('inf')
        self.fallback=SceneEvidence()
        self.fallback_result=None

    def __enter__(self):return self
    def __exit__(self,*args):self.worker.__exit__(*args)

    def update(self, now, frame):
        result,status=self.worker.update(now,frame)
        if result is not None:
            state=self.evidence.update(result)
            return {**state,'source':'AI','status':status,'boxes':result[1]}
        self.evidence.update(None)
        if now-self.last_sample>=.2:
            self.last_sample=now
            haze=self.haze.update(now,frame,None)
            labels=[]
            if haze is True:labels.append({'label':'smoke'})
            if possible_flame_colors(frame):labels.append({'label':'fire'})
            self.fallback_result=(now,labels)
            fallback=self.fallback.update(self.fallback_result)
            self.fallback_state={**fallback,'smoke':fallback['smoke'] if haze is not None else None}
        return {**getattr(self,'fallback_state',{'fire':None,'smoke':None}),
                'source':'heuristic','status':status+' · limited visual fallback','boxes':[]}


def merge_scene_alerts(alerts, scene):
    """One reminder per cue; scene detections do not require face or calibration."""
    out=list(alerts)
    if scene.get('smoke') is True:
        out=[a for a in out if a['code']!='SMOKING']
        out.append({'code':'SMOKING','severity':'WARNING','priority':126,'seconds':0,'object_only':True,
                    'message':'Possible smoke or vapour in camera view. Stop safely and check surroundings.'
                    if scene.get('source')=='AI' else 'Possible visible haze — check for smoke or vapour. Stop safely if needed.'})
    if scene.get('fire') is True:
        out.append({'code':'FIRE_HAZARD','severity':'CRITICAL','priority':190,'seconds':0,'object_only':True,
                    'message':'Possible fire in camera view. Stop safely and move away from danger.'
                    if scene.get('source')=='AI' else 'Flame-like colors detected — check for fire. Stop safely if needed.'})
    return out
