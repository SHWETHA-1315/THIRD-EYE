import unittest
from risk import Risk
class Rules(unittest.TestCase):
    def setUp(self):self.r=Risk();self.t=0;self.step(10.2);self.assertIsNotNone(self.r.baseline)
    def step(self,seconds,ear=.30,mar=.20,pose=(0,0,0),**kw):
        for _ in range(round(seconds*25)):
            self.t+=.04;d=self.r.update(self.t,ear,mar,pose,**kw)
        return d
    def test_blinks(self):
        for _ in range(5):
            self.assertEqual(self.step(.24,ear=.10)['stage'],'NORMAL');d=self.step(1.76)
        self.assertEqual(d['stage'],'NORMAL');self.assertEqual(d['blink_count'],5);self.assertEqual(d['perclos'],0)
    def test_mirror(self):
        d=self.step(1,pose=(40,0,0));self.assertFalse(d['distraction']);self.assertEqual(d['stage'],'NORMAL');self.step(.4)
        d=self.step(2.68,pose=(40,0,0));self.assertTrue(d['distraction']);self.assertEqual(d['stage'],'WARNING')
    def test_occlusion(self):
        self.step(1.6,ear=.10);d=self.step(2.12,ear=None,mar=None,pose=None);self.assertEqual(d['stage'],'DRIVER NOT DETECTED');self.assertGreaterEqual(d['score'],65)
    def test_yawn(self):
        d=self.step(2.12,mar=.8);self.assertEqual(d['stage'],'ADVISORY');self.assertFalse(d['microsleep']);self.assertEqual(d['total_yawns'],1);self.assertEqual(self.step(2,mar=.8)['total_yawns'],1)
    def test_microsleep(self):
        d=self.step(2.1,ear=.1);self.assertTrue(d['microsleep']);self.assertEqual(d['stage'],'WARNING');d=self.step(1.0,ear=.1);self.assertEqual(d['stage'],'CRITICAL HAZARD');self.assertTrue(d['hazard'])
    def test_perclos(self):
        for _ in range(12):self.step(1.2,ear=.1);d=self.step(3.8)
        self.assertGreater(d['perclos'],20);self.assertTrue(d['microsleep']);self.assertGreaterEqual(d['score'],65)
        d=self.step(61);self.assertEqual(d['perclos'],0);self.assertEqual(d['stage'],'NORMAL')
    def test_gap(self):
        self.step(.8,ear=.1);self.t+=1;d=self.r.update(self.t,.1,.2,(0,0,0));self.assertFalse(d['microsleep']);self.assertEqual(d['closed_seconds'],0)
    def test_moving(self):
        d=self.step(2.2,ear=None,mar=None,pose=None,moving=False);self.assertTrue(d['occluded']);self.assertEqual(d['score'],0)
    def test_calibration_blinks(self):
        r=Risk();t=0
        for i in range(320):
            t+=.04;d=r.update(t,.1 if i%50<5 else .31,.2,(0,0,0))
        self.assertAlmostEqual(d['baseline'],.31)
if __name__=='__main__':unittest.main()
