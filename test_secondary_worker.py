import unittest
from types import SimpleNamespace
from threading import Event
from secondary_worker import SecondaryWorker

class FakeImage:
    def copy(self):return self

class WorkerTests(unittest.TestCase):
    def test_inflight_is_bounded_and_stale_results_expire(self):
        ready=Event(); release=Event(); calls=[]
        def infer(frame,ts,due):
            calls.append(ts);ready.set();release.wait(2)
            return {'objects':[{'label':'cell phone'}],'hands':SimpleNamespace(hand_landmarks=[1])},{'objects':1.0}
        w=SecondaryWorker(infer)
        try:
            self.assertIsNone(w.update(10,FakeImage(),10)[2]);self.assertTrue(ready.wait(1))
            for _ in range(10):w.update(10.1,FakeImage(),11)
            self.assertEqual(len(calls),1)
            release.set();w.future.result(timeout=2)
            self.assertEqual(w.update(10.2,FakeImage(),12)[2][0]['label'],'cell phone')
            self.assertIsNone(w.update(11.2,FakeImage(),13)[2])
        finally:release.set();w.__exit__()

class SchedulingTests(unittest.TestCase):
    def test_each_job_has_one_model_and_all_models_get_service(self):
        calls=[]
        def infer(frame,ts,due):
            calls.append(list(due))
            key=due[0]
            value=[] if key=='objects' else SimpleNamespace(hand_landmarks=[],pose_landmarks=[])
            return {key:value},{key:1.0}
        with SecondaryWorker(infer) as w:
            for i in range(6):
                w.update(10+i*.05,FakeImage(),i)
                if w.future is not None: w.future.result(timeout=2)
        self.assertTrue(all(len(job)==1 for job in calls))
        self.assertEqual(set(job[0] for job in calls),{'hands','body','objects'})

if __name__=='__main__':unittest.main()
