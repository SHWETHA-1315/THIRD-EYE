"""Include Windows venv redirector descendants in resource measurements."""
class ProcessTreeSampler:
    def __init__(self,pid,api=None):
        if api is None:
            import psutil as api
        self.api=api;self.root=api.Process(pid);self.cache={}
        self.sample()
    def sample(self):
        try:processes=[self.root]+self.root.children(recursive=True)
        except (self.api.NoSuchProcess,self.api.AccessDenied):processes=[]
        values=[];current={}
        for process in processes:
            try:
                key=(process.pid,process.create_time())
                known=self.cache.get(key)
                if known is None:known=process;known.cpu_percent(None);cpu=None
                else:cpu=known.cpu_percent(None)
                current[key]=known
                value={'pid':known.pid,'name':known.name(),'cpu_percent':cpu,'rss_mb':round(known.memory_info().rss/1048576,2)}
                try:value['logical_cpus']=known.cpu_affinity()
                except (AttributeError,self.api.AccessDenied):pass
                values.append(value)
            except (self.api.NoSuchProcess,self.api.AccessDenied):continue
        self.cache=current
        total=sum(v['cpu_percent'] or 0 for v in values)
        return {'processes':values,'tree_cpu_percent_total_cores':round(total,2),'tree_cpu_percent_normalized':round(total/max(1,self.api.cpu_count() or 1),2),'tree_rss_mb':round(sum(v['rss_mb'] for v in values),2),'note':'RSS sums include shared pages; first sample CPU is null for a newly discovered process.'}
