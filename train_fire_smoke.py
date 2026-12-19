"""Train a two-class fire/smoke detector from D-Fire or a YOLO dataset.

Uses a separate training environment. Never creates real fire/smoke; use
existing licensed images/videos and stationary recorded camera examples.
"""
from pathlib import Path
import argparse
import hashlib
import json
import os
import shutil
import sys
import time

ROOT=Path(__file__).resolve().parent
KAGGLE_DATASET='sayedgamal99/smoke-fire-detection-yolo'
IMAGE_EXTENSIONS={'.jpg','.jpeg','.png','.bmp','.webp'}
SPLIT_NAMES={'train':('train','training'),'val':('val','valid','validation'),'test':('test','testing')}


def labels_from_yaml(root, fallback=None):
    import yaml
    candidates=[]
    for p in list(Path(root).rglob('*.yaml'))+list(Path(root).rglob('*.yml')):
        if p.name.lower() not in ('data.yaml','dataset.yaml','data.yml','dataset.yml'):continue
        obj=yaml.safe_load(p.read_text(encoding='utf-8-sig'))
        if isinstance(obj,dict) and 'names' in obj:
            names=obj['names']
            if isinstance(names,dict):
                names=[v for _,v in sorted(names.items(),key=lambda kv:int(kv[0]))]
            values=[str(v).strip().lower() for v in names]
            values=['fire' if v in ('flame','flames') else v for v in values]
            if sorted(values)==['fire','smoke']:candidates.append(tuple(values))
            else:raise ValueError(f'Unexpected classes in {p}: {values}')
    if len(set(candidates))>1:raise ValueError('Dataset contains conflicting class mappings; use a single dataset root')
    if candidates:return candidates[0]
    if fallback:return tuple(fallback)
    raise ValueError('No class YAML found. Supply --source-classes smoke fire (or fire smoke) only after checking source labels.')


def find_split(root, split):
    candidates=[]
    root=Path(root)
    for name in SPLIT_NAMES[split]:
        for d in root.rglob(name):
            if not d.is_dir():continue
            # Supports dataset/train/images and dataset/images/train.
            if (d/'images').is_dir() and (d/'labels').is_dir():
                candidates.append((d/'images',d/'labels'))
            elif d.parent.name.lower()=='images' and (d.parent.parent/'labels'/d.name).is_dir():
                candidates.append((d,d.parent.parent/'labels'/d.name))
    candidates=list(dict.fromkeys(candidates))
    if len(candidates)!=1:
        raise ValueError(f'Expected one {split} image/label directory pair under {root}; found {len(candidates)}. Use the extracted pre-split YOLO dataset root.')
    return candidates[0]


def inspect_split(image_dir,label_dir,names):
    imgs=sorted(p for p in image_dir.rglob('*') if p.is_file() and p.suffix.lower() in IMAGE_EXTENSIONS)
    if not imgs:raise ValueError(f'No images in {image_dir}')
    counts={k:0 for k in names};empty=0
    for image in imgs:
        label=label_dir/image.relative_to(image_dir).with_suffix('.txt')
        # YOLO permits missing label files for genuine background-only images.
        # In this pre-labelled pipeline a missing file is accepted as a
        # background image, but explicitly reported for manual inspection.
        lines=label.read_text(encoding='utf-8-sig').splitlines() if label.is_file() else []
        if not lines:empty+=1
        for line in lines:
            parts=line.split()
            if not parts:continue
            if len(parts)!=5:raise ValueError(f'Bad bounding-box line in {label}: {line}')
            cls=int(parts[0]); coords=list(map(float,parts[1:]))
            if cls not in (0,1) or not all(0<=v<=1 for v in coords) or not all(v>0 for v in coords[2:]):
                raise ValueError(f'Invalid normalized label in {label}: {line}')
            counts[names[cls]]+=1
    if not all(counts.values()):raise ValueError(f'Both smoke and fire must be represented in {image_dir}: {counts}')
    print(f'{image_dir}: {len(imgs)} images, {counts}, {empty} backgrounds/empty labels',flush=True)
    return imgs


def prepare_dataset(root, out, extra=None, source_classes=None):
    import yaml
    names=labels_from_yaml(root,source_classes)
    if extra and labels_from_yaml(extra)!=names:
        raise ValueError('Extra dataset class order differs. Export it using the same source class ID order first.')
    split_paths={}
    used=set()
    for split in SPLIT_NAMES:
        dirs=[find_split(root,split)]
        if extra:dirs.append(find_split(extra,split))
        imgs=[]
        for im,la in dirs:
            imgs+=inspect_split(im,la,names)
        # Reject exact reused paths across official splits; near-duplicate
        # scenes/videos still require separate capture-level evaluation.
        resolved={p.resolve() for p in imgs}
        if len(resolved)!=len(imgs) or used.intersection(resolved):
            raise ValueError(f'Duplicate image path within/across {split} split')
        used.update(resolved)
        # Ultralytics can accept lists of image directories, preserving labels
        # under matching labels/ paths and avoiding a second multi-GB copy.
        split_paths[split]=[p.resolve().as_posix() for p,_ in dirs]
    out=Path(out);out.parent.mkdir(parents=True,exist_ok=True)
    out.write_text(yaml.safe_dump({'path':Path(root).resolve().as_posix(),**split_paths,'nc':2,'names':list(names)},sort_keys=False),encoding='utf-8')
    return out,names


def install_model(exported,names,test_metrics,run_dir):
    import numpy as np
    import onnxruntime as ort
    from fire_smoke_model import CUSTOM_MODEL_PATH, CUSTOM_MANIFEST, sha256_file
    exported=Path(exported)
    session=ort.InferenceSession(str(exported),providers=['CPUExecutionProvider'])
    inp=session.get_inputs()[0]
    if list(inp.shape)!=[1,3,640,640]:raise RuntimeError(f'Bad ONNX input {inp.shape}')
    output=session.run(None,{inp.name:np.zeros((1,3,640,640),dtype=np.float32)})[0]
    if output.ndim!=3 or output.shape[0]!=1 or output.shape[1]!=6 or not np.isfinite(output).all():
        raise RuntimeError(f'Bad ONNX detector output {output.shape}')
    # Validate the exported graph before replacing the previous local model.
    CUSTOM_MODEL_PATH.parent.mkdir(exist_ok=True)
    tmp=CUSTOM_MODEL_PATH.with_suffix('.onnx.tmp')
    meta=CUSTOM_MANIFEST.with_suffix('.json.tmp')
    shutil.copy2(exported,tmp)
    meta.write_text(json.dumps({'schema':1,'sha256':sha256_file(tmp),'labels':list(names),
         'size':640,'letterbox':'center','training_run':Path(run_dir).name,
         'test_metrics':test_metrics},indent=2),encoding='utf-8')
    os.replace(tmp,CUSTOM_MODEL_PATH)
    os.replace(meta,CUSTOM_MANIFEST)
    print('INSTALLED locally trained checkpoint:',CUSTOM_MODEL_PATH,flush=True)


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--dataset',type=Path,help='Existing extracted YOLO dataset; otherwise download the linked D-Fire Kaggle version.')
    parser.add_argument('--extra-dataset',type=Path,help='Optional separate pre-split labelled webcam/course footage dataset.')
    parser.add_argument('--source-classes',nargs=2,choices=('smoke','fire'),help='Only for dataset without class YAML; verify ordering first.')
    parser.add_argument('--epochs',type=int,default=50)
    parser.add_argument('--batch',type=int,default=8)
    parser.add_argument('--workers',type=int,default=2)
    parser.add_argument('--device',default='0')
    parser.add_argument('--prepare-only',action='store_true')
    args=parser.parse_args()
    root=args.dataset
    if root is None:
        print('Downloading D-Fire Kaggle version (large dataset, internet required)...',flush=True)
        import kagglehub
        root=Path(kagglehub.dataset_download(KAGGLE_DATASET))
    fallback=args.source_classes or (('smoke','fire') if args.dataset is None else None)
    data,names=prepare_dataset(root,ROOT/'training_data'/'fire_smoke.yaml',args.extra_dataset,fallback)
    print('Dataset YAML:',data,'class order:',names,flush=True)
    if args.prepare_only:return
    import torch
    from ultralytics import YOLO
    if args.device!='cpu':
        if not torch.cuda.is_available():
            raise RuntimeError('CUDA unavailable in .train-venv. Run SETUP_TRAIN_FIRE_SMOKE.cmd or choose --device cpu explicitly.')
        print('CUDA GPU:',torch.cuda.get_device_name(int(args.device)),flush=True)
    model=YOLO('yolov8n.pt')
    model.train(data=str(data),epochs=args.epochs,imgsz=640,batch=args.batch,
        device=int(args.device) if args.device!='cpu' else 'cpu',workers=args.workers,
        project=str(ROOT/'training_runs'),name='fire_smoke_'+time.strftime('%Y%m%d_%H%M%S'),
        patience=15,seed=42,cache=False,fliplr=.5,translate=.12,scale=.5,
        mosaic=1.0,close_mosaic=10,save=True,plots=True)
    run=Path(model.trainer.save_dir)
    best=run/'weights'/'best.pt'
    detector=YOLO(str(best))
    map_names=tuple(str(detector.names[i]).lower() for i in range(2))
    if map_names!=names:raise RuntimeError(f'Trained class mapping mismatch: {map_names} vs {names}')
    result=detector.val(data=str(data),split='test',imgsz=640,batch=args.batch,
         device=args.device,workers=args.workers,plots=True)
    metrics={str(k):float(v) for k,v in result.results_dict.items()}
    print('Held-out TEST metrics:',json.dumps(metrics,indent=2),flush=True)
    (run/'heldout_test_metrics.json').write_text(json.dumps(metrics,indent=2),encoding='utf-8')
    exported=detector.export(format='onnx',imgsz=640,batch=1,dynamic=False,
        simplify=False,opset=17,nms=False,device='cpu')
    install_model(exported,names,metrics,run)
    print('Best PT:',best,'\nONNX installed. Restart THIRD EYE to test the new model.',flush=True)

if __name__=='__main__':main()
