from datetime import datetime, timezone, timedelta
from pathlib import Path
import csv, threading
IST=timezone(timedelta(hours=5,minutes=30))
class MinuteLog:
 def __init__(self,root):self.root=Path(root);self.session=datetime.now(IST).isoformat();self.last=None;self.previous_blink=0;self.previous_yawn=0
 def update(self,data):
  now=datetime.now(IST); key=now.strftime('%Y-%m-%d %H:%M')
  if self.last==key:return
  self.last=key
  blink=data.get('blink_total',0);yawn=data.get('yawn_total',0)
  self.root.mkdir(parents=True,exist_ok=True);path=self.root/(now.strftime('%Y-%m-%d')+'.csv');fresh=not path.exists()
  with path.open('a',encoding='utf-8',newline='') as f:
   w=csv.writer(f)
   if fresh:w.writerow(['session_ist','timestamp_ist','blink_rolling_60s','yawn_rolling_60s','blink_total','yawn_total','observed_seconds','perclos','risk','stage','face_quality'])
   w.writerow([self.session,now.isoformat(timespec='seconds'),data.get('counts_60s',{}).get('Blink',''),data.get('yawns_60s',''),blink,yawn,data.get('observed_seconds',''),data.get('perclos',''),data.get('driver_risk',''),data.get('stage',''),data.get('face_quality','')])
