import unittest
from types import SimpleNamespace
from process_metrics import ProcessTreeSampler

class Process:
    def __init__(self,pid,cpu,rss):self.pid=pid;self.cpu=cpu;self.rss=rss;self.descendants=[]
    def create_time(self):return 1.
    def children(self,recursive=False):return self.descendants
    def name(self):return 'python'
    def cpu_percent(self,interval):return self.cpu
    def memory_info(self):return SimpleNamespace(rss=self.rss*1048576)
    def cpu_affinity(self):return [0,1,2,3]
class MetricsTests(unittest.TestCase):
    def test_counts_redirector_child_and_aux_process(self):
        root=Process(1,0,4);child=Process(2,200,700);aux=Process(3,80,300)
        root.descendants=[child,aux]
        api=SimpleNamespace(Process=lambda pid:root,cpu_count=lambda:4,NoSuchProcess=ProcessLookupError,AccessDenied=PermissionError)
        sampler=ProcessTreeSampler(1,api);value=sampler.sample()
        self.assertEqual(value['tree_rss_mb'],1004)
        self.assertEqual(value['tree_cpu_percent_total_cores'],280)
        self.assertEqual(value['tree_cpu_percent_normalized'],70)
        self.assertEqual(len(value['processes']),3)
