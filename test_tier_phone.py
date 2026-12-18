import unittest
from web_app import collect_action_alerts, fatigue_score_alert

class PhoneAlertTests(unittest.TestCase):
    def test_visible_phone_generates_alert_without_hand_association(self):
        alerts=collect_action_alerts({'alerts':[]},[{'label':'cell phone'}])
        phone=next(a for a in alerts if a['code']=='PHONE_USE');self.assertTrue(phone['object_only']);self.assertEqual(phone['severity'],'CRITICAL');self.assertEqual(phone['priority'],150)
    def test_no_phone_no_phone_alert(self):
        self.assertFalse(any(a['code']=='PHONE_USE' for a in collect_action_alerts({'alerts':[]},[])))
    def test_fatigue_score_bands(self):
        self.assertIsNone(fatigue_score_alert(34))
        self.assertEqual(fatigue_score_alert(35)['severity'],'ADVISORY')
        self.assertEqual(fatigue_score_alert(65)['severity'],'WARNING')
        self.assertEqual(fatigue_score_alert(85)['severity'],'CRITICAL')
    def test_one_raised_hand_is_warning(self):
        alert=next(a for a in collect_action_alerts({'alerts':[]},[],raised_hands=1) if a['code']=='ONE_HAND_RAISED')
        self.assertEqual(alert['severity'],'WARNING')

if __name__=='__main__': unittest.main()
