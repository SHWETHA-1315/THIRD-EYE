import unittest
from types import SimpleNamespace as P
from driving import Signals,DrivingRules,validate_wheel,signals_from_landmarks

class RulesTests(unittest.TestCase):
 def setUp(self):self.r=DrivingRules()
 def frames(self,start,end,**kw):
  for i in range(round(start*20),round(end*20)+1):out=self.r.update(i/20,Signals(face_valid=True,**kw))
  return out
 def codes(self,d):return {a['code'] for a in d['alerts']}
 def test_both_hands_away(self):
  kw=dict(wheel_known=True,hands_visible=2,hands_in_wheel=0)
  self.assertNotIn('BOTH_HANDS_AWAY',self.codes(self.frames(0,.6,**kw)))
  self.assertIn('BOTH_HANDS_AWAY',self.codes(self.frames(.65,.8,**kw)))
 def test_hidden_hands_not_assumed_off_wheel(self):
  self.assertNotIn('BOTH_HANDS_AWAY',self.codes(self.frames(0,12,wheel_known=True,hands_visible=0)))
 def test_no_wheel_no_contact_guess(self):
  self.assertNotIn('BOTH_HANDS_AWAY',self.codes(self.frames(0,12,hands_visible=2)))
 def test_one_hand_warning_after_sustained_1_5_seconds(self):
  kw=dict(wheel_known=True,hands_visible=2,hands_in_wheel=1)
  self.assertNotIn('ONE_HAND_AWAY',self.codes(self.frames(0,1.4,**kw)))
  self.assertIn('ONE_HAND_AWAY',self.codes(self.frames(1.45,1.6,**kw)))
 def test_both_hands_away_is_critical(self):
  kw=dict(wheel_known=True,hands_visible=2,hands_in_wheel=0)
  d=self.frames(0,.8,**kw)
  alert=next(a for a in d['alerts'] if a['code']=='BOTH_HANDS_AWAY')
  self.assertEqual(alert['severity'],'CRITICAL')
 def test_head_three_seconds(self):
  self.assertNotIn('HEAD_AWAY',self.codes(self.frames(0,2.9,head_away=True)))
  self.assertIn('HEAD_AWAY',self.codes(self.frames(2.95,3.1,head_away=True)))
 def test_three_separate_turns_in_ten_seconds(self):
  for t in (0,2,4):
   self.frames(t,t+.5,head_away=True);d=self.frames(t+.55,t+1.95)
  self.assertIn('REPEATED_TURNS',self.codes(d))
 def test_one_sustained_turn_not_three_turns(self):
  self.assertEqual(self.frames(0,9,head_away=True)['turns_10s'],1)
 def test_turns_expire(self):
  self.frames(0,.5,head_away=True);self.frames(.55,11)
  self.assertEqual(self.frames(11.05,11.1)['turns_10s'],0)
 def test_sixth_mouth_cycle(self):
  for t in range(5):
   self.frames(t,t+.4,near_mouth=True);d=self.frames(t+.45,t+.95)
  self.assertNotIn('REPEATED_MOUTH',self.codes(d))
  d=self.frames(5,5.4,near_mouth=True)
  self.assertIn('REPEATED_MOUTH',self.codes(d));self.assertEqual(d['mouth_cycles_60s'],6)
 def test_sustained_hand_near_mouth_counts_once(self):
  self.assertEqual(self.frames(0,20,near_mouth=True)['mouth_cycles_60s'],1)
 def test_both_hands_face(self):self.assertIn('BOTH_HANDS_FACE',self.codes(self.frames(0,.6,face_hands=2)))
 def test_chest_prompt_not_diagnosis(self):
  d=self.frames(0,4.8,near_chest=True);self.assertNotIn('CHEST',self.codes(d))
  d=self.frames(4.9,5.1,near_chest=True);self.assertIn('CHEST',self.codes(d))
  self.assertNotIn('CHEST',self.codes(self.frames(5.2,5.3,near_chest=False)))
  self.assertNotIn('heart attack',d['alerts'][0]['message'].lower())
 def test_phone_priority(self):
  d=self.frames(0,1,phone=True,wheel_known=True,hands_visible=2)
  self.assertEqual(d['alerts'][0]['code'],'PHONE_USE');self.assertEqual(d['alerts'][0]['severity'],'CRITICAL')
 def test_phone_ear(self):self.assertIn('PHONE_CALL',self.codes(self.frames(0,1,phone=True,phone_ear=True)))
 def test_drinking(self):self.assertIn('DRINKING',self.codes(self.frames(0,1.4,bottle_mouth=True)))
 def test_no_duplicate_event_per_episode(self):
  d=self.frames(0,1,phone=True);self.assertFalse(d['new_alerts'])
  self.frames(1.05,1.2)
  events=[]
  for i in range(25,39):events.extend(self.r.update(i/20,Signals(face_valid=True,phone=True))['new_alerts'])
  self.assertEqual(len(events),1)
 def test_gap_not_assumed_observed(self):
  self.frames(0,2.9,head_away=True);d=self.r.update(6,Signals(face_valid=True,head_away=True))
  self.assertNotIn('HEAD_AWAY',self.codes(d))
 def test_face_loss_clears_alerts(self):
  self.frames(0,1,phone=True);self.assertFalse(self.r.update(1.1,Signals(face_valid=False,phone=True))['alerts'])
 def test_calibration_suppresses(self):self.assertFalse(self.frames(0,10,phone=True,calibrating=True)['alerts'])
 def test_bad_wheel_coordinates(self):
  for x in ([0,0,.01,.01],[0,0,2,1],[0,0,float('nan'),1],['a',0,1,1],{}):
   with self.assertRaises(ValueError):validate_wheel(x)
  self.assertEqual(validate_wheel([.2,.4,.8,.9]),[.2,.4,.8,.9])

class GeometryTests(unittest.TestCase):
 def face(self):
  pts=[P(x=.5,y=.3) for _ in range(478)];pts[0]=P(x=.4,y=.15);pts[1]=P(x=.6,y=.45)
  pts[13]=pts[14]=P(x=.5,y=.4)
  return [pts]
 def signal(self,hands,objects=(),quality='TRACKED'):
  return signals_from_landmarks(hands,[],self.face(),(0,0,0),quality,False,[.2,.65,.8,.9],objects,640,480)
 def hand(self,x,y):return [P(x=x,y=y) for _ in range(21)]
 def test_hand_near_face_not_phone(self):self.assertFalse(self.signal([self.hand(.5,.4)]).phone)
 def test_phone_requires_hand_association(self):
  obj={'label':'cell phone','score':.9,'box':[.45,.3,.55,.5]}
  self.assertFalse(self.signal([], [obj]).phone)
  self.assertTrue(self.signal([self.hand(.5,.4)],[obj]).phone)
 def test_weak_object_ignored(self):
  self.assertFalse(self.signal([self.hand(.5,.4)],[{'label':'cell phone','score':.2,'box':[.45,.3,.55,.5]}]).phone)
 def test_bottle_not_near_mouth(self):
  obj={'label':'bottle','score':.9,'box':[.45,.7,.55,.9]}
  self.assertFalse(self.signal([self.hand(.5,.8)],[obj]).bottle_mouth)
 def test_bottle_near_mouth(self):
  obj={'label':'bottle','score':.9,'box':[.45,.35,.55,.5]}
  self.assertTrue(self.signal([self.hand(.5,.4)],[obj]).bottle_mouth)
 def test_two_visible_hands_in_wheel(self):
  s=self.signal([self.hand(.3,.8),self.hand(.7,.8)])
  self.assertEqual(s.hands_in_wheel,2)
 def test_dark_invalid(self):self.assertFalse(self.signal([self.hand(.5,.4)],quality='TOO DARK').face_valid)

if __name__=='__main__':unittest.main()
