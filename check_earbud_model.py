"""Run actual checkpoint inference locally; optional photo for a real visual test."""
from pathlib import Path
import argparse,hashlib,sys
from earbuds import MODEL_PATH,MODEL_SIZE,CONFIDENCE

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--image',type=Path,help='Path to a real, consented test photo')
    args=p.parse_args()
    if not MODEL_PATH.is_file():
        raise SystemExit('MISSING: '+str(MODEL_PATH))
    print('MODEL:',MODEL_PATH,flush=True)
    print('SHA256:',hashlib.sha256(MODEL_PATH.read_bytes()).hexdigest(),flush=True)
    import numpy as np
    from ultralytics import YOLO
    model=YOLO(str(MODEL_PATH),task='detect')
    print('CLASSES:',model.names,flush=True)
    names=model.names
    if not any(str(n).strip().lower()=='earbud' for n in (names.values() if isinstance(names,dict) else names)):
        raise SystemExit('Wrong model: missing earbud class')
    if args.image and not args.image.is_file():raise SystemExit('Image not found: '+str(args.image))
    source=str(args.image) if args.image else np.zeros((480,640,3),dtype=np.uint8)
    result=model.predict(source=source,imgsz=MODEL_SIZE,conf=CONFIDENCE,device='cpu',verbose=False)[0]
    print('MODEL LOAD AND CPU INFERENCE: PASS')
    if args.image:
        detections=[]
        for cls,conf,box in zip(result.boxes.cls.cpu().tolist(),result.boxes.conf.cpu().tolist(),result.boxes.xyxy.cpu().tolist()):
            if str(names[int(cls)]).lower()=='earbud':detections.append((round(conf,3),[round(v) for v in box]))
        print('EARBUD DETECTIONS:',len(detections))
        for confidence,box in detections:print('Confidence:',confidence,'Box:',box)
        output=Path('earbud_test_result.jpg')
        result.save(filename=str(output))
        print('Result image:',output.resolve())
        if not detections:print('No detection on this photo; try a clear frontal/side photo. Do not claim accuracy from a single test.')
    else:print('Blank-input smoke test only: this does NOT confirm detection accuracy. Use --image with a real test photo.')
if __name__=='__main__':main()
