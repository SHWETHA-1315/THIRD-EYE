"""Driver-local seat-belt evidence for a single, driver-facing camera.

A missing/ambiguous detection is unknown, never evidence of an unfastened belt.
All rectangles use normalized image coordinates. No strap direction assumption.
"""
import math

BELT_CLASSES={'seatbelt_fastened','seatbelt_unfastened'}

def _rect(x1,y1,x2,y2):
    if not all(math.isfinite(v) for v in (x1,y1,x2,y2)):
        return None
    x1,y1,x2,y2=max(0,x1),max(0,y1),min(1,x2),min(1,y2)
    return (x1,y1,x2,y2) if x2-x1>=.04 and y2-y1>=.08 else None

def _visible(p, threshold=.55):
    return getattr(p,'visibility',0)>=threshold and 0<=p.x<=1 and 0<=p.y<=1

def driver_torso_region(faces,poses,w,h):
    """Accept shoulders without requiring hips; fall back to a visible driver's face."""
    if w<=0 or h<=0:
        return None
    face=None
    if len(faces)==1 and len(faces[0])>454:
        f=faces[0]
        left,right,chin,forehead=f[234],f[454],f[152],f[10]
        cx=(left.x+right.x)/2
        fw=abs(right.x-left.x)
        fh=chin.y-forehead.y
        if .035<=fw<=.75 and .05<=fh<=.85 and 0<=cx<=1 and 0<=chin.y<=1:
            face=(cx,fw,fh,chin.y)
    if len(poses)==1 and len(poses[0])>24:
        p=poses[0]
        a,b=p[11],p[12]
        if _visible(a) and _visible(b):
            span=math.hypot((a.x-b.x)*w,(a.y-b.y)*h)
            sx,sy=(a.x+b.x)/2,(a.y+b.y)/2
            if span>=w*.09 and (face is None or
                (abs(face[0]-sx)<=max(.10,.65*span/w) and face[3]<=sy+.12)):
                hips=[p[i] for i in (23,24) if _visible(p[i])]
                # In front-facing webcams, hips are commonly below the frame.
                bottom=max(k.y for k in hips) if len(hips)==2 else sy+1.6*span/h
                return _rect(min(a.x,b.x,*(k.x for k in hips))-.14*span/w,
                             min(a.y,b.y)-.12*span/h,
                             max(a.x,b.x,*(k.x for k in hips))+.14*span/w,
                             max(bottom,sy+.45*span/h))
    if face is not None:
        cx,fw,fh,chin=face
        return _rect(cx-1.35*fw,chin-.12*fh,cx+1.35*fw,chin+2.4*fh)
    return None

def belt_evidence(objects,region):
    """Match explicit belt/person detection boxes to the visible driver torso."""
    if region is None:
        return None,'Show driver shoulders / chest'
    matches=set()
    rx1,ry1,rx2,ry2=region
    region_area=(rx2-rx1)*(ry2-ry1)
    for o in objects:
        if not o.get('custom') or o.get('label') not in BELT_CLASSES or o.get('score',0)<.5:
            continue
        try:
            x1,y1,x2,y2=map(float,o['box'])
        except (ValueError,TypeError,KeyError):
            continue
        if not all(math.isfinite(v) for v in (x1,y1,x2,y2)) or x2<=x1 or y2<=y1:
            continue
        area=(x2-x1)*(y2-y1)
        overlap=max(0,min(rx2,x2)-max(rx1,x1))*max(0,min(ry2,y2)-max(ry1,y1))
        # Permit torso boxes or larger person boxes that contain the torso.
        if overlap>=.40*min(area,region_area) and overlap>0:
            matches.add(o['label'])
    if len(matches)>1:
        return None,'Conflicting belt detections'
    if not matches:
        return None,'No reliable belt detection'
    state='seatbelt_fastened' in matches
    return state,'Appears fastened' if state else 'Possible unfastened'
