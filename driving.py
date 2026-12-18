"""Temporal driving demo rules. Timings are demo defaults, not safety standards."""
from collections import deque
from dataclasses import dataclass
import math

@dataclass
class Signals:
    face_valid: bool = False
    calibrating: bool = False
    hands_visible: int = 0
    wheel_known: bool = False
    hands_in_wheel: int = 0
    face_hands: int = 0
    near_mouth: bool = False
    near_chest: bool = False
    head_away: bool = False
    phone: bool = False
    phone_ear: bool = False
    bottle_mouth: bool = False

RULES={
 'PHONE_USE':('CRITICAL',150,'Put the phone away. Focus on driving.'),
 'PHONE_CALL':('CRITICAL',136,'Possible phone call. Put the phone away.'),
 'BOTH_HANDS_FACE':('WARNING',90,'Keep both hands away from your face. Keep your view clear.'),
 'BOTH_HANDS_AWAY':('CRITICAL',105,'Both hands are outside the wheel area. Hold the steering wheel.'),
 'HEAD_AWAY':('WARNING',80,'Look ahead. Focus on driving.'),
 'REPEATED_TURNS':('WARNING',75,'Repeated head turns. Focus on driving.'),
 'ONE_HAND_AWAY':('WARNING',70,'One hand has stayed away from the wheel. Keep both hands on the wheel.'),
 'CHEST':('WARNING',65,'Are you okay? Hand held near your chest. Pull over safely if you feel unwell.'),
 'REPEATED_MOUTH':('WARNING',60,'Repeated hand-to-mouth movement. Avoid eating while driving.'),
 'DRINKING':('ADVISORY',50,'Possible drinking. Keep your attention on driving and stop safely before drinking.'),
}

class DrivingRules:
    def __init__(self): self.reset()
    def reset(self):
        self.last=None; self.timers={};self.turns=deque();self.mouths=deque()
        self.turn_counted=False;self.mouth_counted=False;self.previous=set()
    def update(self,now,s):
        if self.last is not None and now<self.last:raise ValueError('timestamps must increase')
        if self.last is not None and now-self.last>.5:self.reset()
        self.last=now
        if not s.face_valid or s.calibrating:
            self.reset();self.last=now
            return {'alerts':[],'new_alerts':[],'timers':{},'turns_10s':0,'mouth_cycles_60s':0,'status':'Face setup in progress' if s.calibrating else 'Face not clear; action readings unavailable'}
        flags={
          'BOTH_HANDS_AWAY':s.wheel_known and s.hands_visible==2 and s.hands_in_wheel==0,
          'ONE_HAND_AWAY':s.wheel_known and s.hands_visible==2 and s.hands_in_wheel==1,
          'BOTH_HANDS_FACE':s.face_hands==2,'CHEST':s.near_chest,
          'HEAD_AWAY':s.head_away,'MOUTH':s.near_mouth,
          'PHONE_USE':s.phone and not s.phone_ear,'PHONE_CALL':s.phone and s.phone_ear,
          'DRINKING':s.bottle_mouth,
        }
        times={}
        for key,flag in flags.items():
            if flag:self.timers.setdefault(key,now)
            else:self.timers.pop(key,None)
            times[key]=round(max(0,now-self.timers[key]),2) if key in self.timers else 0
        if not s.head_away:self.turn_counted=False
        elif times['HEAD_AWAY']>=.25 and not self.turn_counted:self.turns.append(now);self.turn_counted=True
        # Count separate approach/withdrawal cycles, not successive video frames.
        if not s.near_mouth:self.mouth_counted=False
        elif times['MOUTH']>=.3 and not self.mouth_counted:self.mouths.append(now);self.mouth_counted=True
        while self.turns and self.turns[0]<now-10:self.turns.popleft()
        while self.mouths and self.mouths[0]<now-60:self.mouths.popleft()
        delays={'BOTH_HANDS_AWAY':.7,'ONE_HAND_AWAY':1.5,'BOTH_HANDS_FACE':.5,'CHEST':5,'HEAD_AWAY':3,'PHONE_USE':.6,'PHONE_CALL':.6,'DRINKING':1.2}
        active={key for key,delay in delays.items() if flags[key] and times[key]>=delay}
        if len(self.turns)>=3:active.add('REPEATED_TURNS')
        # First five cycles allowed; sixth within 60 sec warns. Bottle/phone can also cause this motion.
        if len(self.mouths)>=6:active.add('REPEATED_MOUTH')
        alerts=[]
        for key in sorted(active,key=lambda k:RULES[k][1],reverse=True):
            severity,priority,message=RULES[key]
            alerts.append({'code':key,'severity':severity,'priority':priority,'message':message,'seconds':times.get(key,0)})
        new=[a for a in alerts if a['code'] not in self.previous];self.previous=active
        status='No action warning'
        if not s.wheel_known:status='Set wheel area to enable hands-away alerts'
        elif s.hands_visible<2:status='Both hands are not clearly visible; wheel contact is unknown'
        return {'alerts':alerts,'new_alerts':new,'timers':times,'turns_10s':len(self.turns),'mouth_cycles_60s':len(self.mouths),'status':status}

def validate_wheel(value):
    if value is None:return None
    if not isinstance(value,list) or len(value)!=4:raise ValueError('Wheel area needs four coordinates')
    if any(isinstance(x,bool) or not isinstance(x,(int,float)) or not math.isfinite(x) for x in value):raise ValueError('Invalid wheel coordinates')
    x1,y1,x2,y2=value
    if not(0<=x1<x2<=1 and 0<=y1<y2<=1 and x2-x1>=.08 and y2-y1>=.08):raise ValueError('Draw a larger rectangle inside the camera view')
    return list(value)

def signals_from_landmarks(hands,poses,faces,pose,quality,calibrating,wheel,objects,width,height):
    s=Signals(face_valid=quality=='TRACKED',calibrating=calibrating)
    if not s.face_valid or not faces:return s
    face=faces[0]
    xmin,xmax=min(p.x for p in face),max(p.x for p in face)
    ymin,ymax=min(p.y for p in face),max(p.y for p in face)
    fw=xmax-xmin;fh=ymax-ymin
    if fw<=0 or fh<=0:return s
    palms=[];wrists=[]
    for hand in hands[:2]:
        pts=[hand[i] for i in (0,5,9,13,17)]
        if all(0<=p.x<=1 and 0<=p.y<=1 for p in pts):
            palms.append((sum(p.x for p in pts)/5,sum(p.y for p in pts)/5));wrists.append((hand[0].x,hand[0].y))
    s.hands_visible=len(palms);s.wheel_known=wheel is not None
    if wheel:
        x1,y1,x2,y2=wheel
        # Region overlap proxy, never a physical grip sensor.
        s.hands_in_wheel=sum(any(x1<=x<=x2 and y1<=y<=y2 for x,y in (p,w)) for p,w in zip(palms,wrists))
    s.face_hands=sum(xmin-fw*.2<=x<=xmax+fw*.2 and ymin-fh*.15<=y<=ymax+fh*.15 for x,y in palms)
    mouth=((face[13].x+face[14].x)/2,(face[13].y+face[14].y)/2)
    def near(a,b,r):return math.hypot((a[0]-b[0])*width,(a[1]-b[1])*height)<=r
    radius=fw*width*.45
    s.near_mouth=any(near(p,mouth,radius) for p in palms)
    if poses:
        a,b=poses[0][11],poses[0][12]
        if min(getattr(a,'visibility',0),getattr(b,'visibility',0))>=.65:
            span=math.hypot((a.x-b.x)*width,(a.y-b.y)*height)
            if span>width*.12:
                ax=((b.x-a.x)*width/span,(b.y-a.y)*height/span)
                down=(-ax[1],ax[0])
                if down[1]<0:down=(-down[0],-down[1])
                chest=((a.x+b.x)/2+down[0]*span*.3/width,(a.y+b.y)/2+down[1]*span*.3/height)
                s.near_chest=any(near(p,chest,span*.34) for p in palms)
    s.head_away=bool(pose and (abs(pose[0])>25 or abs(pose[1])>25))
    # Require a fresh object box near a visible hand and the driver's face/body region.
    for obj in objects:
        if obj['score']<.45:continue
        x1,y1,x2,y2=obj['box'];cx,cy=(x1+x2)/2,(y1+y2)/2
        held=any(x1-fw*.25<=x<=x2+fw*.25 and y1-fh*.25<=y<=y2+fh*.25 for x,y in palms)
        driver_zone=xmin-fw<=cx<=xmax+fw and ymin-fh*.25<=cy<=ymax+fh*2
        if not held or not driver_zone:continue
        if obj['label']=='cell phone':
            s.phone=True
            s.phone_ear=bool(ymin<=cy<=ymin+fh*.8 and (cx<xmin+fw*.35 or cx>xmax-fw*.35))
        elif obj['label'] in ('bottle','cup'):
            # Mouth must be in/near object box, not merely a bottle on the desk.
            s.bottle_mouth=bool(x1-fw*.2<=mouth[0]<=x2+fw*.2 and y1-fh*.12<=mouth[1]<=y2+fh*.12) or s.bottle_mouth
    return s
