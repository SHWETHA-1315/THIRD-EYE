"""Single bounded worker; stale secondary detections expire rather than implying safety."""
from concurrent.futures import ThreadPoolExecutor
from types import SimpleNamespace
import time

class SecondaryWorker:
    def __init__(self, infer):
        self.infer=infer; self.executor=ThreadPoolExecutor(max_workers=1,thread_name_prefix='aux-models')
        self.future=None; self.submitted=-10.; self.last={'hands':None,'body':None,'objects':None}; self.last_at={'hands':-10.,'body':-10.,'objects':-10.};self.durations={};self.error=None
    def __enter__(self):return self
    def __exit__(self,*args):self.executor.shutdown(wait=True,cancel_futures=True)
    def update(self,now,rgb,timestamp,performance_level=0):
        if self.future is not None and self.future.done():
            try:
                results,elapsed=self.future.result()
                for key,value in results.items():self.last[key]=value;self.last_at[key]=self.submitted
                self.durations.update(elapsed);self.error=None
            except Exception as exc:self.error=str(exc)
            self.future=None
        profiles=(
            ({'hands':.16,'body':.30,'objects':.45},{'hands':.60,'body':.80,'objects':.90}),
            ({'hands':.20,'body':.36,'objects':.55},{'hands':.80,'body':1.00,'objects':1.20}),
            ({'hands':.25,'body':.45,'objects':.65},{'hands':1.00,'body':1.20,'objects':1.50}),
        )
        intervals,max_ages=profiles[max(0,min(2,int(performance_level)))]
        due=[key for key,interval in intervals.items() if now-self.last_at[key]>=interval]
        # Publish each model result immediately; a slow object job must not hold
        # a completed hand result inside one large batch. Oldest overdue job wins.
        due=sorted(due,key=lambda key:(now-self.last_at[key])/intervals[key],reverse=True)[:1]
        if due and self.future is None:
            self.submitted=now
            try:self.future=self.executor.submit(self.infer,rgb if getattr(self.executor,'copies_on_submit',False) else rgb.copy(),timestamp,due)
            except Exception as exc:
                self.error='Secondary worker unavailable: '+str(exc)
                self.future=None
        hands=self.last['hands'] if now-self.last_at['hands']<=max_ages['hands'] else None
        body=self.last['body'] if now-self.last_at['body']<=max_ages['body'] else None
        objects=self.last['objects'] if now-self.last_at['objects']<=max_ages['objects'] else None
        return (hands or SimpleNamespace(hand_landmarks=[]),body or SimpleNamespace(pose_landmarks=[]),objects,self.durations.copy(),self.error)
