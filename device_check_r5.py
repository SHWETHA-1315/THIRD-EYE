"""Verify actual CUDA operations and NMS, not just a driver listing."""
import sys
import torch
import torchvision
print('Python:',sys.executable,flush=True)
print('Torch:',torch.__version__,flush=True)
print('Torchvision:',torchvision.__version__,flush=True)
print('CUDA runtime:',torch.version.cuda,flush=True)
if not torch.cuda.is_available():
    print('CUDA unavailable in this Python environment',flush=True)
    raise SystemExit(2)
print('GPU:',torch.cuda.get_device_name(0),flush=True)
x=torch.ones((256,256),device='cuda');y=x@x
from torchvision.ops import nms
nms(torch.tensor([[0.,0.,10.,10.]],device='cuda'),torch.tensor([.9],device='cuda'),.5)
torch.cuda.synchronize()
print('Actual CUDA calculation and torchvision NMS: OK',flush=True)
