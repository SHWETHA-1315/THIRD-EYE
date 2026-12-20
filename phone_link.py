"""Text-only Bluetooth emergency relay. No image packets or ordinary alert queue."""
import re, threading, time
from safedrive_sender import BluetoothRelay

class PhoneLink:
 def __init__(self):
  self.lock=threading.RLock();self.relay=None;self.status='Disconnected';self.detail='';self.port='';self.busy=False;self.emergency_ready=False;self.generation=0;self.motion_supported=False;self.motion={};self.motion_busy=False;self.motion_poll_at=-1e9
 def connect(self,port):
  port=str(port).upper().strip()
  if not re.fullmatch(r'COM[1-9][0-9]{0,2}',port):raise ValueError('Enter the phone outgoing COM port, such as COM7')
  with self.lock:
   if self.busy:raise ValueError('Phone operation is in progress')
   self.generation+=1;generation=self.generation;self.emergency_ready=False;self.motion_supported=False;self.motion={};self.motion_busy=False;self.motion_poll_at=-1e9
   self.busy=True;self.status='Checking phone reply';self.port=port;old=self.relay;self.relay=None
  if old:old.close()
  threading.Thread(target=self._connect,args=(port,generation),daemon=True).start()
 def _connect(self,port,generation):
  r=BluetoothRelay(port,timeout=12)
  try:
   # Retry only a harmless PING; SOS is never retried automatically.
   last=None
   for attempt in range(3):
    try:
     reply=r.ping()
     if not (reply.get('accepted') and reply.get('status')=='CONNECTED'):raise RuntimeError(str(reply))
     break
    except Exception as exc:
     last=exc;r.close()
     with self.lock:
      if generation!=self.generation:return
     if attempt==2:raise last
     time.sleep(.7)
   if not (reply.get('accepted') and reply.get('status')=='CONNECTED'):raise RuntimeError(str(reply))
   with self.lock:
    if generation!=self.generation:r.close();return
    old=self.relay;self.relay=r;self.status='Connected';self.emergency_ready=reply.get('emergency_ready') is True
    self.detail=self.readiness_detail(reply)
    self.motion_supported=reply.get("motion_supported") is True
   if old:old.close()
  except Exception as exc:
   r.close()
   with self.lock:
    if generation==self.generation:self.status='Disconnected';self.detail='No Relay reply. Select this phone’s outgoing COM port; start Relay and select this laptop. '+str(exc)
  finally:
   with self.lock:
    if generation==self.generation:self.busy=False
 @staticmethod
 def readiness_detail(reply):
  if reply.get('emergency_ready') is True:return 'Emergency call + GPS SMS ready'+(' · '+str(reply['location_status']) if reply.get('location_status') else '')
  if 'emergency_ready' not in reply:return 'Older phone app: install latest Relay APK first'
  return str(reply.get('readiness_reason') or 'On phone: Stop relay, enable automatic call, save trusted contact, allow Phone/SMS/Location, then Start relay.')
 def refresh_readiness(self):
  # PING does not send SMS or make a call. Recheck on every arm request.
  with self.lock:
   if self.busy:raise ValueError('Phone operation in progress; try again when connected')
   if not self.relay or self.status!='Connected':raise ValueError('Connect phone first')
   relay=self.relay;generation=self.generation;self.busy=True
  try:
   reply=relay.ping()
   if not reply.get('accepted') or reply.get('status')!='CONNECTED':raise RuntimeError('Phone did not acknowledge connection')
   with self.lock:
    if generation!=self.generation:raise ValueError('Phone connection changed; reconnect')
    self.emergency_ready=reply.get('emergency_ready') is True
    self.detail=self.readiness_detail(reply)
    self.motion_supported=reply.get("motion_supported") is True
    return self.emergency_ready
  except Exception as exc:
   with self.lock:
    if generation==self.generation:
     self.emergency_ready=False;self.status='Disconnected';self.detail='Readiness check failed: '+str(exc)
   raise ValueError('Phone readiness check failed; reconnect: '+str(exc)) from exc
  finally:
   with self.lock:
    if generation==self.generation:self.busy=False
 def poll_motion(self,now):
  with self.lock:
   if not self.motion_supported or self.motion_busy or self.busy or not self.relay or self.status!='Connected' or now-self.motion_poll_at<.45:return
   self.motion_poll_at=now;self.motion_busy=True;relay=self.relay;generation=self.generation
  threading.Thread(target=self._motion,args=(relay,generation),daemon=True).start()
 def _motion(self,relay,generation):
  try:
   reply=relay.motion()
   with self.lock:
    if generation==self.generation:
     self.motion={'ready':reply.get('accepted') is True and reply.get('motion_ready') is True and reply.get('emergency_ready') is True,'impact_id':reply.get('impact_id'),'impact_age_ms':reply.get('impact_age_ms'),'received_at':time.monotonic()}
  except Exception:
   with self.lock:
    if generation==self.generation:self.motion={}
  finally:
   with self.lock:
    if generation==self.generation:self.motion_busy=False
 def send(self,message,call=False):
  with self.lock:
   if not call or self.busy or not self.relay or self.status!='Connected' or not self.emergency_ready:
    self.detail='Emergency not sent: relay unavailable or not armed on phone';return False
   self.busy=True;self.status='Sending emergency alert';relay=self.relay;generation=self.generation
  threading.Thread(target=self._send,args=(relay,generation,message),daemon=True).start();return True
 def _send(self,relay,generation,message):
  try:
   result=relay.send_sos(message,call=True)
   detail=('Phone accepted request: ' if result.get('accepted') else 'Phone rejected request: ')+str(result.get('status','unknown'))
   with self.lock:
    if generation==self.generation:self.status='Connected';self.detail=detail
  except Exception as e:
   with self.lock:
    if generation==self.generation:self.status='Disconnected';self.emergency_ready=False;self.detail='Emergency outcome unknown; check phone log: '+str(e)
  finally:
   with self.lock:
    if generation==self.generation:self.busy=False
 def snapshot(self):
  with self.lock:return {'status':self.status,'detail':self.detail,'port':self.port,'emergency_ready':self.emergency_ready,'motion_supported':self.motion_supported,'motion':dict(self.motion)}
 def close(self):
  with self.lock:
   self.generation+=1;relay=self.relay;self.relay=None;self.status='Disconnected';self.detail='';self.busy=False;self.emergency_ready=False;self.motion_supported=False;self.motion={};self.motion_busy=False
  if relay:relay.close()
