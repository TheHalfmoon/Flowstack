"""The desktop host must receive its numeric listener without a DNS lookup."""
from contextlib import closing
from http.client import HTTPConnection
from threading import Thread
import unittest
from unittest.mock import Mock, patch

from app import serve


class LoopbackTests(unittest.TestCase):
    def test_offline_bind_and_origin_checks(self):
        store = Mock()
        store.request.return_value = b"{}"
        with patch("socket.getfqdn", side_effect=AssertionError("unexpected reverse lookup")):
            with serve(store) as server:
                host, port = server.server_address
                self.assertEqual(host, "127.0.0.1")
                self.assertEqual((server.server_name, server.server_port), (host, port))
                self.assertGreater(port, 0)
                thread = Thread(target=server.serve_forever, args=(0.05,), daemon=True)
                thread.start()
                try:
                    for headers, expected in (({}, 200), ({"Host": "invalid.example"}, 403),
                                              ({"Origin": "https://invalid.example"}, 403),
                                              ({"Sec-Fetch-Site": "cross-site"}, 403)):
                        with self.subTest(headers=headers), closing(HTTPConnection(host, port, timeout=3)) as client:
                            client.request("GET", "/state", headers=headers)
                            response = client.getresponse()
                            self.assertEqual(response.status, expected)
                            policy = response.getheader("Content-Security-Policy")
                            self.assertIn("default-src 'self'", policy)
                            self.assertNotIn("unsafe-eval", policy)
                            response.read()
                finally:
                    server.shutdown()
                    thread.join()
        store.request.assert_called_once_with("state", None)
