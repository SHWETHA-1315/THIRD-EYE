"""Short real-camera face-only profile, with identical model/output options.
This isolates background contention; different recorded moments are not a labelled
accuracy benchmark or a rigorous frame-matched A/B comparison.
"""
import runtime_config
import json
import time
from pathlib import Path
from statistics import mean
from camera_io import open_camera

def run():
    import cv2
    import mediapipe as mp
    import numpy as np
    cv2.setNumThreads(1)
    cap=None;times=[];seen=0;measurements=0
    options=mp.tasks.vision.FaceLandmarkerOptions(
        base_options=mp.tasks.BaseOptions(model_asset_path=str(Path(__file__).resolve().parent/'models/face_landmarker.task')),
        running_mode=mp.tasks.vision.RunningMode.VIDEO,num_faces=1,
        output_face_blendshapes=True,output_facial_transformation_matrixes=True)
    lut=np.array([((i/255)**.65)*255 for i in range(256)],dtype=np.uint8)
    clahe=cv2.createCLAHE(clipLimit=2.,tileGridSize=(8,8))
    try:
        cap,first,_=open_camera(cv2,0)
        timestamp=-1;started=time.monotonic()
        with mp.tasks.vision.FaceLandmarker.create_from_options(options) as model:
            for index in range(70):
                if index==0:frame=first
                else:
                    ok,frame=cap.read()
                    if not ok or frame is None:continue
                frame=cv2.flip(frame,1)
                if frame.shape[1]>640:frame=cv2.resize(frame,(640,round(frame.shape[0]*640/frame.shape[1])),interpolation=cv2.INTER_AREA)
                gray=cv2.cvtColor(frame,cv2.COLOR_BGR2GRAY)
                if float(gray.mean())<65:
                    frame=cv2.LUT(frame,lut)
                    lab=cv2.cvtColor(frame,cv2.COLOR_BGR2LAB);lab[:,:,0]=clahe.apply(lab[:,:,0]);frame=cv2.cvtColor(lab,cv2.COLOR_LAB2BGR)
                rgb=np.ascontiguousarray(cv2.cvtColor(frame,cv2.COLOR_BGR2RGB))
                image=mp.Image(image_format=mp.ImageFormat.SRGB,data=rgb)
                timestamp=max(timestamp+1,int((time.monotonic()-started)*1000))
                begin=time.monotonic();result=model.detect_for_video(image,timestamp)
                elapsed=(time.monotonic()-begin)*1000
                if index>=10:
                    times.append(elapsed);measurements+=1;seen+=bool(result.face_landmarks)
        if not times:raise RuntimeError('No isolated face samples')
        values=sorted(times)
        return {'face_only_mean_ms':round(mean(times),2),'face_only_sample_p95_ms':round(values[int(len(values)*.95)],2),'frames_with_face':seen,'measured_frames':measurements,'note':'Face model wall time only; excludes capture, JPEG and secondary models. Face presence is not accuracy.'}
    finally:
        if cap is not None:cap.release()
if __name__=='__main__':
    print('ISOLATED_FACE_JSON='+json.dumps(run()),flush=True)
