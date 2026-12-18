"""Time-based prototype heuristics. No diagnosis or vehicle control."""
from collections import deque
from dataclasses import dataclass, asdict
import math
import statistics

@dataclass
class Settings:
    ear_threshold: float = 0.21
    mar_threshold: float = 0.55
    eye_seconds: float = 2.0
    yawn_seconds: float = 1.5
    head_degrees: float = 25.0
    head_seconds: float = 3.0
    gamma: bool = True
    blink_limit: int = 10

class Engine:
    def __init__(self):
        self.settings = Settings()
        self.reset()

    def reset(self):
        self.history = deque()
        self.yawns = deque()
        self.yawn_total = 0
        self.closed_at = self.yawn_at = self.head_at = None
        self.yawn_counted = False
        self.last = None
        self.events = deque(maxlen=200)
        self.previous_stage = None
        self.calibrating = False
        self.cal_elapsed = 0.0
        self.cal_prev = None
        self.cal_rejected_at = None
        self.cal_start = None
        self.samples = []
        self.baseline = None

    def calibrate(self):
        self.calibrating = True
        self.cal_elapsed = 0.0
        self.cal_prev = None
        self.cal_rejected_at = None
        self.cal_start = None
        self.samples = []
        self.closed_at = self.yawn_at = self.head_at = None
        self.history.clear()
        self.last = None
        self.yawns.clear()
        self.yawn_counted = False

    def update_settings(self, values):
        limits = {'ear_threshold':(.08,.4), 'mar_threshold':(.2,1.5),
                  'eye_seconds':(2,5), 'yawn_seconds':(1,5),
                  'head_degrees':(10,60), 'head_seconds':(1,8)}
        candidate = asdict(self.settings)
        for key, value in values.items():
            if key == 'blink_limit':
                if type(value) is not int or not 1<=value<=60:
                    raise ValueError('Blink alert threshold must be a whole number from 1 to 60')
                candidate[key]=value
            elif key == 'gamma':
                if not isinstance(value, bool): raise ValueError('gamma must be boolean')
                candidate[key] = value
            elif key in limits:
                number = float(value)
                lo, hi = limits[key]
                if not math.isfinite(number) or not lo <= number <= hi:
                    raise ValueError(f'{key} must be between {lo} and {hi}')
                candidate[key] = number
            else:
                raise ValueError(f'Unknown setting: {key}')
        self.settings = Settings(**candidate)
        self.reset()

    def update(self, now, ear=None, mar=None, pose=None, quality='TRACKED'):
        s = self.settings
        valid = quality == 'TRACKED' and ear is not None and mar is not None and pose is not None
        dt = 0 if self.last is None else now-self.last
        if dt < 0: raise ValueError('timestamps must increase')
        # A processing gap is unobserved time, never assumed closed eyes.
        gap = dt > .25
        if gap:
            self.closed_at = self.yawn_at = self.head_at = None
            self.yawn_counted = False
        cutoff = now-60
        while self.history and self.history[0][1] <= cutoff: self.history.popleft()
        while self.yawns and self.yawns[0] < cutoff: self.yawns.popleft()
        if not valid:
            self.closed_at = self.yawn_at = self.head_at = None
            self.yawn_counted = False
            if self.calibrating:
                self.cal_prev = None
                self.cal_elapsed = 0.; self.cal_start = None; self.samples=[]
            stage, message = 'UNAVAILABLE', quality
            self.last = None
            ear = mar = None
            pose = None
            closed_time = head_time = yawn_time = 0
        else:
            closed = ear < s.ear_threshold
            if self.last is not None and not gap:
                self.history.append((self.last, now, closed))
            self.last = now
            yaw,pitch,roll = pose
            head = abs(yaw) > s.head_degrees or abs(pitch) > s.head_degrees or abs(roll) > s.head_degrees
            self.closed_at = (now if self.closed_at is None else self.closed_at) if closed else None
            self.yawn_at = (now if self.yawn_at is None else self.yawn_at) if mar > s.mar_threshold else None
            self.head_at = (now if self.head_at is None else self.head_at) if head else None
            closed_time = now-self.closed_at if self.closed_at is not None else 0
            yawn_time = now-self.yawn_at if self.yawn_at is not None else 0
            head_time = now-self.head_at if self.head_at is not None else 0
            if self.yawn_at is None: self.yawn_counted=False
            if yawn_time >= s.yawn_seconds and not self.yawn_counted:
                self.yawns.append(now); self.yawn_total+=1; self.yawn_counted=True
            stage, message = 'NORMAL', 'Monitoring'
            if self.calibrating:
                # Calibration requires visible face, open eyes, closed mouth and roughly frontal pose.
                if ear >= .15 and mar < s.mar_threshold and max(abs(x) for x in pose) < 35:
                    if self.cal_start is None: self.cal_start=now
                    if self.cal_prev is not None and 0 <= now-self.cal_prev <= .25:
                        self.cal_elapsed += now-self.cal_prev
                    self.cal_prev = now
                    self.cal_rejected_at = None
                    self.samples.append((ear,*pose))
                    if self.cal_elapsed >= 10 and len(self.samples)>=30:
                        self.baseline = [statistics.median(row[i] for row in self.samples) for i in range(4)]
                        s.ear_threshold = max(.08,min(.35,self.baseline[0]*.7))
                        self.calibrating=False
                        self.history.clear(); self.closed_at=self.yawn_at=self.head_at=None
                else:
                    self.cal_prev = None
                    if self.cal_rejected_at is None: self.cal_rejected_at = now
                    if now-self.cal_rejected_at > 2:
                        self.cal_elapsed=0.; self.cal_start=None; self.samples=[]
                stage,message='CALIBRATING','Look forward, keep eyes open and mouth relaxed for 10 seconds'
            else:
                if yawn_time >= s.yawn_seconds: stage,message='ADVISORY','Sustained mouth opening / possible yawn'
                if head_time >= s.head_seconds: stage,message='WARNING','Head turned or tilted: look ahead'
                if closed_time >= s.eye_seconds: stage,message='WARNING','Long time eye closing: open your eyes'
                if closed_time >= max(4,s.eye_seconds*2): stage,message='EMERGENCY_DEMO','Persistent eye closure: emergency telemetry DEMO'
        observed=sum(max(0,b-max(a,cutoff)) for a,b,_ in self.history)
        closed_observed=sum(max(0,b-max(a,cutoff)) for a,b,c in self.history if c)
        perclos=closed_observed/observed if observed else 0
        # Heuristic weights disclosed, not a validated probability of fatigue.
        eye_risk=max(min(1,perclos/.4) if observed >= 10 else 0,min(1,closed_time/3))
        yawn_risk=min(1,len(self.yawns)/3)
        head_risk=min(1,head_time/4)
        score=round(100*(.6*eye_risk+.2*yawn_risk+.2*head_risk)) if valid else None
        if valid and not self.calibrating and stage=='NORMAL' and score>=40:
            stage,message='ADVISORY','Elevated fatigue indicators'
        if stage!=self.previous_stage:
            self.events.appendleft({'seconds':round(now,2),'stage':stage,'message':message})
            self.previous_stage=stage
        return {'stage':stage,'message':message,'ear':ear,'mar':mar,'pose':pose,
                'closed_seconds':round(closed_time,2),'head_seconds':round(head_time,2),
                'yawn_seconds':round(yawn_time,2),'yawns_60s':len(self.yawns),
                'perclos':round(perclos*100,1),'observed_seconds':round(observed,1),
                'score':score,'calibrating':self.calibrating,
                'calibration_seconds':round(min(10,self.cal_elapsed),1) if self.calibrating else 0,
                'settings':asdict(s),'events':list(self.events)}
