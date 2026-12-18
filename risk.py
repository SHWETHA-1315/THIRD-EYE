"""Timestamp-based fatigue fusion. All thresholds are prototype rules, not medical estimates."""
from collections import deque
from statistics import median
from math import isfinite

class Risk:
    def __init__(self):
        self.reset()
    def reset(self):
        self.baseline=None; self.calibrated_at=None; self.samples=[]; self.cal_time=0.; self.last=None; self.prev_valid=False; self.cal_prev=False
        self.prev_closed=False; self.closed_at=None; self.mouth_at=None; self.away_at=None; self.lost_at=None
        self.yawn_latched=False; self.yawns=deque(); self.blinks=deque(); self.intervals=deque(); self.pending=[]
        self.score=None; self.last_event=None; self.events=[]; self.total_yawns=0; self.total_blinks=0
    def update(self,t,ear=None,mar=None,pose=None,moving=True,jerk=0.):
        valid=ear is not None and mar is not None and pose is not None and all(isfinite(v) for v in (ear,mar,*pose))
        dt=0 if self.last is None else t-self.last
        if dt<0: raise ValueError('Time went backwards')
        if dt>.25:
            self.prev_valid=False; self.closed_at=self.mouth_at=self.away_at=None; self.pending=[]; self.yawn_latched=False
        if self.last is not None and self.baseline and self.prev_valid and valid:
            if self.prev_closed:
                self.pending.append((self.last,t,True))
                if self.closed_at is not None and t-self.closed_at>=.4:
                    self.intervals.extend(self.pending); self.pending=[]
            else: self.intervals.append((self.last,t,False))
        if not valid:
            if self.lost_at is None: self.lost_at=t
            self.closed_at=self.mouth_at=self.away_at=None; self.pending=[]; self.yawn_latched=False
        else: self.lost_at=None
        cutoff=t-60
        while self.intervals and self.intervals[0][1]<=cutoff:self.intervals.popleft()
        for q in (self.yawns,self.blinks):
            while q and q[0]<cutoff:q.popleft()
        threshold=self.baseline[0]*.72 if self.baseline else None
        closure=yawn=away=0.; relative=None; microsleep=False; distraction=False
        lost=0. if self.lost_at is None else t-self.lost_at
        if self.baseline is None:
            acceptable=valid and ear>.12 and mar<.65 and max(abs(x) for x in pose)<35
            if acceptable:
                if self.cal_prev and dt<=.25:self.cal_time+=dt
                if ear>.12:self.samples.append((ear,*pose))
                if self.cal_time>=10 and len(self.samples)>=30:
                    rows=sorted(self.samples,key=lambda r:r[0]); upper=rows[len(rows)//2:]
                    self.baseline=(median(r[0] for r in upper),*[median(r[i] for r in rows) for i in range(1,4)])
                    threshold=self.baseline[0]*.72; self.calibrated_at=t; self.intervals.clear(); self.score=0
            elif not valid and lost>2:
                self.cal_time=0.; self.samples=[]
            self.cal_prev=acceptable
        elif valid:
            relative=tuple((x-b+180)%360-180 for x,b in zip(pose,self.baseline[1:]))
            closed=ear<threshold
            if closed:
                if self.closed_at is None:self.closed_at=t
                closure=t-self.closed_at
            elif self.closed_at is not None:
                duration=t-self.closed_at
                if .05<=duration<.4:self.blinks.append(t); self.total_blinks+=1
                # Short blinks count as observed time but not fatigue-closure time.
                if duration<.4:self.intervals.extend((a,b,False) for a,b,_ in self.pending)
                else:self.intervals.extend(self.pending)
                self.pending=[]; self.closed_at=None
            if mar>.65:
                if self.mouth_at is None:self.mouth_at=t
                yawn=t-self.mouth_at
                if yawn>=2 and not self.yawn_latched:
                    self.yawns.append(t);self.total_yawns+=1;self.yawn_latched=True
            else:self.mouth_at=None;self.yawn_latched=False
            off=abs(relative[0])>=35 or abs(relative[1])>=25
            if off:
                if self.away_at is None:self.away_at=t
                away=t-self.away_at
            else:self.away_at=None
            distraction=away>2.5
        observed=sum(max(0,b-max(a,cutoff)) for a,b,_ in self.intervals)
        shut=sum(max(0,b-max(a,cutoff)) for a,b,c in self.intervals if c)
        perclos=100*shut/observed if observed else None
        # Partial window is shown, but PERCLOS alarm requires a mostly observed full window.
        full_window=self.calibrated_at is not None and t-self.calibrated_at>=60-1e-6 and observed>=55
        p_alert=full_window and perclos is not None and perclos>20
        microsleep=bool(valid and self.baseline and (closure>=2.0 or p_alert))
        if not valid:
            stage='DRIVER NOT DETECTED' if lost>2 else 'TRACKING LOST'
            message='DRIVER OCCLUDED / CAMERA BLOCKED' if lost>2 else 'Face not visible; risk retained'
            if lost>2 and moving:self.score=max(65,self.score or 0)
        elif self.baseline is None:
            stage='CALIBRATING';message='Look forward naturally for 10 seconds';self.score=None
        else:
            p_term=min(1,(perclos or 0)/40) if full_window else 0
            eye=max(min(1,closure/3) if closure>=.4 else 0,p_term)
            mouth=min(1,len(self.yawns)/3); head=min(1,away/5) if distraction else 0
            raw=round(100*(.60*eye+.20*mouth+.20*head))
            if jerk>=.7 and moving and (microsleep or distraction):raw+=10
            if self.yawns:raw=max(35,raw)
            if microsleep or distraction:raw=max(65,raw)
            if closure>=3 or (p_alert and distraction):raw=max(85,raw)
            self.score=min(100,raw)
            stage='NORMAL' if self.score<35 else 'ADVISORY' if self.score<65 else 'WARNING' if self.score<85 else 'CRITICAL HAZARD'
            message='Monitoring' if stage=='NORMAL' else 'Possible yawn / elevated fatigue' if stage=='ADVISORY' else 'Long time eye closing / fatigue' if microsleep else 'Prolonged off-road head pose' if distraction else 'Elevated fatigue indicators'
            if stage=='CRITICAL HAZARD':message='Critical fatigue — hazard telemetry simulation'
        event=(stage,message)
        if event!=self.last_event:
            self.events.append({'seconds':round(t,2),'state':stage,'risk':self.score,'message':message}); self.last_event=event
        self.last=t; self.prev_valid=valid; self.prev_closed=bool(valid and threshold is not None and ear<threshold)
        return dict(stage=stage,message=message,score=self.score,ear=ear,mar=mar,pose=relative,raw_pose=pose,threshold=threshold,baseline=self.baseline[0] if self.baseline else None,calibration=min(10,round(self.cal_time,2)),perclos=round(perclos,2) if perclos is not None else None,coverage=round(observed,2),closed_seconds=round(closure,2),away_seconds=round(away,2),yawn_seconds=round(yawn,2),lost_seconds=round(lost,2),blink_count=len(self.blinks),yawn_count=len(self.yawns),total_blinks=self.total_blinks,total_yawns=self.total_yawns,microsleep=microsleep,distraction=distraction,hazard=stage=='CRITICAL HAZARD',occluded=lost>2,moving=moving,jerk=jerk,events=self.events[-100:][::-1])
