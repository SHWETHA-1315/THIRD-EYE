"""Visible-position gesture heuristics. No medical inference or depth/contact claim."""
import math

class GestureTracker:
    def __init__(self):
        self.kind=None
        self.since=None
        self.last=None
        self.alerted=False

    def update(self, now, hands, poses, faces, width, height):
        def point(p): return p.x*width,p.y*height
        def distance(a,b): return math.hypot(a[0]-b[0],a[1]-b[1])
        chest_box=None
        chest=None
        span=0
        if poses:
            left,right=poses[0][11],poses[0][12]
            if all(getattr(p,'visibility',0)>=.65 and 0<=p.x<=1 and 0<=p.y<=1 for p in (left,right)):
                a,b=point(left),point(right)
                span=distance(a,b)
                if span>width*.12:
                    center=((a[0]+b[0])/2,(a[1]+b[1])/2)
                    # Region follows the shoulder axis, rather than fixed image coordinates.
                    axis=((b[0]-a[0])/span,(b[1]-a[1])/span)
                    down=(-axis[1],axis[0])
                    if down[1]<0: down=(-down[0],-down[1])
                    chest=(center[0]+down[0]*span*.30,center[1]+down[1]*span*.30)
                    chest_box=(int(chest[0]-span*.35),int(chest[1]-span*.3),int(chest[0]+span*.35),int(chest[1]+span*.3))
        palms=[]
        for h in hands:
            selected=[h[i] for i in (0,5,9,13,17)]
            if all(0<=p.x<=1 and 0<=p.y<=1 for p in selected):
                palms.append((sum(p.x for p in selected)/5*width,sum(p.y for p in selected)/5*height))
        face_near=False
        if faces:
            pts=faces[0]
            xs=[p.x*width for p in pts];ys=[p.y*height for p in pts]
            margin=(max(xs)-min(xs))*.18
            face_near=any(min(xs)-margin<x<max(xs)+margin and min(ys)-margin<y<max(ys)+margin for x,y in palms)
        chest_near=bool(chest and any(distance(p,chest)<span*.34 for p in palms))
        kind='CHEST' if chest_near else 'FACE' if face_near else None
        if self.last is None or now-self.last>.5 or kind!=self.kind:
            self.since=now if kind else None
            self.alerted=False
        self.last=now;self.kind=kind
        seconds=now-self.since if kind and self.since is not None else 0
        alert=bool(kind and seconds>=(5 if kind=='CHEST' else 2))
        new=alert and not self.alerted
        self.alerted=alert
        label='Hand near chest' if kind=='CHEST' else 'Hand near face' if kind=='FACE' else 'Hands visible' if palms else 'Hands not visible'
        message=('Are you okay? Hand held near chest. Move your hand away to clear this prompt.' if kind=='CHEST' else 'Hand near face. Keep your view clear.') if alert else 'Hold near chest for 5 sec or near face for 2 sec to trigger a prompt.'
        if not palms: message='Show at least one hand. Hidden hands cannot be tracked.'
        elif chest is None and not kind: message='Hands tracked. Show both shoulders to enable the chest gesture.'
        return {'label':label,'message':message,'seconds':round(seconds,2),'alert':alert,'new_alert':new,'kind':kind,'hands':len(palms),'chest_available':chest is not None,'chest_box':chest_box}
