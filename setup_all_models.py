"""Install pinned models atomically. No downloads during live monitoring."""
import hashlib
import json
import shutil
import sys
import urllib.request
from pathlib import Path
from setup_model import MODELS

ROOT = Path(__file__).resolve().parent
ZOO = "https://media.githubusercontent.com/media/opencv/opencv_zoo/main/models/"
URLS = {
    **MODELS,
    "driver_behaviour.pt": "https://huggingface.co/raj5517/safedrive-model/resolve/main/yolo_safedrive.pt",
    "fire-smoke-yolov8n.onnx": "https://huggingface.co/tanzfisch/fire-smoke-yolov8n-onnx/resolve/main/fire-smoke-yolov8n.onnx",
    "face_detection_yunet.onnx": ZOO + "face_detection_yunet/face_detection_yunet_2023mar.onnx",
    "face_recognition_sface.onnx": ZOO + "face_recognition_sface/face_recognition_sface_2021dec.onnx",
}
EARBUD = "earbud-best.pt"
PART_COUNT = 37


def verified(path, spec):
    if not path.is_file() or path.stat().st_size != spec["bytes"]:
        return False
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest() == spec["sha256"]


def install(root, name, spec):
    target = root / "models" / name
    if verified(target, spec):
        print(f"{name}: verified", flush=True)
        return
    temp = target.with_name(target.name + ".download")
    try:
        if name == EARBUD:
            if target.exists():
                raise RuntimeError("Existing custom weights preserved; move them aside to restore the verified R25 checkpoint.")
            print("Restoring original trained earbud checkpoint from Git...", flush=True)
            with temp.open("wb") as output:
                for i in range(PART_COUNT):
                    with (root / "model-assets" / "earbud" / f"part-{i:03d}").open("rb") as part:
                        shutil.copyfileobj(part, output)
        else:
            print(f"Downloading {name}...", flush=True)
            request = urllib.request.Request(URLS[name], headers={"User-Agent": "ThirdEye/25"})
            with urllib.request.urlopen(request, timeout=120) as source, temp.open("wb") as out:
                while chunk := source.read(1024 * 1024):
                    out.write(chunk)
                    if out.tell() > spec["bytes"]:
                        raise RuntimeError("Unexpected model size")
        if not verified(temp, spec):
            raise RuntimeError("Model checksum or size mismatch")
        temp.replace(target)
        print(f"{name}: installed and verified", flush=True)
    finally:
        temp.unlink(missing_ok=True)


def main(root=ROOT):
    (root / "models").mkdir(exist_ok=True)
    manifest = json.loads((root / "models" / "MODEL_MANIFEST.json").read_text())
    failed = []
    for name, spec in manifest.items():
        try:
            install(root, name, spec)
        except Exception as exc:
            failed.append(name)
            print(f"WARNING: {name}: {exc}", flush=True)
    print(f"Verified {len(manifest) - len(failed)}/{len(manifest)} models.", flush=True)
    if any(name in MODELS for name in failed):
        print("Required camera models unavailable. Check internet and rerun setup.", flush=True)
        return 1
    if failed:
        print("Optional models unavailable or custom weights unverified. Check detection status in dashboard.", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
