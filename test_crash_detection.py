import unittest
from crash_detection import CrashFusion, motion_ready

def sample(t, impact=None, ready=True):
    return dict(ready=ready,received_at=t,impact_id='incident' if impact is not None else None,
                impact_age_ms=round((t-impact)*1000) if impact is not None else None)

class CrashTests(unittest.TestCase):
    def setUp(self):
        self.c=CrashFusion()

    def arm(self):
        self.c.arm(True,100)

    def trigger(self):
        self.arm()
        self.assertFalse(self.c.update(101,True,sample(101),True))
        self.assertFalse(self.c.update(101.5,False,sample(101.5,101),True))
        self.assertEqual(self.c.snapshot(101.5)['seconds'],10)

    def test_camera_only(self):
        self.arm()
        self.assertFalse(self.c.update(101,True,sample(101),True))
        self.assertEqual(self.c.state,'CAMERA MOVEMENT')
        self.assertFalse(self.c.update(113,False,sample(113),True))

    def test_sensor_only(self):
        self.arm()
        self.assertFalse(self.c.update(101,False,sample(101,101),True))
        self.assertEqual(self.c.state,'ARMED')

    def test_default_off(self):
        self.assertFalse(self.c.update(101,True,sample(101,101),True))
        self.assertEqual(self.c.state,'POSSIBLE CRASH - LOCAL ONLY')
        self.assertFalse(self.c.update(115,False,sample(115),True))

    def test_countdown_and_single_dispatch(self):
        self.trigger()
        for t in range(102,112):
            self.assertFalse(self.c.update(t,False,sample(t),True))
        self.assertFalse(self.c.update(111.49,False,sample(111.49),True))
        self.assertTrue(self.c.update(111.5,False,sample(111.5),True))
        self.c.complete(True)
        self.assertFalse(self.c.update(112,False,sample(112),True))
        self.assertEqual(self.c.state,'REQUEST QUEUED - CHECK PHONE')
        self.assertFalse(self.c.armed)

    def test_cancel(self):
        self.trigger()
        self.c.cancel()
        self.assertFalse(self.c.update(111.5,False,sample(111.5),True))
        self.assertEqual(self.c.state,'CANCELLED')

    def test_disconnect(self):
        self.trigger()
        self.assertFalse(self.c.update(102,False,sample(99),False))
        self.assertEqual(self.c.state,'RELAY LOST')
        self.assertIsNone(self.c.deadline)

    def test_stale_and_prearm_motion(self):
        self.arm()
        self.assertFalse(self.c.update(105,True,sample(101,101),True))
        self.assertFalse(self.c.armed)
        self.arm()
        self.assertFalse(self.c.update(101,True,sample(101,99.5),True))
        self.assertIsNone(self.c.deadline)

    def test_camera_processing_gap_aborts_countdown(self):
        self.trigger()
        self.assertFalse(self.c.update(112,False,sample(112),True))
        self.assertEqual(self.c.state,'CAMERA DELAY - CANCELLED')
        self.assertFalse(self.c.armed)

    def test_readiness(self):
        self.assertFalse(motion_ready({},100))
        self.assertFalse(motion_ready(sample(100,ready=False),100))
        self.assertTrue(motion_ready(sample(100),101))
        self.assertFalse(motion_ready(sample(100),102))

if __name__=='__main__':
    unittest.main()
