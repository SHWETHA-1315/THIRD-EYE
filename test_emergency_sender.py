import json
import unittest
from safedrive_sender import BluetoothRelay

class FakeSerial:
    def __init__(self): self.is_open=True; self.pending=bytearray(); self.packets=[]
    def write(self,data):
        packet=json.loads(data.decode().strip()); self.packets.append(packet)
        reply={"v":1,"id":packet["id"],"accepted":True,"status":"SMS_QUEUED_CALL_REQUESTED_TO_PRIMARY_CONTACT"}
        self.pending.extend(json.dumps(reply).encode()+b"\n")
        return len(data)
    def flush(self): pass
    def read(self,n):
        if not self.pending:return b""
        value=self.pending[0];del self.pending[0];return bytes([value])
    def close(self): self.is_open=False

class EmergencySenderTests(unittest.TestCase):
    def test_only_text_packet(self):
        serial=FakeSerial();relay=BluetoothRelay("COM7",transport=serial)
        relay.send_sos("Chest held 10 seconds",call=True)
        self.assertEqual(len(serial.packets),1)
        self.assertEqual(serial.packets[0]["type"],"SOS")
        self.assertTrue(serial.packets[0]["call"])
        self.assertIn("Chest",serial.packets[0]["message"])
        self.assertFalse(hasattr(relay,"send_photo"))
    def test_no_ordinary_alert_or_legacy_relay(self):
        from phone_link import PhoneLink
        from unittest.mock import Mock
        p=PhoneLink();p.relay=Mock();p.status='Connected'
        self.assertFalse(p.send('Chest',call=True))
        p.emergency_ready=True
        self.assertFalse(p.send('Yawn'))
        p.relay.send_sos.assert_not_called()
    def test_one_call_sms_request_no_photo(self):
        from phone_link import PhoneLink
        from unittest.mock import Mock, patch
        p=PhoneLink();p.relay=Mock();p.status='Connected';p.emergency_ready=True
        p.relay.send_sos.return_value={'accepted':True,'status':'SMS_QUEUED_CALL_REQUESTED_TO_PRIMARY_CONTACT'}
        class Immediate:
            def __init__(self,target,args,daemon):self.target=target;self.args=args
            def start(self):self.target(*self.args)
        with patch('phone_link.threading.Thread',Immediate):self.assertTrue(p.send('Slump 5 seconds',call=True))
        p.relay.send_sos.assert_called_once_with('Slump 5 seconds',call=True)
        self.assertFalse(hasattr(p,'send_photo'))
        self.assertIn('CALL_REQUESTED',p.snapshot()['detail'])

if __name__=='__main__':unittest.main()
