import http.client
from pathlib import Path
import sys
import tempfile
import threading
import time
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from web_admin import JoinWindow, ThreadingHTTPServer, handler_for


class JoinTests(unittest.IsolatedAsyncioTestCase):
    async def test_idle_only_and_timeout(self):
        window = JoinWindow()
        self.assertFalse(window.request())
        window.state = 'online'
        self.assertTrue(window.request())
        self.assertFalse(window.request())
        self.assertFalse(window.take(False))
        window.deadline = time.monotonic() - .01
        self.assertFalse(window.take(True))
        self.assertTrue(window.request())
        window.finished.set()
        self.assertFalse(window.take(True))
        self.assertTrue(window.request())
        self.assertTrue(window.take(True))
        with patch('web_admin.windows_discovery'), patch('web_admin.asyncio.sleep') as delay:
            # Leave the chooser without a connection, e.g. closing the page.
            delay.side_effect = lambda _: window.finished.set()
            await window.wait_for_browser(Path('unused'))
            self.assertEqual(window.state, 'joining')

    def test_only_same_origin_can_signal_the_relay(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            (root / 'index.html').write_text('<head></head>')
            (root / 'private.txt').write_text('not-public')
            window = JoinWindow()
            window.state = 'online'
            with ThreadingHTTPServer(('127.0.0.1', 0), handler_for(root, window)) as server:
                thread = threading.Thread(target=server.serve_forever, daemon=True)
                thread.start()
                def fetch(method, path, **headers):
                    c = http.client.HTTPConnection(*server.server_address, timeout=3)
                    c.request(method, path, headers=headers)
                    r = c.getresponse()
                    result = (r.status, r.read())
                    c.close()
                    return result
                try:
                    base = 'http://127.0.0.1:' + str(server.server_port)
                    self.assertIn(b'vp-join', fetch('GET', '/bluetooth')[1])
                    self.assertEqual(fetch('GET', '/assets/../private.txt')[0], 404)
                    self.assertEqual(fetch('GET', '/_watch/state', Host='other')[0], 403)
                    self.assertEqual(fetch('POST', '/_watch/join', Origin=base)[0], 403)
                    headers = {'Origin': 'https://other.invalid', 'X-VelaPet-Join': '1'}
                    self.assertEqual(fetch('POST', '/_watch/join', **headers)[0], 403)
                    self.assertFalse(window.requested.is_set())
                    headers['Origin'] = base
                    self.assertEqual(fetch('POST', '/_watch/join', **headers)[0], 202)
                    self.assertEqual(fetch('POST', '/_watch/join', **headers)[0], 409)
                    self.assertEqual(fetch('POST', '/_watch/resume', **headers)[0], 204)
                    self.assertTrue(window.finished.is_set())
                finally:
                    server.shutdown()
                    thread.join()
