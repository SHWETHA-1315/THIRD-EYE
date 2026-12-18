import unittest
from engine import Engine

class EngineTests(unittest.TestCase):
    def setUp(self): self.e=Engine()
    def tick(self,t,ear=.30,mar=.1,pose=(0,0,0),quality='TRACKED'):
        return self.e.update(t,ear,mar,pose,quality)
    def frames(self,start,end,**kwargs):
        out=None
        for i in range(round(start*20),round(end*20)+1): out=self.tick(i/20,**kwargs)
        return out
    def test_first_blink_not_fatigue(self):
        self.frames(0,.2,ear=.1)
        self.assertEqual(self.tick(.25)["stage"],"NORMAL")
    def test_normal_blink_no_alarm(self):
        self.frames(0,1)
        self.frames(1.05,1.25,ear=.1)
        d=self.tick(1.3)
        self.assertEqual(d['stage'],'NORMAL')
        self.assertEqual(d['closed_seconds'],0)
    def test_prolonged_closure_escalates(self):
        d=self.frames(0,1.95,ear=.1)
        self.assertEqual(d['stage'],'NORMAL')
        d=self.frames(2.0,2.1,ear=.1)
        self.assertEqual(d['stage'],'WARNING')
        d=self.frames(2.15,4.2,ear=.1)
        self.assertEqual(d['stage'],'EMERGENCY_DEMO')
        self.assertNotEqual(self.tick(4.25)['stage'],'EMERGENCY_DEMO')
    def test_brief_mirror_check_not_warning(self):
        d=self.frames(0,.8,pose=(35,0,0))
        self.assertNotEqual(d['stage'],'WARNING')
        d=self.tick(.85)
        self.assertEqual(d['head_seconds'],0)
    def test_sustained_head_turn(self):
        d=self.frames(0,3.1,pose=(35,0,0))
        self.assertEqual(d['stage'],'WARNING')
    def test_missing_face_is_unknown(self):
        self.frames(0,2,ear=.1)
        d=self.tick(2.05,quality='FACE NOT VISIBLE')
        self.assertEqual(d['stage'],'UNAVAILABLE')
        self.assertIsNone(d['score'])
        self.assertIsNone(d['ear'])
        self.assertEqual(self.tick(2.1,ear=.1)['closed_seconds'],0)
    def test_processing_gap_does_not_count_as_closure(self):
        self.tick(0,ear=.1)
        d=self.tick(5,ear=.1)
        self.assertEqual(d['closed_seconds'],0)
        self.assertEqual(d['observed_seconds'],0)
    def test_yawn_counts_once_per_episode(self):
        d=self.frames(0,4,mar=.8)
        self.assertEqual(d['yawns_60s'],1)
        self.tick(4.05)
        d=self.frames(4.1,6,mar=.8)
        self.assertEqual(d['yawns_60s'],2)
    def test_window_clips_old_observations(self):
        self.frames(0,30,ear=.1)
        d=self.frames(30.05,90.1)
        self.assertEqual(d['perclos'],0)
        self.assertAlmostEqual(d['observed_seconds'],60,places=1)
    def test_auto_calibration(self):
        self.e.calibrate()
        d=self.frames(0,10.1,ear=.3)
        self.assertFalse(d['calibrating'])
        self.assertAlmostEqual(self.e.settings.ear_threshold,.21)
        self.assertIsNotNone(self.e.baseline)
    def test_calibration_preserves_progress_over_short_blink(self):
        self.e.calibrate()
        self.frames(0,5,ear=.3)
        d=self.frames(5.05,5.25,ear=.1)
        self.assertTrue(d['calibrating'])
        self.assertGreaterEqual(d['calibration_seconds'],4.9)
        d=self.frames(5.3,10.6,ear=.3)
        self.assertFalse(d['calibrating'])
        self.assertAlmostEqual(self.e.baseline[0],.3)
    def test_closed_eyes_do_not_complete_calibration(self):
        self.e.calibrate()
        self.frames(0,5,ear=.3)
        d=self.frames(5.05,16,ear=.1)
        self.assertTrue(d['calibrating'])
        self.assertIsNone(self.e.baseline)
    def test_invalid_settings_atomic(self):
        with self.assertRaises(ValueError): self.e.update_settings({'eye_seconds':2,'ear_threshold':float('nan')})
        self.assertEqual(self.e.settings.eye_seconds,2.0)
    def test_calibration_resets_on_face_loss(self):
        self.e.calibrate();self.frames(0,5)
        self.tick(5.05,quality='TOO DARK')
        d=self.frames(5.1,10.1)
        self.assertTrue(d['calibrating'])

if __name__=='__main__': unittest.main()
