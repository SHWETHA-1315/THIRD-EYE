import json
import threading
import unittest
from urllib.request import Request,urlopen
from urllib.error import HTTPError
from http.server import ThreadingHTTPServer
from web_app import Handler,TOKEN,BUILD

class WebTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server=ThreadingHTTPServer(('127.0.0.1',0),Handler)
        cls.worker=threading.Thread(target=cls.server.serve_forever,daemon=True);cls.worker.start()
        cls.base='http://127.0.0.1:'+str(cls.server.server_port)
    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown();cls.server.server_close();cls.worker.join()
    def test_page_and_status_no_camera(self):
        with urlopen(self.base+'/') as r: body=r.read().decode()
        self.assertIn('<h1>THIRD EYE</h1>',body)
        self.assertNotIn('fpsTargetStatus',body)
        self.assertIn('FACE ANALYSIS · ACTUAL FPS',body)
        self.assertNotIn('FACE ANALYSIS · GOVERNOR TARGET',body)
        self.assertIn('Measured camera FPS',body)
        self.assertNotIn('FPS governor target',body)
        self.assertLess(body.index('id=\"metricsHeading\"'),body.index('id=\"alarms\"'))
        self.assertNotIn('insertAdjacentElement(\'afterend\',alarmPanel)',body)
        self.assertIn('ALARM SETTINGS',body)
        self.assertIn('monitoringPulse',body)
        self.assertNotIn('relayOwnerAlerts',body)
        self.assertIn('chest 10s only',body)
        self.assertNotIn('__TOKEN__',body)
        self.assertIn("d.build!=='"+BUILD+"'",body)
        self.assertNotIn('__BUILD__',body)
        with urlopen(self.base+'/api/status') as r: status=json.load(r)
        self.assertFalse(status['running'])
    def test_untrusted_post_rejected(self):
        with self.assertRaises(HTTPError) as e: urlopen(Request(self.base+'/api/start',data=b'{}'))
        self.assertEqual(e.exception.code,403)
    def test_settings_reject_bad_values(self):
        req=Request(self.base+'/api/settings',data=b'{"eye_seconds":-1}',headers={'X-Session-Token':TOKEN})
        with self.assertRaises(HTTPError) as e: urlopen(req)
        self.assertEqual(e.exception.code,400)
    def test_report(self):
        with urlopen(self.base+'/api/report') as r: report=json.load(r)
        self.assertTrue(report['prototype'])
    def test_face_list_requires_session_token(self):
        with self.assertRaises(HTTPError) as e: urlopen(self.base+'/api/face/list')
        self.assertEqual(e.exception.code,403)
        req=Request(self.base+'/api/face/list',headers={'X-Session-Token':TOKEN})
        with urlopen(req) as r: data=json.load(r)
        self.assertIsInstance(data['drivers'],list)
    def test_wheel_area_api(self):
        req=Request(self.base+'/api/wheel',data=b'{"area":[0.2,0.5,0.8,0.95]}',headers={'X-Session-Token':TOKEN})
        with urlopen(req) as r:self.assertTrue(json.load(r)['ok'])
        with urlopen(self.base+'/api/status') as r:self.assertEqual(json.load(r)['wheel_area'],[.2,.5,.8,.95])
        req=Request(self.base+'/api/wheel',data=b'{"area":null}',headers={'X-Session-Token':TOKEN})
        with urlopen(req):pass
    def test_invalid_wheel_api(self):
        req=Request(self.base+'/api/wheel',data=b'{"area":[0,0,2,2]}',headers={'X-Session-Token':TOKEN})
        with self.assertRaises(HTTPError) as e:urlopen(req)
        self.assertEqual(e.exception.code,400)
    def test_new_build_is_visible(self):
        with urlopen(self.base+'/api/version') as r:self.assertEqual(json.load(r)['build'],BUILD)
        with urlopen(self.base+'/') as r:body=r.read().decode()
        self.assertIn('Available cameras',body)
        self.assertIn('Test strong sound',body)
    def test_console_assets_and_model_status(self):
        with urlopen(self.base+'/') as r: body=r.read().decode()
        self.assertIn('/static/console.js',body)
        with urlopen(self.base+'/static/console.js') as r: console_js=r.read().decode()
        self.assertIn("fmt(d.fps,'fps')",console_js)
        self.assertNotIn('d.fps_governor_target||38',console_js)
        self.assertIn('/static/console.css',body)
        self.assertNotIn('/static/figma_exact.js',body)
        self.assertEqual(body.count('data-buzzer='),33)
        for asset in ('console.css','console.js'):
            with urlopen(self.base+'/static/'+asset) as r:self.assertGreater(len(r.read()),100)
        with urlopen(self.base+'/api/model-status') as r: status=json.load(r)
        self.assertIsInstance(status['available'],bool)
        self.assertIn('status',status)
    def test_preview_etag_skips_duplicate_frame(self):
        from web_app import monitor
        old_jpeg=monitor.jpeg;old_at=getattr(monitor,'frame_at',None)
        try:
            with monitor.lock:monitor.jpeg=b'test-jpeg';monitor.frame_at=123.456
            with urlopen(self.base+'/frame.jpg') as response:
                self.assertEqual(response.read(),b'test-jpeg')
                tag=response.headers['ETag']
            request=Request(self.base+'/frame.jpg',headers={'If-None-Match':tag})
            with self.assertRaises(HTTPError) as error:urlopen(request)
            self.assertEqual(error.exception.code,304)
        finally:
            with monitor.lock:
                monitor.jpeg=old_jpeg
                if old_at is None:del monitor.frame_at
                else:monitor.frame_at=old_at
    def test_owner_alerts_require_connected_phone(self):
        from web_app import monitor
        old_status=monitor.phone.status;old_enabled=monitor.auto_owner_alerts
        try:
            monitor.phone.status='Disconnected'
            req=Request(self.base+'/api/phone/owner-alerts',data=b'{"enabled":true}',headers={'X-Session-Token':TOKEN})
            with self.assertRaises(HTTPError) as e:urlopen(req)
            self.assertEqual(e.exception.code,400)
            req=Request(self.base+'/api/phone/owner-alerts',data=b'{"enabled":false}',headers={'X-Session-Token':TOKEN})
            with urlopen(req):pass
            self.assertFalse(monitor.auto_owner_alerts)
        finally:
            monitor.phone.status=old_status;monitor.auto_owner_alerts=old_enabled
    def test_arm_checks_fresh_readiness(self):
        from unittest.mock import patch
        from web_app import monitor
        try:
            with patch.object(monitor.phone,'refresh_readiness',return_value=True) as refresh:
                req=Request(self.base+'/api/phone/arm',data=b'{"enabled":true}',headers={'X-Session-Token':TOKEN})
                with urlopen(req) as r:self.assertTrue(json.load(r)['ok'])
                self.assertTrue(monitor.auto_sos);refresh.assert_called_once()
            req=Request(self.base+'/api/phone/arm',data=b'{"enabled":false}',headers={'X-Session-Token':TOKEN})
            with urlopen(req):pass
            self.assertFalse(monitor.auto_sos)
        finally:monitor.auto_sos=False
    def test_unknown_route(self):
        with self.assertRaises(HTTPError) as e: urlopen(self.base+'/missing')
        self.assertEqual(e.exception.code,404)
if __name__=='__main__': unittest.main()
