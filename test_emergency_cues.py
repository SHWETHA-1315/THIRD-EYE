import unittest
from emergency_cues import EmergencyCues
from owner_alerts import OwnerAlerts

class EmergencyCueTests(unittest.TestCase):
    def test_chest_warning_then_call_at_ten_seconds(self):
        e=EmergencyCues()
        for i in range(100):self.assertEqual(e.update(i/10,True,False,True),())
        self.assertEqual(e.update(10,True,False,True),('CHEST',))
        self.assertEqual(e.update(10.1,True,False,True),())
    def test_slump_never_escalates(self):
        e=EmergencyCues()
        for i in range(300):self.assertEqual(e.update(i/10,False,True,True),())
    def test_no_escalation_unarmed_or_across_gap(self):
        e=EmergencyCues()
        for i in range(200):self.assertEqual(e.update(i/10,True,True,False),())
        self.assertEqual(e.update(20,True,False,True),())
        self.assertEqual(e.update(26,True,False,True),())
    def test_chest_once_until_observed_release(self):
        e=EmergencyCues()
        for i in range(100):e.update(i/10,True,True,True)
        self.assertEqual(e.update(10,True,True,True),('CHEST',))
        e.update(12,None,True,True)
        for i in range(121,230):self.assertEqual(e.update(i/10,True,True,True),())
        e.update(23,False,True,True)
        for i in range(231,331):self.assertEqual(e.update(i/10,True,True,True),())
        self.assertEqual(e.update(33.1,True,True,True),('CHEST',))

class OwnerAlertTests(unittest.TestCase):
    def test_grouped_warnings_and_advisories_respect_cooldown(self):
        e=OwnerAlerts();alerts=[{'code':'PHONE_USE','severity':'CRITICAL'},{'code':'YAWN','severity':'ADVISORY'},{'code':'REST_BREAK','severity':'ADVISORY'},{'code':'CHEST','severity':'WARNING'}]
        e.observe(alerts,True,True);msg,keys=e.batch(0)
        self.assertIn('phone use',msg);self.assertIn('yawn',msg);self.assertNotIn('rest break',msg);self.assertIn('chest',msg)
        self.assertLessEqual(len(msg),120);e.queued(0,keys);e.observe(alerts,True,True);self.assertFalse(e.pending)
        e.observe([{'code':'BOTH_EARBUDS','severity':'WARNING'}],True,True)
        self.assertEqual(e.batch(64),(None,[]));self.assertIn('both earbuds',e.batch(65)[0])
    def test_rejected_cooldown_retains_pending(self):
        e=OwnerAlerts();e.observe([{'code':'YAWN','severity':'ADVISORY'}],True,False)
        e.queued(0,['YAWN']);e.restore({'YAWN':'ADVISORY'});self.assertIn('yawn',e.batch(65)[0])
    def test_no_messages_without_opt_in(self):
        e=OwnerAlerts();e.observe([{'code':'PHONE_USE','severity':'CRITICAL'}],False,False);self.assertEqual(e.batch(100),(None,[]))
