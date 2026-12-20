"""Train the four-class torso model locally, then verify ONNX export before installation."""
from pathlib import Path
import argparse,hashlib,json,shutil
from seatbelt_classifier import LABELS,SIZE,MODEL,predict_crop,interpret

ROOT=Path(__file__).resolve().parent
EXT={'.jpg','.jpeg','.png','.webp'}

def validate_dataset(root,min_train=20,min_eval=5):
    counts={};hashes={};sessions={}
    for split in ('train','val','test'):
        counts[split]={}
        if (root/split).is_dir() and any(d.is_dir() and d.name not in LABELS for d in (root/split).iterdir()):raise ValueError(f'Unexpected class directory in {split}')
        for cls in sorted(LABELS):
            files=sorted(p for p in (root/split/cls).glob('*') if p.suffix.lower() in EXT and p.is_file())
            counts[split][cls]=len(files)
            if len(files)<(min_train if split=='train' else min_eval):
                raise ValueError(f'{split}/{cls}: {len(files)} images; collect at least {min_train if split=="train" else min_eval}.')
            for p in files:
                digest=hashlib.sha256(p.read_bytes()).hexdigest()
                if digest in hashes:raise ValueError(f'Duplicate image: {p} and {hashes[digest]}')
                hashes[digest]=p
                if '__' in p.stem:
                    session=p.stem.split('__',1)[0]
                    old=sessions.setdefault(session,split)
                    if old!=split:raise ValueError(f'Session {session} is shared across {old} and {split}. Use different recording sessions.')
    return counts

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--dataset',type=Path,default=ROOT/'training_data'/'seatbelt')
    p.add_argument('--epochs',type=int,default=50);p.add_argument('--batch',type=int,default=16)
    p.add_argument('--device',default='0');p.add_argument('--weights',default='yolo11n-cls.pt')
    p.add_argument('--validate-only',action='store_true')
    args=p.parse_args()
    counts=validate_dataset(args.dataset)
    print('Dataset counts:',json.dumps(counts,indent=2),flush=True)
    if args.validate_only:return
    from ultralytics import YOLO
    from PIL import Image
    import numpy as np
    import onnxruntime as ort
    # The orientation labels are screen-relative. Horizontal flips would
    # reverse their meaning, so do not flip or rotate images automatically.
    for split in counts:
        for cls in counts[split]:
            for image in (args.dataset/split/cls).glob('*'):
                if image.suffix.lower() in EXT:
                    with Image.open(image) as im:
                        if im.size!=(SIZE,SIZE):raise ValueError(f'{image}: expected {SIZE}x{SIZE} letterboxed torso crop')
    model=YOLO(args.weights)
    results=model.train(data=str(args.dataset.resolve()),epochs=args.epochs,batch=args.batch,imgsz=SIZE,
               device=args.device,fliplr=0,flipud=0,degrees=0,scale=0,auto_augment=None,erasing=0,workers=2,project=str(ROOT/'training_runs'/'seatbelt'),name='classifier')
    run=Path(model.trainer.save_dir);best=run/'weights'/'best.pt'
    trained=YOLO(str(best))
    names=trained.names
    labels=[names[i] for i in range(len(names))] if isinstance(names,dict) else list(names)
    if set(labels)!=LABELS:raise ValueError('Unexpected class mapping')
    report=trained.val(data=str(args.dataset.resolve()),split='test',imgsz=SIZE,device=args.device,workers=2)
    exported=Path(trained.export(format='onnx',imgsz=SIZE,simplify=False,dynamic=False,opset=17,half=False,device='cpu'))
    sess=ort.InferenceSession(str(exported),providers=['CPUExecutionProvider'])
    counts_matrix={actual:{pred:0 for pred in [*sorted(LABELS),'uncertain']} for actual in sorted(LABELS)}
    parity_total=parity_match=0
    for cls in sorted(LABELS):
        for path in sorted((args.dataset/'test'/cls).glob('*')):
            if path.suffix.lower() not in EXT:continue
            arr=np.asarray(Image.open(path).convert('RGB'))[:,:,::-1].copy()
            scores=predict_crop(sess,arr)
            if len(scores)!=len(labels):raise ValueError('ONNX output dimension mismatch')
            ref=trained.predict(arr,imgsz=SIZE,device='cpu',verbose=False)[0].probs.data.cpu().tolist()
            parity_total+=1
            parity_match+=int(int(np.argmax(scores))==int(np.argmax(ref)) and max(abs(float(a)-float(b)) for a,b in zip(scores,ref))<.03)
            state,_,orientation=interpret(scores,labels)
            pred=('belt_ltr' if orientation=='Upper-left to lower-right' else 'belt_rtl') if state is True else 'no_belt' if state is False else 'uncertain'
            counts_matrix[cls][pred]+=1
    metrics={'counts':counts,'test_top1':float(report.top1),'export_parity':parity_match/max(1,parity_total),'confusion_at_runtime_threshold':counts_matrix}
    (run/'seatbelt_validation.json').write_text(json.dumps(metrics,indent=2),encoding='utf-8')
    print(json.dumps(metrics,indent=2),flush=True)
    if parity_match!=parity_total:raise RuntimeError('ONNX export parity failed; model not installed')
    # Require at least a minimum sanity-check on real held-out classes.
    for cls in ('belt_ltr','belt_rtl','no_belt'):
        total=sum(counts_matrix[cls].values())
        if counts_matrix[cls][cls]/max(1,total)<.60:raise RuntimeError(f'{cls}: held-out confidence/recall below 60%; collect more data; model not installed')
    if any(counts_matrix['unknown'][k] for k in ('no_belt','belt_ltr','belt_rtl')) or counts_matrix['belt_ltr']['no_belt'] or counts_matrix['belt_rtl']['no_belt'] or counts_matrix['no_belt']['belt_ltr'] or counts_matrix['no_belt']['belt_rtl']:
        raise RuntimeError('Held-out false worn/unworn result; review recordings; model not installed')
    MODEL.parent.mkdir(exist_ok=True)
    temp=MODEL.with_suffix('.tmp');shutil.copyfile(exported,temp)
    digest=hashlib.sha256(temp.read_bytes()).hexdigest()
    temp.replace(MODEL)
    metadata=MODEL.with_suffix('.json');tmp=metadata.with_suffix('.tmp')
    tmp.write_text(json.dumps({'labels':labels,'imgsz':SIZE,'sha256':digest,'metrics':metrics},indent=2),encoding='utf-8');tmp.replace(metadata)
    print('Installed',MODEL,'Restart dashboard. This is not certification or road-test validation.')
if __name__=='__main__':main()
