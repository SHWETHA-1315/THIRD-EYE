import unittest
import os
from pathlib import Path
from multiprocessing import shared_memory
from types import SimpleNamespace
import numpy as np
from aux_process import SharedSubmitter, points
from secondary_worker import SecondaryWorker
from cpu_layout import partition

def fake_initialize(root,cpus):pass

def fake_infer(name,shape,timestamp,due):
    memory=shared_memory.SharedMemory(name=name)
    try:
        array=np.ndarray(shape,dtype=np.uint8,buffer=memory.buf)
        pixel=int(array[0,0,0]);array=None
        return {'objects':[{'label':'cell phone','pixel':pixel,'worker_pid':os.getpid()}]},{'objects':1.0}
    finally:memory.close()

class ProcessTests(unittest.TestCase):
    def test_real_spawn_shared_frame_and_cleanup(self):
        submitter=SharedSubmitter(Path.cwd(),[],fake_initialize,fake_infer)
        memory_name=None
        try:
            rgb=np.full((4,4,3),7,dtype=np.uint8)
            future=submitter.submit(None,rgb,1,['objects']);memory_name=submitter.memory.name
            rgb[:]=99
            values,times=future.result(timeout=10)
            self.assertEqual(values['objects'][0]['pixel'],7)
            self.assertNotEqual(values['objects'][0]['worker_pid'],os.getpid())
            future=submitter.submit(None,rgb,2,['objects'])
            self.assertEqual(future.result(timeout=10)[0]['objects'][0]['pixel'],99)
        finally:submitter.shutdown()
        with self.assertRaises(FileNotFoundError):shared_memory.SharedMemory(name=memory_name)
    def test_model_points_are_serializable_and_keep_visibility(self):
        import pickle
        value=points([[SimpleNamespace(x=.1,y=.2,z=.3,visibility=.8,presence=.9)]])
        restored=pickle.loads(pickle.dumps(value))
        self.assertEqual(restored[0][0].visibility,.8)
    def test_cpu_partitions_are_disjoint_and_preserve_allowed_ids(self):
        allowed=list(range(2,18));main,aux=partition(allowed)
        self.assertFalse(set(main)&set(aux))
        self.assertEqual(set(main)|set(aux),set(allowed))
        self.assertGreaterEqual(len(main),len(aux))
    def test_broken_executor_reports_unknown_without_crashing_face_loop(self):
        class Broken:
            def submit(self,*args):raise RuntimeError('worker failed')
            def shutdown(self,**kwargs):pass
        worker=SecondaryWorker(None);worker.executor.shutdown();worker.executor=Broken()
        try:
            result=worker.update(10,np.zeros((2,2,3),dtype=np.uint8),1)
            self.assertIsNone(result[2]);self.assertIn('worker failed',result[4])
        finally:worker.__exit__()
