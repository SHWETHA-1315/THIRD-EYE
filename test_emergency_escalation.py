import unittest
from emergency_escalation import SlumpEscalation

class SlumpEscalationTests(unittest.TestCase):
    def test_no_call_before_five_seconds_and_only_once(self):
        timer=SlumpEscalation(5)
        self.assertFalse(timer.update(10,True))
        self.assertFalse(timer.update(14.99,True))
        self.assertTrue(timer.update(15,True))
        self.assertFalse(timer.update(16,True))
    def test_recovery_cancels_and_resets_timer(self):
        timer=SlumpEscalation(5)
        self.assertFalse(timer.update(0,True))
        self.assertFalse(timer.update(3,True))
        self.assertFalse(timer.update(3.1,False))
        self.assertFalse(timer.update(4,True))
        self.assertFalse(timer.update(8.9,True))
        self.assertTrue(timer.update(9,True))
    def test_negative_duration_rejected(self):
        with self.assertRaises(ValueError):SlumpEscalation(0)

if __name__=='__main__':unittest.main()
