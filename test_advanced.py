import unittest,tempfile
from pathlib import Path
from advanced import Advanced, BlackBox, FEATURES
from driving import Signals

def sample(**kw):
    d=dict(ear=.3,mar=.1,stage='NORMAL',face_quality='TRACKED',pose=(0,0,0),closed_seconds=0,score=0,yawns_60s=0,perclos=0,settings={'ear_threshold':.2,'mar_threshold':.55,'eye_seconds':2.0});d.update(kw);return d
C=dict(gaze=.5,eye_rub=False,torso=[0,-.5,1],eating=False,smoking=None,seatbelt=None)
class AdvancedTest(unittest.TestCase):
    def setUp(self):self.a=Advanced();self.s=Signals(face_valid=True)
    def frame(self,t,d=None,c=None,brightness=90,blur=100,custom=False):return self.a.update(t,d or sample(),c or C,brightness,blur,self.s,custom)
    def test_seatbelt_warning_after_two_seconds_and_clears(self):
        for i in range(20):
            r,alerts=self.frame(i*.1,c={**C,'seatbelt':False},custom=True)
            self.assertNotIn('SEATBELT',[a['code'] for a in alerts])
        r,alerts=self.frame(2,c={**C,'seatbelt':False},custom=True)
        self.assertIn('SEATBELT',[a['code'] for a in alerts])
        r,alerts=self.frame(2.1,c={**C,'seatbelt':True},custom=True)
        self.assertIs(r['seatbelt_fastened'],True)
        self.assertNotIn('SEATBELT',[a['code'] for a in alerts])
    def test_seatbelt_unknown_when_stale_or_dark(self):
        for i in range(25):
            r,alerts=self.frame(i*.1,c={**C,'seatbelt':False},custom=True,brightness=10)
            self.assertIsNone(r['seatbelt_fastened'])
            self.assertNotIn('SEATBELT',[a['code'] for a in alerts])
        r,alerts=self.frame(2.5,c={**C,'seatbelt':False},custom=False)
        self.assertIsNone(r['seatbelt_fastened'])
        self.assertNotIn('SEATBELT',[a['code'] for a in alerts])
    def test_seatbelt_can_warn_with_visible_torso_even_if_face_missing(self):
        d=sample(ear=None,stage='UNAVAILABLE',face_quality='FACE NOT VISIBLE')
        for i in range(25):
            r,alerts=self.frame(i*.1,d,c={**C,'seatbelt':False},custom=True)
        self.assertIs(r['seatbelt_fastened'],False)
        self.assertTrue(any(a['code']=='SEATBELT' and a['object_only'] for a in alerts))
    def test_independent_seatbelt_model_without_legacy_weights(self):
        for i in range(25):
            r,alerts=self.frame(i*.1,c={**C,'seatbelt':False,'seatbelt_custom_ready':True},custom=False)
        self.assertIs(r['seatbelt_fastened'],False)
        self.assertIn('SEATBELT',[a['code'] for a in alerts])
        r,alerts=self.frame(2.5,c={**C,'seatbelt':False,'seatbelt_custom_ready':False},custom=True)
        self.assertIsNone(r['seatbelt_fastened'])
        self.assertNotIn('SEATBELT',[a['code'] for a in alerts])
    def test_scope(self):self.assertEqual(sum(map(len,FEATURES.values())),31)
    def test_blink_and_gap(self):
        self.frame(0);self.frame(.1,sample(ear=.1));self.frame(.2,sample(ear=.1));r,_=self.frame(.4);self.assertEqual(r['blink_frequency_60s'],1);self.assertEqual(r['last_blink_ms'],300)
        self.frame(.5,sample(ear=.1));r,_=self.frame(2);self.assertEqual(r['blink_frequency_60s'],1)
    def test_blink_count_resets_at_each_elapsed_minute(self):
        self.frame(0);self.frame(.1,sample(ear=.1));self.frame(.2,sample(ear=.1));r,_=self.frame(.4)
        self.assertEqual(r['blink_count_this_minute'],1)
        self.frame(59.9)
        r,_=self.frame(60.0)
        self.assertEqual(r['blink_count_this_minute'],0)
        self.frame(60.1,sample(ear=.1));self.frame(60.2,sample(ear=.1));r,_=self.frame(60.4)
        self.assertEqual(r['blink_count_this_minute'],1)
    def test_calibration_gaze(self):
        for i in range(10):self.frame(i*.1,sample(calibrating=True,stage='CALIBRATING',calibration_seconds=i*.1))
        self.frame(1)
        for i in range(24):r,alerts=self.frame(1.1+i*.1,c={**C,'gaze':.8})
        self.assertTrue(r['gaze_away']);self.assertIn('GAZE_AWAY',[a['code'] for a in alerts])
    def test_slump_with_visible_body_and_face_out_of_view(self):
        for i in range(10):self.frame(i*.1,sample(calibrating=True,stage='CALIBRATING',calibration_seconds=i*.1))
        self.frame(1)
        d=sample(ear=None,stage='UNAVAILABLE',face_quality='FACE NOT VISIBLE')
        r,_=self.frame(1.1,d,{**C,'torso':[0,.1,1.4]});self.assertIs(r['slump'],True)
        r,_=self.frame(1.2,d,{**C,'torso':None});self.assertIsNone(r['slump'])
        r,_=self.frame(1.3,d,{**C,'torso':[0,.1,1.4]},brightness=10);self.assertIsNone(r['slump'])
    def test_camera_unknown(self):
        for i in range(15):r,alerts=self.frame(i*.1,sample(ear=None,stage='UNAVAILABLE',face_quality='FACE NOT VISIBLE'),brightness=10)
        self.assertIsNone(r['driver_risk']);self.assertIn('CAMERA_QUALITY',[a['code'] for a in alerts]);self.assertTrue(r['face_missing'])
    def test_custom_unknown(self):
        r,_=self.frame(0);self.assertIsNone(r['smoking']);self.assertIsNone(r['seatbelt_fastened'])
    def test_custom_alert(self):
        for i in range(25):r,alerts=self.frame(i*.1,c={**C,'smoking':True,'seatbelt':False},custom=True)
        self.assertIn('SMOKING',[a['code'] for a in alerts]);self.assertIn('SEATBELT',[a['code'] for a in alerts])
    def test_recovery(self):
        self.frame(0,sample(ear=.1,closed_seconds=2));
        for i in range(1,35):r,_=self.frame(i*.1)
        self.assertIn('Visible cues recovered',r['recovery'])
    def test_no_long_session_rest_break_alert(self):
        _,alerts=self.frame(7201)
        self.assertNotIn('REST_BREAK',[a['code'] for a in alerts])
    def test_blackbox(self):
        with tempfile.TemporaryDirectory() as tmp:
            b=BlackBox(Path(tmp)/'b.sqlite');b.start();d={'active_alerts':[{'code':'SLUMP','severity':'CRITICAL'}],'advanced':{'driver_risk':100}};b.record(1,d);b.record(2,d);self.assertEqual(len(b.events()),1);self.assertEqual(b.events()[0]['codes'],['SLUMP'])
if __name__=='__main__':unittest.main()
