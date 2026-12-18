"""Build engines on the target NVIDIA GPU, then smoke-test and benchmark each."""
import json
import time
from pathlib import Path
from trt_backend import digest, fingerprint, engine_path


def main():
    import numpy as np
    import torch
    from ultralytics import YOLO
    from behaviour_model import MODEL_PATH, verified
    from earbuds import MODEL_PATH as EAR
    if not torch.cuda.is_available():
        raise SystemExit('CUDA unavailable. Run SETUP_GPU_OPTIONAL.cmd and check NVIDIA driver.')
    if not verified(MODEL_PATH):
        raise SystemExit('Driver checkpoint failed integrity verification.')
    runtime = fingerprint()
    print('GPU / runtime:', runtime, flush=True)
    failures = []
    for path in (MODEL_PATH, EAR):
        e = engine_path(path)
        sidecar = e.with_suffix('.engine.json')
        sidecar.unlink(missing_ok=True)
        try:
            model = YOLO(str(path), task='detect')
            out = Path(model.export(format='engine', imgsz=640, batch=1, dynamic=False, half=True, device=0, workspace=2, nms=False))
            if out.resolve() != e.resolve():
                raise RuntimeError(f'Unexpected engine location: {out}')
            trt = YOLO(str(e), task='detect')
            frame = np.zeros((480,640,3), dtype=np.uint8)
            for name, m, half in [('PyTorch FP32',model,False),('TensorRT FP16',trt,True)]:
                args = dict(imgsz=640,rect=False,device=0,half=half,verbose=False)
                for _ in range(5): m.predict(frame,**args)
                times=[]
                for _ in range(30):
                    torch.cuda.synchronize(); start=time.perf_counter()
                    result=m.predict(frame,**args)
                    torch.cuda.synchronize(); times.append((time.perf_counter()-start)*1000)
                    if len(result)!=1 or result[0].boxes is None: raise RuntimeError('Invalid detector output')
                print(path.name,name,'p50 ms',round(float(np.median(times)),2),'p95 ms',round(float(np.percentile(times,95)),2),flush=True)
            sidecar.write_text(json.dumps({'source':digest(path),'engine':digest(e),'runtime':runtime},indent=2))
        except Exception as exc:
            failures.append(path.name)
            print(f'{path.name}: FAILED: {exc}',flush=True)
    if failures: raise SystemExit('Failed engines: '+', '.join(failures)+'; original weights remain available.')
    print('Both engines built and smoke-tested. Real-camera accuracy remains unvalidated.')

if __name__=='__main__': main()
