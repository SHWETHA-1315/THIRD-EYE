import unittest
from types import SimpleNamespace as P
from gestures import GestureTracker

def hand(x,y): return [P(x=x,y=y) for _ in range(21)]
def body():
    points=[P(x=.5,y=.5,visibility=1) for _ in range(33)]
    points[11]=P(x=.3,y=.3,visibility=1)
    points[12]=P(x=.7,y=.3,visibility=1)
    return [points]
class GestureTests(unittest.TestCase):
    def test_chest_requires_duration_and_only_one_event(self):
        g=GestureTracker()
        for i in range(51): d=g.update(i/10,[hand(.5,.46)],body(),[],640,480)
        self.assertTrue(d['alert']);self.assertTrue(d['new_alert'])
        self.assertFalse(g.update(5.1,[hand(.5,.46)],body(),[],640,480)['new_alert'])
    def test_hidden_hand_resets(self):
        g=GestureTracker()
        for i in range(25):g.update(i/10,[hand(.5,.46)],body(),[],640,480)
        self.assertFalse(g.update(2.5,[],body(),[],640,480)['alert'])
        self.assertFalse(g.update(2.6,[hand(.5,.46)],body(),[],640,480)['alert'])
    def test_missing_shoulders_does_not_guess(self):
        self.assertFalse(GestureTracker().update(0,[hand(.5,.46)],[],[],640,480)['chest_available'])
    def test_gap_does_not_count(self):
        g=GestureTracker();g.update(0,[hand(.5,.46)],body(),[],640,480)
        self.assertFalse(g.update(4,[hand(.5,.46)],body(),[],640,480)['alert'])
    def test_near_face(self):
        face=[[P(x=.4,y=.1),P(x=.6,y=.3)]];g=GestureTracker()
        for i in range(21): d=g.update(i/10,[hand(.5,.2)],[],face,640,480)
        self.assertEqual(d['kind'],'FACE');self.assertTrue(d['alert'])
    def test_far_hand_no_alarm(self):
        self.assertIsNone(GestureTracker().update(0,[hand(.95,.9)],body(),[],640,480)['kind'])
