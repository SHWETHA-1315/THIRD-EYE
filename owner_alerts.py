"""Bounded owner notification queue, respecting the phone's 60s SMS cooldown."""
class OwnerAlerts:
    def __init__(self):self.reset()
    def reset(self):self.active=set();self.pending={};self.last=-1e9
    def observe(self, alerts, armed, emergency_armed):
        if not armed:self.reset();return
        eligible={}
        for a in alerts:
            code=a.get('code','');severity=a.get('severity','')
            if not code or code=='REST_BREAK' or severity not in ('ADVISORY','WARNING','CRITICAL'):continue
            # Normalize face-derived alerts to avoid duplicate text for a single cue.
            if code.startswith('FACE_'):
                message=a.get('message','')
                if message.startswith('Long time eye') or 'Persistent eye closure' in message:code='EYES_CLOSED'
                elif message.startswith('Sustained mouth'):code='YAWN'
                elif message.startswith('Head turned'):code='HEAD_AWAY'
                else:code='FATIGUE'
            if code=='FATIGUE_SCORE':code='FATIGUE'
            rank={'ADVISORY':1,'WARNING':2,'CRITICAL':3}
            if code not in eligible or rank[severity]>rank[eligible[code]]:eligible[code]=severity
        for code,severity in eligible.items():
            key=(code,severity)
            if key not in self.active:
                # Keep the highest severity for each pending event type.
                rank={'ADVISORY':1,'WARNING':2,'CRITICAL':3}
                if code not in self.pending or rank[severity]>rank[self.pending[code]]:self.pending[code]=severity
        self.active=set(eligible.items())
    def batch(self,now):
        if now-self.last<65 or not self.pending:return None,[]
        prefix='THIRD EYE alerts: ';message=prefix;keys=[]
        rank={'ADVISORY':1,'WARNING':2,'CRITICAL':3}
        for code,severity in sorted(self.pending.items(),key=lambda x:-rank[x[1]]):
            label=severity[0]+': '+code.replace('_',' ').lower()
            part=('; ' if keys else '')+label
            if len(message+part)>120:break
            message+=part;keys.append(code)
        return message,keys
    def queued(self,now,keys):
        self.last=now
        for key in keys:self.pending.pop(key,None)
    def restore(self,items):
        rank={'ADVISORY':1,'WARNING':2,'CRITICAL':3}
        for code,severity in items.items():
            if code not in self.pending or rank[severity]>rank[self.pending[code]]:self.pending[code]=severity
