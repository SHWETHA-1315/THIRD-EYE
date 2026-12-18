import json
import unittest
import threading
from unittest.mock import patch
from safedrive_sender import BluetoothRelay, UnknownOutcome

class FakeSerial:
    is_open=True
    def __init__(self): self.buf=bytearray(); self.sent=[]
    def write(self, raw):
        packet=json.loads(raw); self.sent.append(packet)
        self.buf.extend((json.dumps({"v":1,"id":packet["id"],"accepted":True,"status":"CONNECTED" if packet["type"]=="PING" else "SMS_QUEUED"})+"\n").encode())
        return len(raw)
    def flush(self): pass
    def read(self,n):
        if not self.buf: return b""
        v=bytes(self.buf[:n]);del self.buf[:n];return v
    def close(self): self.is_open=False

class SenderTests(unittest.TestCase):
    def test_ping_never_sends_sos(self):
        io=FakeSerial(); relay=BluetoothRelay("FAKE",transport=io)
        self.assertEqual("CONNECTED",relay.ping()["status"])
        self.assertEqual(["PING"],[p["type"] for p in io.sent])
    def test_sos_keeps_id_and_bounds_payload(self):
        io=FakeSerial(); relay=BluetoothRelay("FAKE",transport=io)
        relay.send_sos("a\n"*200,alert_id="same-alert-123")
        self.assertEqual("same-alert-123",io.sent[0]["id"])
        self.assertLessEqual(len(io.sent[0]["message"]),120)
        self.assertNotIn("\n",io.sent[0]["message"])
    def test_status_query_does_not_send_sos(self):
        io=FakeSerial(); relay=BluetoothRelay("FAKE",transport=io)
        relay.status("existing-123")
        self.assertEqual("STATUS",io.sent[0]["type"])
    def test_unknown_ack_no_automatic_resend(self):
        class NoAck(FakeSerial):
            def write(self,raw): self.sent.append(json.loads(raw)); return len(raw)
        io=NoAck();relay=BluetoothRelay("FAKE",transport=io,timeout=.005)
        with self.assertRaises(UnknownOutcome):relay.send_sos("Alert",alert_id="fixed-id-123")
        self.assertEqual(1,len(io.sent))
    def test_invalid_id_rejected_before_write(self):
        io=FakeSerial();relay=BluetoothRelay("FAKE",transport=io)
        with self.assertRaises(ValueError):relay.send_sos("Alert",alert_id="x\nbad")
        self.assertEqual([],io.sent)

class BridgeTests(unittest.TestCase):
    def test_detection_hook_keeps_only_one_sos_during_cooldown(self):
        from safedrive_sender import AlertBridge
        entered=threading.Event();release=threading.Event();completed=threading.Event()
        class SlowRelay:
            def __init__(self,port):pass
            def send_sos(self,message,alert_id=None):
                entered.set();release.wait(2)
                return {"id":alert_id,"accepted":True,"status":"SMS_QUEUED"}
            def close(self):pass
        results=[]
        with patch("safedrive_sender.BluetoothRelay",SlowRelay):
            bridge=AlertBridge("FAKE",on_result=lambda r:(results.append(r),completed.set()))
            try:
                alert_id=bridge.trigger("Confirmed emergency")
                self.assertIsNotNone(alert_id)
                self.assertTrue(entered.wait(1))
                self.assertIsNone(bridge.trigger("Same emergency next frame"))
                release.set();self.assertTrue(completed.wait(1))
                self.assertEqual(alert_id,results[0]["id"])
                self.assertEqual(1,len(results))
            finally:
                release.set();bridge.close()

if __name__=="__main__":unittest.main()
