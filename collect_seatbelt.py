"""Stationary, consented webcam recording. Four labels; group splits by recording."""
from pathlib import Path
import argparse,time,uuid
from seatbelt import driver_torso_region
from seatbelt_classifier import crop_square
ROOT=Path(__file__).resolve().parent
KEYS={ord('1'):'belt_ltr',ord('2'):'belt_rtl',ord('3'):'no_belt',ord('4'):'unknown'}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--split',required=True,choices=('train','val','test'))
    p.add_argument('--session',required=True,help='Distinct session/person/location group; never reuse in another split')
    p.add_argument('--camera',type=int,default=0)
    args=p.parse_args()
    if not args.session.replace('-','').isalnum():p.error('Session must use letters, numbers or hyphens')
    root=ROOT/'training_data'/'seatbelt'
    for other in ('train','val','test'):
        if other!=args.split and any((root/other).rglob(args.session+'__*.jpg')):
            p.error('This recording session already belongs to '+other)
    import cv2,mediapipe as mp
    cap=cv2.VideoCapture(args.camera,cv2.CAP_DSHOW)
    if not cap.isOpened():raise RuntimeError('Camera not available. Close dashboard and try --camera 1.')
    face=ROOT/'models'/'face_landmarker.task';pose=ROOT/'models'/'pose_landmarker_lite.task'
    if not face.is_file() or not pose.is_file():raise RuntimeError('Run SETUP_WINDOWS.cmd first to install face and pose models')
    base=mp.tasks.BaseOptions;v=mp.tasks.vision
    label=None;auto=False;last=0;counts={k:0 for k in KEYS.values()}
    print('1: upper-left to lower-right, 2: upper-right to lower-left, 3: clearly no belt, 4: ambiguous/occluded. Space: save; A: toggle capture; Q: exit.')
    try:
        with v.FaceLandmarker.create_from_options(v.FaceLandmarkerOptions(base_options=base(model_asset_path=str(face)),running_mode=v.RunningMode.IMAGE,num_faces=1)) as f, v.PoseLandmarker.create_from_options(v.PoseLandmarkerOptions(base_options=base(model_asset_path=str(pose)),running_mode=v.RunningMode.IMAGE,num_poses=1)) as b:
            while True:
                ok,frame=cap.read()
                if not ok:break
                frame=cv2.flip(frame,1)
                if frame.shape[1]>640:frame=cv2.resize(frame,(640,round(frame.shape[0]*640/frame.shape[1])))
                image=mp.Image(image_format=mp.ImageFormat.SRGB,data=cv2.cvtColor(frame,cv2.COLOR_BGR2RGB))
                faces=f.detect(image).face_landmarks;poses=b.detect(image).pose_landmarks
                region=driver_torso_region(faces,poses,frame.shape[1],frame.shape[0]);crop=crop_square(frame,region)
                preview=frame.copy()
                if region:
                    h,w=preview.shape[:2];x,y,r,s=region
                    cv2.rectangle(preview,(int(x*w),int(y*h)),(int(r*w),int(s*h)),(0,220,70),2)
                cv2.putText(preview,f'{args.split} | {label or "Choose 1-4"} | auto {auto}',(10,22),cv2.FONT_HERSHEY_SIMPLEX,.55,(0,220,70),2)
                cv2.putText(preview,'1 / 2 / 3 / 4: label  SPACE: save  A: auto  Q: exit',(10,45),cv2.FONT_HERSHEY_SIMPLEX,.45,(0,220,70),1)
                cv2.putText(preview,'Saved: '+str(sum(counts.values())),(10,68),cv2.FONT_HERSHEY_SIMPLEX,.5,(0,220,70),1)
                cv2.imshow('THIRD EYE - stationary seat belt dataset',preview)
                if crop is not None:cv2.imshow('Saved torso crop (review label)',crop)
                key=cv2.waitKey(1)&255
                if key==ord('q') or key==27:break
                if key in KEYS:
                    label=KEYS[key];auto=False
                if key==ord('a') and label:auto=not auto
                if label and crop is not None and (key==32 or auto and time.monotonic()-last>=.8):
                    dest=root/args.split/label;dest.mkdir(parents=True,exist_ok=True)
                    path=dest/(args.session+'__'+uuid.uuid4().hex+'.jpg')
                    if cv2.imwrite(str(path),crop):
                        counts[label]+=1;last=time.monotonic()
    finally:
        cap.release();cv2.destroyAllWindows()
    print('Saved:',counts, 'Review crops and remove mislabeled images before training.')
if __name__=='__main__':main()
