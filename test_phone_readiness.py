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

class R24Tests(unittest.TestCase):
    def test_ping_retry_does_not_send_sos(self):
        from unittest.mock import patch
        relay=Mock()
        relay.ping.side_effect=[RuntimeError('port waking'),{'accepted':True,'status':'CONNECTED','emergency_ready':True,'location_status':'Recent fix available'}]
        p=PhoneLink()
        with patch('phone_link.BluetoothRelay',return_value=relay),patch('phone_link.time.sleep'):
            p._connect('COM7',0)
        self.assertEqual(relay.ping.call_count,2)
        relay.send_sos.assert_not_called()
        self.assertEqual(p.status,'Connected')
        self.assertIn('Recent fix',p.detail)
    def test_earbud_sides_confirm_independently(self):
        from unittest.mock import patch
        from concurrent.futures import Future
        from earbuds import EarbudMonitor
        with patch('earbuds.MODEL_PATH') as path,EarbudMonitor() as monitor:
            path.is_file.return_value=True
            monitor.model=Mock();monitor.submit_interval=60
            regions=[(0,0,20,20),(20,0,40,20)]
            for now,sides,expected in [(1,[True,False],False),(2,[True,False],False),(3,[True,True],False),(4,[True,True],True)]:
                f=Future();f.set_result(sides);monitor.pending=f;monitor.job_epoch=monitor.epoch;monitor.last_submit=now
                self.assertEqual(monitor.update(now,None,regions),expected)
            self.assertFalse(monitor.update(5,None,None))

class EarbudR25Tests(unittest.TestCase):
    def test_alert_for_one_earbud_and_two(self):
        from earbuds import confirmed_alert
        self.assertIsNone(confirmed_alert(0))
        self.assertEqual(confirmed_alert(1)['code'],'SINGLE_EARBUD')
        self.assertTrue(confirmed_alert(1)['object_only'])
        self.assertEqual(confirmed_alert(2)['code'],'BOTH_EARBUDS')
    def test_driver_region_association(self):
        from earbuds import classify_boxes,head_crop
        regions=[(10,10,30,40),(70,10,90,40)]
        self.assertEqual(classify_boxes([(15,15,25,25)],regions),[True,False])
        self.assertEqual(classify_boxes([(75,15,85,25)],regions),[False,True])
        self.assertEqual(classify_boxes([(110,10,120,20)],regions),[False,False])
        self.assertEqual(head_crop(regions,(100,150,3)),(0,0,104,54))
    def test_single_confirmed_clears_when_face_lost(self):
        from unittest.mock import patch
        from concurrent.futures import Future
        from earbuds import EarbudMonitor
        with patch('earbuds.MODEL_PATH') as path,EarbudMonitor() as m:
            path.is_file.return_value=True;m.model=Mock();m.submit_interval=60
            regions=[(0,0,20,20),(20,0,40,20)]
            for now in (1,2):
                f=Future();f.set_result([False,True]);m.pending=f;m.job_epoch=m.epoch;m.last_submit=now
                m.update(now,None,regions)
            self.assertEqual(m.confirmed_count,1)
            self.assertIn('detected',m.status)
            m.update(3,None,None);self.assertEqual(m.confirmed_count,0)
    def test_error_retained_and_recovery(self):
        from unittest.mock import patch
        from concurrent.futures import Future
        from earbuds import EarbudMonitor
        with patch('earbuds.MODEL_PATH') as path,EarbudMonitor() as m:
            path.is_file.return_value=True
            f=Future();f.set_exception(ValueError('bad weights'));m.pending=f;m.job_epoch=m.epoch;m.last_submit=1
            m.update(2,None,[(0,0,20,20),None])
            self.assertIn('bad weights',m.status);self.assertEqual(m.confirmed_count,0)
