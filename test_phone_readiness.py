import unittest
from unittest.mock import Mock
from phone_link import PhoneLink

class PhoneReadinessTests(unittest.TestCase):
    def link(self, reply):
        p=PhoneLink();p.relay=Mock();p.relay.ping.return_value=reply;p.status='Connected';return p
    def test_stale_readiness_recovers_on_arm_check(self):
        p=self.link({'accepted':True,'status':'CONNECTED','emergency_ready':True})
        self.assertFalse(p.emergency_ready)
        self.assertTrue(p.refresh_readiness())
        self.assertTrue(p.emergency_ready);p.relay.send_sos.assert_not_called()
    def test_old_phone_cannot_be_marked_ready(self):
        p=self.link({'accepted':True,'status':'CONNECTED'})
        self.assertFalse(p.refresh_readiness());self.assertIn('Older phone app',p.detail)
        p.relay.send_sos.assert_not_called()
    def test_missing_permission_explained(self):
        p=self.link({'accepted':True,'status':'CONNECTED','emergency_ready':False,'readiness_reason':'Allow Phone permission on the relay app'})
        self.assertFalse(p.refresh_readiness());self.assertIn('Phone permission',p.detail)
    def test_lost_connection_does_not_arm(self):
        p=self.link({});p.relay.ping.side_effect=RuntimeError('timeout')
        with self.assertRaises(ValueError):p.refresh_readiness()
        self.assertFalse(p.emergency_ready);self.assertEqual(p.status,'Disconnected')
