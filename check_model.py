from pathlib import Path
from contextlib import ExitStack
import mediapipe as mp
import numpy as np
root=Path(__file__).parent/'models'
vision=mp.tasks.vision
with ExitStack() as stack:
    for name,cls,opts,field in [('face_landmarker.task',vision.FaceLandmarker,vision.FaceLandmarkerOptions,'face_landmarks'),('hand_landmarker.task',vision.HandLandmarker,vision.HandLandmarkerOptions,'hand_landmarks'),('pose_landmarker_lite.task',vision.PoseLandmarker,vision.PoseLandmarkerOptions,'pose_landmarks')]:
        model=stack.enter_context(cls.create_from_options(opts(base_options=mp.tasks.BaseOptions(model_asset_path=str(root/name)),running_mode=vision.RunningMode.VIDEO)))
        result=model.detect_for_video(mp.Image(image_format=mp.ImageFormat.SRGB,data=np.zeros((480,640,3),dtype=np.uint8)),0)
        assert not getattr(result,field)
        print('PASS: '+name+' load and blank-frame inference')
with vision.ObjectDetector.create_from_options(vision.ObjectDetectorOptions(base_options=mp.tasks.BaseOptions(model_asset_path=str(root/'efficientdet_lite0.tflite')),running_mode=vision.RunningMode.VIDEO,category_allowlist=['cell phone','bottle','cup'],score_threshold=.45)) as model:
    result=model.detect_for_video(mp.Image(image_format=mp.ImageFormat.SRGB,data=np.zeros((480,640,3),dtype=np.uint8)),0)
    assert not result.detections
    print('PASS: object model load and blank-frame inference')
print('Live webcam performance must be tested on the target laptop.')
