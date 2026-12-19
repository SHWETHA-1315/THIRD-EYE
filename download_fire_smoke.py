"""One-time optional model setup. Run locally with internet access."""
from pathlib import Path
import urllib.request
from fire_smoke_model import MODEL_PATH, MODEL_URL, MODEL_CARD, verified, custom_model_info

def main():
    if custom_model_info():
        print("Locally trained fire/smoke ONNX verified and ready.")
        return
    if verified():
        print('Fire/smoke ONNX model verified and ready.')
        return
    MODEL_PATH.parent.mkdir(exist_ok=True)
    temp=MODEL_PATH.with_suffix('.download')
    try:
        print('Downloading verified YOLO fire/smoke ONNX from '+MODEL_CARD,flush=True)
        with urllib.request.urlopen(MODEL_URL,timeout=30) as source,temp.open('wb') as output:
            total=0
            while chunk:=source.read(1024*1024):
                total+=len(chunk)
                if total>30*1024*1024:
                    raise RuntimeError('Unexpected model size')
                output.write(chunk)
        if not verified(temp):
            raise RuntimeError('Model SHA256 mismatch. Not installing.')
        temp.replace(MODEL_PATH)
        print('Fire/smoke model verified and ready for offline inference.')
    finally:
        temp.unlink(missing_ok=True)

if __name__=='__main__':main()
