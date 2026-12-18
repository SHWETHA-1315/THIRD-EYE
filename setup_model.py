"""One-time setup downloads; runtime has no network requests."""
from pathlib import Path
import urllib.request
import zipfile
ROOT=Path(__file__).resolve().parent/'models'
BASE='https://storage.googleapis.com/mediapipe-models/'
MODELS={
'face_landmarker.task':BASE+'face_landmarker/face_landmarker/float16/1/face_landmarker.task',
'hand_landmarker.task':BASE+'hand_landmarker/hand_landmarker/float16/1/hand_landmarker.task',
'pose_landmarker_lite.task':BASE+'pose_landmarker/pose_landmarker_lite/float16/1/pose_landmarker_lite.task',
'efficientdet_lite0.tflite':BASE+'object_detector/efficientdet_lite0/int8/1/efficientdet_lite0.tflite'}
def main():
    ROOT.mkdir(exist_ok=True)
    for name,url in MODELS.items():
        path=ROOT/name
        if path.suffix=='.tflite' and path.is_file() and path.stat().st_size>1000000 and path.read_bytes()[4:8]==b'TFL3':
            print(name+' ready');continue
        if path.is_file() and zipfile.is_zipfile(path):
            with zipfile.ZipFile(path) as z:
                if z.testzip() is None:
                    print(name+' ready');continue
        temp=path.with_suffix('.download')
        try:
            print('Downloading '+name,flush=True)
            with urllib.request.urlopen(url,timeout=90) as source,temp.open('wb') as out:
                while chunk:=source.read(1024*1024): out.write(chunk)
            if path.suffix=='.tflite':
                if temp.stat().st_size<1000000 or temp.read_bytes()[4:8]!=b'TFL3':raise RuntimeError('Invalid object model')
            else:
                with zipfile.ZipFile(temp) as z:
                    if z.testzip() is not None: raise RuntimeError('Model integrity check failed')
            temp.replace(path)
        finally: temp.unlink(missing_ok=True)
    print('All models ready for offline use.')
if __name__=='__main__':main()
