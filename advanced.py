"""Offline temporal cues. Unknown inputs stay unknown; not a validated safety system."""
from collections import deque
import math
import statistics
import sqlite3
from contextlib import closing
import json
from datetime import datetime, timezone
from pathlib import Path

FEATURES = {
 'eyes': ['Eye closure','Possible microsleep','Blink frequency','Blink duration','PERCLOS','Gaze','Slow blinks'],
 'face': ['Yawning','Yawn frequency','Head nodding','Head pose','Face missing','Face obstruction','Eye rubbing'],
 'behaviour': ['Phone use','Eating','Drinking','Smoking / visible smoke','Fire / flames','Hand position','Seat belt','Body posture','Conversation distraction','Sudden slumping'],
 'advanced': ['Predictive fatigue','Personal calibration','Recovery verification','Multi-signal fusion','Continuous driving','AI Black Box','Camera reliability']}
ALERTS={'GAZE_AWAY':('WARNING',79,'Sustained gaze away. Look ahead.'),'SLOW_BLINK':('ADVISORY',48,'Repeated slow blinks. Consider a rest break.'),'HEAD_NOD':('WARNING',84,'Possible fatigue-related head nod.'),'EYE_RUB':('ADVISORY',55,'Repeated hand movement near eye.'),'EATING':('WARNING',63,'Possible eating. Stop safely before eating.'),'SMOKING':('WARNING',65,'Possible smoking detected.'),'SEATBELT':('WARNING',68,'Possible unfastened seat belt. Verify before driving.'),'POSTURE':('ADVISORY',58,'Sustained change in sitting posture.'),'CONVERSATION':('ADVISORY',54,'Head turned with mouth movement; possible distraction.'),'SLUMP':('CRITICAL',140,'Sudden posture change. Stop safely if unwell.'),'CAMERA_QUALITY':('WARNING',86,'Monitoring unreliable. Check camera and lighting.'),'FATIGUE_TREND':('ADVISORY',57,'Multiple fatigue indicators increasing. Consider a rest break.'),'RECOVERY_PENDING':('WARNING',88,'Alertness has not visibly recovered. Stop safely when possible.'),'ONE_HAND_AWAY':('WARNING',120,'One hand outside configured wheel area.'),'BOTH_HANDS_AWAY':('CRITICAL',140,'Both hands outside configured wheel area.')}

def distance(a,b,w,h):return math.hypot((a.x-b.x)*w,(a.y-b.y)*h)
def landmarks_cues(faces,hands,poses,objects,w,h,custom_fresh=False):
    out={'gaze':None,'eye_rub':None,'torso':None,'eating':None,'smoking':None,'seatbelt':None}
    if faces:
        f=faces[0]
        if len(f)>=478:
            ratios=[]
            for iris,a,b in [(468,33,133),(473,362,263)]:
                span=distance(f[a],f[b],w,h)
                if span>2:
                    # Project iris onto eye horizontal axis, robust to modest head roll.
                    dx=(f[b].x-f[a].x)*w;dy=(f[b].y-f[a].y)*h
                    ratios.append(((f[iris].x-f[a].x)*w*dx+(f[iris].y-f[a].y)*h*dy)/(span*span))
            if len(ratios)==2:out['gaze']=sum(ratios)/2
        if hands:
            eyes=[f[33],f[133],f[362],f[263]]; scale=distance(f[33],f[263],w,h)
            out['eye_rub']=any(distance(hand[i],e,w,h)<.19*scale for hand in hands for i in (4,8,12,16,20) for e in eyes)
        else:out['eye_rub']=False
        mouth=f[13];fw=abs(f[454].x-f[234].x);fh=abs(f[152].y-f[10].y)
        def near_mouth(obj):
            x1,y1,x2,y2=obj['box'];return x1-fw*.2<=mouth.x<=x2+fw*.2 and y1-fh*.15<=mouth.y<=y2+fh*.15
        def held(obj):
            x1,y1,x2,y2=obj['box'];return any(x1-fw*.2<=hand[i].x<=x2+fw*.2 and y1-fh*.2<=hand[i].y<=y2+fh*.2 for hand in hands for i in (0,4,8,12))
        out['eating']=any(o['label'] in {'banana','apple','sandwich','orange','broccoli','carrot','hot dog','pizza','donut','cake'} and near_mouth(o) and held(o) for o in objects)
        if custom_fresh:
            # Cigarette close to driver's mouth is a possible smoking cue, not proof.
            out['smoking']=any(o.get('custom') and o['label']=='cigarette' and near_mouth(o) for o in objects)
    if poses:
        p=poses[0];a,b=p[11],p[12];nose=p[0]
        if min(getattr(x,'visibility',0) for x in (a,b,nose))>=.65:
            span=distance(a,b,w,h)
            if span> w*.12:
                sx=(a.x+b.x)/2;sy=(a.y+b.y)/2
                out['torso']=[(nose.x-sx)*w/span,(nose.y-sy)*h/span,sy*h/span]
                # Only explicit classifications overlapping the driver's visible torso.
                # Never infer an unfastened belt from absence of a box.
                hips=[p[i] for i in (23,24)]
                if custom_fresh and all(getattr(k,'visibility',0)>=.65 and 0<=k.x<=1 and 0<=k.y<=1 for k in (a,b,*hips)):
                    xlo=max(0,min(a.x,b.x,*(k.x for k in hips))-.04)
                    xhi=min(1,max(a.x,b.x,*(k.x for k in hips))+.04)
                    ylo=min(a.y,b.y); yhi=max(k.y for k in hips)
                    matches=set()
                    for o in objects:
                        if not o.get('custom') or o['label'] not in ('seatbelt_fastened','seatbelt_unfastened'):continue
                        x1,y1,x2,y2=o['box']
                        ix=max(0,min(xhi,x2)-max(xlo,x1)); iy=max(0,min(yhi,y2)-max(ylo,y1))
                        if ix*iy>=.35*max((x2-x1)*(y2-y1),1e-9) and ix*iy>0:
                            matches.add(o['label'])
                    if len(matches)==1:out['seatbelt']='seatbelt_fastened' in matches
    return out

class Advanced:
    def __init__(self):self.reset()
    def reset(self):
        self.last=None;self.closed=None;self.open_seen=False;self.blinks=deque();self.minute_bucket=None;self.minute_blinks=0;self.timers={};self.gaze_samples=[];self.torso_samples=[];self.gaze_base=None;self.torso_base=None;self.calibrated=False;self.pitches=deque();self.nods=deque();self.trends=deque();self.recovery=None;self.recovery_clear=None;self.last_recovery='Not required';self.previous=set();self.fatigue_events=deque();self.last_fatigue=False
    def update(self,t,d,c,brightness,blur,signals,custom=False):
        gap=self.last is not None and t-self.last>.5
        if gap:self.closed=None;self.open_seen=False;self.timers.clear();self.pitches.clear();self.recovery_clear=None
        self.last=t
        valid=d.get('ear') is not None and d.get('stage') not in ('CALIBRATING','UNAVAILABLE')
        calibrating=d.get('calibrating',False)
        if calibrating:
            if self.calibrated:self.reset();self.last=t
            if d.get('ear') is not None and d.get('calibration_seconds',0)>0:
                if c['gaze'] is not None:self.gaze_samples.append(c['gaze'])
                if c['torso'] is not None:self.torso_samples.append(c['torso'])
            else:self.gaze_samples.clear();self.torso_samples.clear()
        elif valid and not self.calibrated:
            self.gaze_base=statistics.median(self.gaze_samples) if self.gaze_samples else None
            self.torso_base=[statistics.median(x[i] for x in self.torso_samples) for i in range(3)] if self.torso_samples else None
            self.calibrated=True
        def duration(k,flag):
            if flag is True:self.timers.setdefault(k,t);return t-self.timers[k]
            self.timers.pop(k,None);return 0
        minute_bucket=int(max(0,t)//60)
        if self.minute_bucket is None or minute_bucket!=self.minute_bucket:
            self.minute_bucket=minute_bucket;self.minute_blinks=0
        if valid:
            is_closed=d['ear']<d['settings']['ear_threshold']
            if is_closed and self.open_seen and self.closed is None:self.closed=t
            if not is_closed:
                if self.closed is not None and .05<=t-self.closed<=1.0:
                    self.blinks.append((t,t-self.closed));self.minute_blinks+=1
                self.closed=None;self.open_seen=True
        else:self.closed=None;self.open_seen=False
        while self.blinks and t-self.blinks[0][0]>60:self.blinks.popleft()
        slow=sum(v>=.35 for _,v in self.blinks)
        pitch=d['pose'][1] if valid and d.get('pose') else None
        if pitch is not None:self.pitches.append((t,pitch))
        else:self.pitches.clear()
        while self.pitches and t-self.pitches[0][0]>2:self.pitches.popleft()
        nod=bool(len(self.pitches)>3 and max(p for _,p in self.pitches)-min(p for _,p in self.pitches)>18 and abs(pitch or 0)<12)
        if nod and (not self.nods or t-self.nods[-1]>2):self.nods.append(t)
        while self.nods and t-self.nods[0]>60:self.nods.popleft()
        gaze=None if not valid or c['gaze'] is None or self.gaze_base is None or d['closed_seconds']>.15 else abs(c['gaze']-self.gaze_base)>.18
        torso=c['torso'];base=self.torso_base
        posture=None if not valid or torso is None or base is None else abs(torso[0]-base[0])>.3 or abs(torso[1]-base[1])>.35 or abs(torso[2]-base[2])>.4
        # Body pose can remain usable when the face turns downward. Do not infer slump from a missing pose.
        slump=None if calibrating or not self.calibrated or torso is None or base is None or brightness<25 or blur<18 else (torso[1]-base[1]>.4 and torso[2]-base[2]>.2)
        head_away=valid and signals.head_away
        quality=d.get('face_quality','');camera_bad=brightness<25 or blur<18 or quality!='TRACKED'
        visual_smoke=c.get('visual_smoke') if valid and not calibrating else None
        cigarette=c['smoking'] if valid and custom else None
        smoking=True if visual_smoke is True or cigarette is True else False if visual_smoke is False or cigarette is False else None
        seatbelt=c['seatbelt'] if valid and custom and not camera_bad and not calibrating else None
        flags={'GAZE_AWAY':(gaze,2),'SLOW_BLINK':(valid and slow>=3,0),'HEAD_NOD':(valid and bool(self.nods) and t-self.nods[-1]<2,0),'EYE_RUB':(c['eye_rub'] if valid else None,.8),'EATING':(c['eating'] if valid else None,.7),'SMOKING':(smoking,.8),'SEATBELT':(seatbelt is False if seatbelt is not None else None,2),'POSTURE':(posture,3),'CONVERSATION':(head_away and d.get('mar',0) is not None and d['mar']>.18 and d['mar']<d['settings']['mar_threshold'],1.2),'SLUMP':(slump,.7),'CAMERA_QUALITY':(camera_bad,1)}
        active=[]
        def add(code,seconds=0):
            severity,priority,message=ALERTS[code];active.append(dict(code=code,severity=severity,priority=priority,message=message,seconds=round(seconds,2),object_only=code=='CAMERA_QUALITY'))
        for k,(flag,limit) in flags.items():
            seconds=duration(k,flag)
            if flag is True and seconds>=limit and (not calibrating or k=='CAMERA_QUALITY'):add(k,seconds)
        for alert in active:
            if alert['code']=='SMOKING' and visual_smoke is True:
                alert['message']='Possible smoke or vapour detected. Keep the driver area smoke-free.'
        cues=None
        if valid:
            cues=min(100,round((d.get('score') or 0)*.7+min(15,slow*4)+min(10,len(self.nods)*5)+min(10,d.get('yawns_60s',0)*3)))
            self.trends.append((t,cues))
        while self.trends and t-self.trends[0][0]>60:self.trends.popleft()
        predictive=valid and len(self.trends)>5 and self.trends[-1][0]-self.trends[0][0]>=15 and cues>=35 and cues-statistics.mean(v for _,v in list(self.trends)[:max(1,len(self.trends)//3)])>=10 and sum([slow>=2,len(self.nods)>0,d.get('yawns_60s',0)>0,d.get('perclos',0)>15])>=2
        if predictive:add('FATIGUE_TREND')
        fatigue=valid and (d.get('closed_seconds',0)>=d['settings']['eye_seconds'] or predictive)
        if fatigue and not self.last_fatigue:self.fatigue_events.append(t)
        self.last_fatigue=fatigue
        while self.fatigue_events and t-self.fatigue_events[0]>900:self.fatigue_events.popleft()
        danger=valid and (d.get('closed_seconds',0)>=d['settings']['eye_seconds'] or any(a['code']=='SLUMP' for a in active))
        if danger and self.recovery is None:self.recovery=t;self.last_recovery='Awaiting visible recovery'
        if self.recovery is not None:
            clear=valid and not danger and d['closed_seconds']==0 and not head_away and not camera_bad and gaze is not True
            if clear:
                if self.recovery_clear is None:self.recovery_clear=t
                if t-self.recovery_clear>=3:self.last_recovery='Visible cues recovered (not proof of fitness)';self.recovery=None;self.recovery_clear=None
            else:self.recovery_clear=None
            if self.recovery is not None and t-self.recovery>=5 and valid:add('RECOVERY_PENDING')
        risk=max([d.get('score') or 0,cues or 0]+[a['priority'] for a in active if a['code']!='CAMERA_QUALITY']) if valid else None
        readings={'blink_frequency_60s':self.minute_blinks if valid else None,'blink_count_this_minute':self.minute_blinks if valid else None,'minute_index':self.minute_bucket if valid else None,'last_blink_ms':round(self.blinks[-1][1]*1000) if valid and self.blinks else None,'slow_blinks_60s':slow if valid else None,'gaze_away':gaze,'head_nods_60s':len(self.nods) if valid else None,'eye_rubbing':c['eye_rub'] if valid else None,'eating':c['eating'] if valid else None,'smoking':smoking,'smoking_visual':visual_smoke,'seatbelt_fastened':seatbelt,'posture_changed':posture,'slump':slump,'conversation_proxy':flags['CONVERSATION'][0] if valid else None,'face_missing':quality.startswith('FACE NOT VISIBLE'),'possible_obstruction':None if quality.startswith('FACE NOT VISIBLE') else quality!='TRACKED','camera_reliability':'Unreliable' if camera_bad else 'Clear','blur_variance':round(blur,1),'fatigue_trend':'Rising' if predictive else 'No rising pattern detected' if valid else 'Unknown','fatigue_score':cues,'driver_risk':min(100,risk) if risk is not None else None,'recovery':self.last_recovery,'session_seconds':round(t),'hand_position':f'{signals.hands_in_wheel}/2 in wheel region' if signals.wheel_known and signals.hands_visible==2 else 'Unknown: set wheel area and show both hands','custom_model':custom,'calibrated':self.calibrated}
        return readings,active

class BlackBox:
    def __init__(self,path):self.path=Path(path);self.session=None;self.previous=None
    def start(self):self.session=datetime.now(timezone.utc).isoformat();self.previous=None
    def record(self,t,data):
        if self.session is None:return
        alerts=tuple(sorted(a['code'] for a in data.get('active_alerts',[]) if a['severity'] in ('WARNING','CRITICAL')))
        if alerts==self.previous:return
        self.previous=alerts
        if not alerts:return
        self.path.parent.mkdir(parents=True,exist_ok=True)
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute('CREATE TABLE IF NOT EXISTS events(session TEXT, seconds REAL, utc TEXT, codes TEXT, telemetry TEXT)')
            db.execute('INSERT INTO events VALUES(?,?,?,?,?)',(self.session,round(t,2),datetime.now(timezone.utc).isoformat(),json.dumps(alerts),json.dumps(data.get('advanced',{}))))
    def events(self):
        if not self.path.exists() or not self.session:return []
        with closing(sqlite3.connect(self.path)) as db, db:
            return [{'seconds':t,'utc':u,'codes':json.loads(c),'telemetry':json.loads(m)} for t,u,c,m in db.execute('SELECT seconds,utc,codes,telemetry FROM events WHERE session=? ORDER BY seconds',(self.session,))]
