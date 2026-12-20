import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace as P
from concurrent.futures import Future
from behaviour_model import class_map, verified, BehaviourMonitor
from advanced import landmarks_cues

def point(x,y):return P(x=x,y=y,visibility=.99)
def box(label,coords):return {'label':label,'box':coords,'score':.9,'custom':True}

class BehaviourModelTest(unittest.TestCase):
    def test_mapping(self):
        self.assertEqual(class_map({0:'eye_open',6:'cigarette',7:'seatbelt_on',8:'seatbelt_off'}),{6:'cigarette',7:'seatbelt_fastened',8:'seatbelt_unfastened'})
    def test_wrong_classes(self):
        with self.assertRaises(ValueError):class_map({0:'person'})
    def test_unverified_file(self):
        with TemporaryDirectory() as d:
            p=Path(d)/'bad.pt';p.write_bytes(b'not a checkpoint');self.assertFalse(verified(p))
    def test_missing_file(self):
        with TemporaryDirectory() as d, BehaviourMonitor(Path(d)/'missing.pt') as m:
            self.assertEqual(m.update(1,None),([],False));self.assertIn('missing',m.status)
    def test_stale_sample(self):
        with TemporaryDirectory() as d, BehaviourMonitor(Path(d)/'weights.pt') as m:
            m.path.touch();m.future=Future();m.future.set_result([box('cigarette',[.1,.1,.2,.2])]);m.submit_at=0
            class Frame:
                def copy(self):return self
            m.predict=lambda frame: []
            self.assertEqual(m.update(3,Frame()),([],False))
    def setUp(self):
        self.face=[point(.5,.3) for _ in range(478)]
        self.face[234]=point(.4,.3);self.face[454]=point(.6,.3);self.face[152]=point(.5,.4);self.face[10]=point(.5,.2)
        self.pose=[point(.5,.5) for _ in range(33)]
        self.pose[0]=point(.5,.3);self.pose[11]=point(.3,.45);self.pose[12]=point(.7,.45);self.pose[23]=point(.35,.85);self.pose[24]=point(.65,.85)
    def cues(self,objects,fresh=True):return landmarks_cues([self.face],[],[self.pose],objects,640,480,custom_fresh=fresh)
    def test_smoking_proxy(self):
        self.assertTrue(self.cues([box('cigarette',[.49,.29,.55,.31])])['smoking']);self.assertFalse(self.cues([])['smoking']);self.assertIsNone(self.cues([],False)['smoking'])
    def test_belt_explicit_only(self):
        r=[.35,.5,.65,.8]
        self.assertTrue(self.cues([box('seatbelt_fastened',r)])['seatbelt']);self.assertFalse(self.cues([box('seatbelt_unfastened',r)])['seatbelt']);self.assertIsNone(self.cues([])['seatbelt']);self.assertIsNone(self.cues([box('seatbelt_fastened',r),box('seatbelt_unfastened',r)])['seatbelt']);self.assertIsNone(self.cues([box('seatbelt_unfastened',r)],False)['seatbelt'])
    def test_cropped_hips_still_support_both_belt_classes(self):
        self.pose[23].visibility=self.pose[24].visibility=.1
        self.assertIs(self.cues([box('seatbelt_unfastened',[.35,.5,.65,.8])])['seatbelt'],False)
        self.assertIs(self.cues([box('seatbelt_fastened',[.35,.5,.65,.8])])['seatbelt'],True)
    def test_face_fallback_when_pose_not_available(self):
        result=landmarks_cues([self.face],[],[],[box('seatbelt_fastened',[.36,.5,.65,.75])],640,480,True)
        self.assertIs(result['seatbelt'],True)
    def test_passenger_box_cannot_trigger_warning(self):
        self.assertIsNone(self.cues([box('seatbelt_unfastened',[.81,.48,.98,.88])])['seatbelt'])
    def test_full_person_box_can_cover_driver_torso(self):
        self.assertIs(self.cues([box('seatbelt_fastened',[.18,.10,.82,1])])['seatbelt'],True)
    def test_unknown_without_driver_or_with_low_confidence(self):
        item=box('seatbelt_unfastened',[.35,.5,.65,.8])
        self.assertIsNone(landmarks_cues([],[],[],[item],640,480,True)['seatbelt'])
        self.assertIsNone(self.cues([{**item,'score':.35}])['seatbelt'])
    def test_crop_retry_remaps_detection_to_original_frame(self):
        import numpy as np
        from unittest.mock import Mock
        from seatbelt import belt_evidence
        def result(cls, conf, coords):
            boxes=P(cls=np.array(cls),conf=np.array(conf),xyxyn=np.array(coords))
            return [P(boxes=P(cpu=lambda: boxes))]
        with BehaviourMonitor() as m:
            m.model=Mock();m.device='cpu';m.labels={1:'seatbelt_fastened',2:'seatbelt_unfastened'}
            m.model.predict.side_effect=[result([],[],[]),result([1],[.85],[[.2,.2,.8,.8]])]
            region=(.3,.35,.7,.9)
            boxes=m.predict(np.zeros((480,640,3),dtype=np.uint8),region)
            self.assertEqual(m.model.predict.call_count,2)
            self.assertEqual(boxes[0]['source'],'torso_crop')
            self.assertIs(belt_evidence(boxes,region)[0],True)
    def test_no_extra_inference_for_reliable_full_frame_match(self):
        import numpy as np
        from unittest.mock import Mock
        with BehaviourMonitor() as m:
            m.model=Mock();m.device='cpu';m.labels={1:'seatbelt_fastened',2:'seatbelt_unfastened'}
            arr=P(cls=np.array([1]),conf=np.array([.9]),xyxyn=np.array([[.35,.45,.65,.8]]))
            m.model.predict.return_value=[P(boxes=P(cpu=lambda: arr))]
            self.assertEqual(len(m.predict(np.zeros((480,640,3),dtype=np.uint8),(.3,.35,.7,.9))),1)
            self.assertEqual(m.model.predict.call_count,1)

class PhoneClassTests(unittest.TestCase):
    def test_phone_class_is_used_without_dropping_required_classes(self):
        from behaviour_model import class_map
        mapped=class_map({0:'cigarette',1:'seatbelt_on',2:'seatbelt_off',5:'phone'})
        self.assertEqual(mapped[5],'cell phone')
        self.assertEqual(mapped[0],'cigarette')
