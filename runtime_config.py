"""Bound CPU parallelism before native libraries initialise; do not saturate every core."""
import os
import threading

# Multiple inference workers run concurrently. One BLAS pool per worker can
# otherwise oversubscribe a laptop CPU and delay the safety-critical face loop.
for name in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ.setdefault(name, "2")
_lock = threading.Lock()
_configured = False

def configure_torch():
    global _configured
    import torch
    with _lock:
        if not _configured:
            torch.set_num_threads(2)
            try:
                torch.set_num_interop_threads(1)
            except RuntimeError:
                pass  # Another library may already have started inter-op work.
            _configured = True
    return 0 if torch.cuda.is_available() else "cpu"


def use_half(device):
    return str(device) != 'cpu' and os.environ.get('THIRD_EYE_FP16','0') == '1'
