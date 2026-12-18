"""One-time explicit download, verified against the publisher's SHA256."""
import urllib.request
import shutil
from behaviour_model import MODEL_PATH, MODEL_URL, verified, load_model


def download():
    if verified(MODEL_PATH):
        print('Verified SafeDrive checkpoint already present.'); return
    MODEL_PATH.parent.mkdir(parents=True,exist_ok=True)
    temp=MODEL_PATH.with_suffix('.download')
    try:
        print('Downloading SafeDrive YOLOv8n (~6.26 MB)...',flush=True)
        request=urllib.request.Request(MODEL_URL,headers={'User-Agent':'DriverMonitor/1.0'})
        with urllib.request.urlopen(request,timeout=90) as src,temp.open('wb') as dst:
            shutil.copyfileobj(src,dst)
        if not verified(temp): raise RuntimeError('SHA256 mismatch. Model rejected; no unverified weights installed.')
        temp.replace(MODEL_PATH)
        print('Download complete; checksum verified.')
    finally:
        temp.unlink(missing_ok=True)


def main():
    download()
    import numpy as np
    model,labels=load_model()
    model.predict(np.zeros((480,640,3),dtype=np.uint8),imgsz=640,classes=list(labels),verbose=False)
    print('PASS: model loaded, required classes verified, blank-frame inference completed.')
    print('Live cigarette and seatbelt accuracy must be tested with a stationary vehicle.')

if __name__=='__main__':main()
