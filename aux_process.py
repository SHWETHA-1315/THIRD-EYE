"""Spawn-safe MediaPipe CPU worker; one shared RGB frame, one in-flight job."""
import os
from concurrent.futures import ProcessPoolExecutor
from contextlib import ExitStack
from multiprocessing import get_context, shared_memory
from pathlib import Path
from types import SimpleNamespace
import atexit
import time
from secondary_worker import SecondaryWorker

_models={};_stack=None;_affinity=[]

def initialize(root, cpus):
    global _stack,_models,_affinity
    for key in ('OMP_NUM_THREADS','MKL_NUM_THREADS','OPENBLAS_NUM_THREADS','NUMEXPR_NUM_THREADS'):
        os.environ[key]='1'
    if cpus:
        import psutil
        try:psutil.Process().cpu_affinity(cpus)
        except Exception as exc:print('Aux CPU affinity unavailable:',exc,flush=True)
        _affinity=psutil.Process().cpu_affinity()
    import cv2
    import mediapipe as mp
    cv2.setNumThreads(1)
    root=Path(root);_stack=ExitStack();atexit.register(_stack.close)
    base=mp.tasks.BaseOptions;v=mp.tasks.vision
    try:
        _models['hands']=_stack.enter_context(v.HandLandmarker.create_from_options(v.HandLandmarkerOptions(base_options=base(model_asset_path=str(root/'models/hand_landmarker.task')),running_mode=v.RunningMode.VIDEO,num_hands=2)))
        _models['body']=_stack.enter_context(v.PoseLandmarker.create_from_options(v.PoseLandmarkerOptions(base_options=base(model_asset_path=str(root/'models/pose_landmarker_lite.task')),running_mode=v.RunningMode.VIDEO,num_poses=1)))
        _models['objects']=_stack.enter_context(v.ObjectDetector.create_from_options(v.ObjectDetectorOptions(base_options=base(model_asset_path=str(root/'models/efficientdet_lite0.tflite')),running_mode=v.RunningMode.VIDEO,score_threshold=.45,max_results=8,category_allowlist=['cell phone','bottle','cup','banana','apple','sandwich','orange','broccoli','carrot','hot dog','pizza','donut','cake'])))
    except Exception:
        _stack.close();raise

def points(rows):
    return [[SimpleNamespace(x=float(p.x),y=float(p.y),z=float(p.z),visibility=float(getattr(p,'visibility',0.) or 0.),presence=float(getattr(p,'presence',0.) or 0.)) for p in row] for row in rows]

def infer(name,shape,timestamp,due):
    import numpy as np
    import mediapipe as mp
    memory=shared_memory.SharedMemory(name=name)
    try:
        rgb=np.ndarray(shape,dtype=np.uint8,buffer=memory.buf)
        image=mp.Image(image_format=mp.ImageFormat.SRGB,data=rgb)
        h,w=shape[:2];values={};durations={}
        for key in due:
            start=time.monotonic();result=_models[key].detect_for_video(image,timestamp)
            durations[key]=round((time.monotonic()-start)*1000,1)
            if key=='hands':values[key]=SimpleNamespace(hand_landmarks=points(result.hand_landmarks))
            elif key=='body':values[key]=SimpleNamespace(pose_landmarks=points(result.pose_landmarks))
            else:
                boxes=[]
                for detection in result.detections:
                    if detection.categories:
                        cat=detection.categories[0];box=detection.bounding_box
                        boxes.append({'label':cat.category_name,'score':float(cat.score),'box':[box.origin_x/w,box.origin_y/h,(box.origin_x+box.width)/w,(box.origin_y+box.height)/h]})
                values[key]=boxes
        values['_runtime']={'pid':os.getpid(),'effective_logical_cpus':_affinity}
        return values,durations
    finally:
        # mp.Image may retain a view. Drop it before closing the shared mapping.
        image=None;rgb=None
        memory.close()

class SharedSubmitter:
    copies_on_submit=True
    def __init__(self,root,cpus,initialize_fn=initialize,infer_fn=infer):
        self.infer_fn=infer_fn
        self.pool=ProcessPoolExecutor(max_workers=1,mp_context=get_context('spawn'),initializer=initialize_fn,initargs=(str(root),cpus))
        self.memory=None;self.shape=None
    def submit(self,ignored,rgb,timestamp,due):
        import numpy as np
        size=rgb.nbytes
        if self.memory is None:
            self.memory=shared_memory.SharedMemory(create=True,size=size);self.shape=rgb.shape
        if tuple(rgb.shape)!=tuple(self.shape):raise ValueError('Camera dimensions changed; restart monitoring')
        target=np.ndarray(rgb.shape,dtype=np.uint8,buffer=self.memory.buf)
        np.copyto(target,rgb)
        return self.pool.submit(self.infer_fn,self.memory.name,rgb.shape,timestamp,due)
    def shutdown(self,wait=True,cancel_futures=True):
        try:self.pool.shutdown(wait=wait,cancel_futures=cancel_futures)
        finally:
            if self.memory is not None:
                self.memory.close();self.memory.unlink();self.memory=None

class ProcessSecondaryWorker(SecondaryWorker):
    def __init__(self,root,cpus):
        # Reuse tested bounded scheduling and freshness expiry; replace executor only.
        super().__init__(None)
        self.executor.shutdown(wait=True)
        self.executor=SharedSubmitter(root,cpus)
