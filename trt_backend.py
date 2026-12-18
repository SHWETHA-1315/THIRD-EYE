"""Optional GPU-specific TensorRT engines; original checkpoint remains the fallback."""
import hashlib
import json
import logging
import os
from pathlib import Path
from runtime_config import use_half


def digest(path):
    with Path(path).open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def fingerprint():
    import torch, tensorrt, ultralytics
    return {'gpu': torch.cuda.get_device_name(0), 'capability': list(torch.cuda.get_device_capability(0)),
            'trt': tensorrt.__version__, 'ultralytics': ultralytics.__version__, 'size': 640, 'fp16': True}


def engine_path(path):
    return Path(path).with_suffix('.engine')


class Detector:
    def __init__(self, path, device, pytorch_model):
        self.path = Path(path)
        self.device = device
        self.pt = pytorch_model
        self.active = pytorch_model
        self.backend = 'PyTorch CUDA' if str(device) != 'cpu' else 'PyTorch CPU'
        if os.getenv('THIRD_EYE_TRT') != '1' or str(device) == 'cpu':
            return
        try:
            e = engine_path(path)
            meta = json.loads(e.with_suffix('.engine.json').read_text())
            if meta != {'source': digest(path), 'engine': digest(e), 'runtime': fingerprint()}:
                raise ValueError('Engine cache does not match weights or runtime; rebuild it')
            from ultralytics import YOLO
            self.active = YOLO(str(e), task='detect')
            self.backend = 'TensorRT FP16'
        except Exception as exc:
            logging.warning('%s: TensorRT unavailable, using original model: %s', self.path.name, exc)

    def predict(self, *args, **kwargs):
        if self.backend == 'TensorRT FP16':
            try:
                return self.active.predict(*args, **dict(kwargs, rect=False, half=True))
            except Exception as exc:
                logging.warning('%s: TensorRT failed, reverting to original model: %s', self.path.name, exc)
                self.active = self.pt
                self.backend = 'PyTorch CUDA'
        return self.pt.predict(*args, **dict(kwargs, half=use_half(self.device)))
