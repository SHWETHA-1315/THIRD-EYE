"""Explicit opt-in face enrolment; unknown-driver snapshots are local unless owner transfer is enabled."""
import csv, re, threading, time
from datetime import datetime, timedelta, timezone
from pathlib import Path

class FaceRegistry:
 def __init__(self,root):
  self.root=Path(root);self.path=self.root/'private_faces';self.lock=threading.RLock();self.status='Disabled';self.name=None;self.enabled=False;self.last_snapshot=0;self.last_snapshot_path=None;self.last_attendance={};self.worker=None;self._cached_status={'enabled':False,'name':None,'status':'Disabled'}
 def _init(self):
  import cv2
  if getattr(self,'detector',None):return
  self.detector=cv2.FaceDetectorYN.create(str(self.root/'models'/'face_detection_yunet.onnx'),'',(320,320),0.85,0.3,5000)
  self.recognizer=cv2.FaceRecognizerSF.create(str(self.root/'models'/'face_recognition_sface.onnx'),'')
 def features(self,jpeg):
  import cv2,numpy as np
  self._init(); frame=cv2.imdecode(np.frombuffer(jpeg,np.uint8),cv2.IMREAD_COLOR)
  if frame is None:raise ValueError('Camera image unavailable')
  h,w=frame.shape[:2];self.detector.setInputSize((w,h));_,faces=self.detector.detect(frame)
  if faces is None or len(faces)!=1:raise ValueError('Show exactly one clear face')
  f=faces[0]; x,y,fw,fh=map(int,f[:4])
  if fw<80 or fh<80:raise ValueError('Move closer to the camera')
  aligned=self.recognizer.alignCrop(frame,f);feature=self.recognizer.feature(aligned)
  return frame,feature
 def register(self,name,jpeg):
  import numpy as np
  name=str(name).strip()
  if not re.fullmatch(r"[\w .'-]{1,40}",name,flags=re.UNICODE):raise ValueError('Enter a name of 1–40 letters or numbers')
  if not jpeg:raise ValueError('Start camera first')
  with self.lock:
   _,feat=self.features(jpeg);self.path.mkdir(parents=True,exist_ok=True)
   import hashlib
   key=hashlib.sha256(name.casefold().encode()).hexdigest()[:24]
   np.savez_compressed(self.path/(key+'.npz'),name=name,embedding=feat)
   self.status='Registered '+name
 def process_async(self,jpeg):
  if not self.enabled or not jpeg or (self.worker and self.worker.is_alive()):return
  if time.monotonic()-getattr(self,'last_run',0)<2:return
  self.last_run=time.monotonic();self.worker=threading.Thread(target=self._process,args=(jpeg,),daemon=True);self.worker.start()
 def _process(self,jpeg):
  import cv2,numpy as np
  try:
   with self.lock:
    if not self.enabled:return
    frame,feat=self.features(jpeg);best=None;score=0
    for file in self.path.glob('*.npz') if self.path.exists() else []:
     with np.load(file,allow_pickle=False) as item:
      s=float(self.recognizer.match(item['embedding'],feat,cv2.FaceRecognizerSF_FR_COSINE))
      if s>score:score=s;best=str(item['name'])
    name=best if score>=0.50 else 'Anonymous'
    was_anonymous=self.name=='Anonymous'
    self.name=name;self.status='Possible match' if name!='Anonymous' else 'Unrecognized face';now=datetime.now(timezone(timedelta(hours=5,minutes=30)))
    if name!='Anonymous':
     key=(name,now.date().isoformat())
     existing=self.path/'attendance.csv'
     if key not in self.last_attendance and existing.exists():
      with existing.open(encoding='utf-8',newline='') as records:
       if any(row.get('name')==name and row.get('timestamp_ist','').startswith(key[1]) for row in csv.DictReader(records)):self.last_attendance[key]=True
     if key not in self.last_attendance:
      self.path.mkdir(parents=True,exist_ok=True);f=self.path/'attendance.csv';exists=f.exists()
      with f.open('a',newline='',encoding='utf-8') as out:
       w=csv.writer(out)
       if not exists:w.writerow(['timestamp_ist','name','status'])
       w.writerow([now.isoformat(timespec='seconds'),name,'Possible present - review'])
      self.last_attendance[key]=True
    elif not was_anonymous:
     folder=self.path/'anonymous';folder.mkdir(parents=True,exist_ok=True)
     snapshot_path=folder/(now.strftime('%Y%m%d-%H%M%S')+'.jpg')
     if cv2.imwrite(str(snapshot_path),frame,[cv2.IMWRITE_JPEG_QUALITY,78]):
      self.last_snapshot_path=str(snapshot_path);self.last_snapshot=time.monotonic()
  except ValueError as e:
   with self.lock:self.name=None;self.status=str(e)
  except Exception as e:
   with self.lock:self.name=None;self.status='Face recognition unavailable: '+str(e)
 def emergency_snapshot(self,jpeg):
  if not self.enabled or not jpeg:return None
  folder=self.path/'emergency';folder.mkdir(parents=True,exist_ok=True)
  now=datetime.now(timezone(timedelta(hours=5,minutes=30)))
  path=folder/(now.strftime('%Y%m%d-%H%M%S-%f')+'.jpg')
  path.write_bytes(jpeg)
  return str(path)
 def snapshot(self):
  # Recognition holds this lock while running native inference and writing
  # attendance. Status polling must never wait for that background work.
  acquired=self.lock.acquire(blocking=False)
  try:
   if acquired:self._cached_status={'enabled':self.enabled,'name':self.name,'status':self.status,'snapshot_path':self.last_snapshot_path}
   result=dict(self._cached_status)
   result['busy']=not acquired
   if not self.enabled:result.update(enabled=False,name=None,status='Disabled',snapshot_path=None)
   else:result['enabled']=True
   return result
  finally:
   if acquired:self.lock.release()


 def list_registered(self):
  """Return registered driver names only; never expose biometric embeddings."""
  import numpy as np
  names=[]
  with self.lock:
   files=sorted(self.path.glob('*.npz')) if self.path.exists() else []
   for file in files:
    try:
     with np.load(file,allow_pickle=False) as item:
      raw=item['name']
      name=str(raw.item() if hasattr(raw,'item') else raw).strip()
     if name and name not in names:names.append(name)
    except Exception:
     continue
  return names
