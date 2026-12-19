"""Experimental crash cues; never a verified crash or a replacement for emergency systems."""
import math

class CrashVision:
    def __init__(self):
        self.previous = None
        self.at = None

    def update(self, gray, now):
        import cv2
        import numpy as np
        if self.at is not None and now-self.at < .18:
            return False
        image = cv2.resize(gray, (160, max(1, round(gray.shape[0]*160/gray.shape[1]))),
                           interpolation=cv2.INTER_AREA)
        previous, at = self.previous, self.at
        self.previous, self.at = image, now
        if previous is None or previous.shape != image.shape or now-at > .65:
            return False
        try:
            p = cv2.goodFeaturesToTrack(previous, 80, .02, 6)
            if p is None or len(p) < 16:
                return False
            q, status, _ = cv2.calcOpticalFlowPyrLK(previous, image, p, None)
            if q is None or status is None:
                return False
            a, b = p[status.ravel()==1], q[status.ravel()==1]
            if len(a) < 16:
                return False
            matrix, inliers = cv2.estimateAffinePartial2D(a,b,method=cv2.RANSAC,ransacReprojThreshold=2)
            if matrix is None or inliers is None or float(inliers.mean()) < .7:
                return False
            points = a[inliers.ravel()==1].reshape(-1,2)
            if len(points)<12 or np.ptp(points[:,0])<image.shape[1]*.45 or np.ptp(points[:,1])<image.shape[0]*.45:
                return False
            angle = abs(math.degrees(math.atan2(matrix[1,0], matrix[0,0])))
            center = np.array([image.shape[1]/2,image.shape[0]/2])
            shift = np.linalg.norm(matrix[:,:2]@center+matrix[:,2]-center)/math.hypot(*image.shape)
            scale=math.hypot(matrix[0,0],matrix[1,0])
            return .65<scale<1.5 and (angle>=22 or shift>=.18)
        except cv2.error:
            return False

def motion_ready(motion, now):
    return (motion.get('ready') is True and
            0 <= now-motion.get('received_at', -1e9) <= 1.8)

class CrashFusion:
    def __init__(self):
        self.reset()

    def reset(self):
        self.armed=False
        self.visual_at=None
        self.deadline=None
        self.seen=None
        self.state='OFF'
        self.armed_at=None
        self.last_update=None

    def arm(self, enabled, now):
        self.reset()
        self.armed=enabled
        self.armed_at=now if enabled else None
        self.state='ARMED' if enabled else 'OFF'

    def cancel(self):
        self.deadline=None
        self.armed=False
        self.state='CANCELLED'

    def update(self, now, visual, motion, connected):
        gap=self.last_update is not None and now-self.last_update>1.8
        self.last_update=now
        if self.deadline is not None and gap:
            self.armed=False
            self.deadline=None
            self.state='CAMERA DELAY - CANCELLED'
        if visual:
            self.visual_at=now
        if self.armed and (not connected or not motion_ready(motion,now)):
            self.armed=False
            self.deadline=None
            self.state='RELAY LOST'
        if self.deadline is not None:
            if now>=self.deadline:
                self.deadline=None
                self.armed=False  # one alert per explicit arm
                self.state='DISPATCHING'
                return True
            return False
        event=motion.get('impact_id')
        age=motion.get('impact_age_ms')
        received=motion.get('received_at', -1e9)
        if (motion_ready(motion,now) and event is not None and isinstance(age,(int,float))
            and 0<=age<=2500 and self.visual_at is not None):
            impact=received-age/1000
            if abs(self.visual_at-impact)<=2 and now-impact<=2.8 and self.seen!=event:
                self.seen=event
                if self.armed and min(impact,self.visual_at)>=self.armed_at:
                    self.deadline=now+10
                    self.state='COUNTDOWN'
                elif self.state in ('OFF','ARMED','CAMERA MOVEMENT'):
                    self.state='POSSIBLE CRASH - LOCAL ONLY'
        if self.deadline is None and self.state in ('OFF','ARMED','CAMERA MOVEMENT'):
            self.state='CAMERA MOVEMENT' if self.visual_at is not None and now-self.visual_at<2 else ('ARMED' if self.armed else 'OFF')
        return False

    def complete(self,sent):
        self.state='REQUEST QUEUED - CHECK PHONE' if sent else 'NOT SENT - CHECK RELAY'

    def snapshot(self,now):
        return {'armed':self.armed,'state':self.state,
                'seconds':max(0,math.ceil(self.deadline-now)) if self.deadline is not None else None}
