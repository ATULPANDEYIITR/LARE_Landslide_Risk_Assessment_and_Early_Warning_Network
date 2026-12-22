from __future__ import annotations

import json
import threading
import unittest
from http.client import HTTPConnection

from lare.risk import LandslideRiskEngine
from lare.server import LAREHTTPServer


OBSERVATION = {
    "station_id": "HILL-HTTP",
    "observed_at": "2026-12-22T12:00:00Z",
    "latitude": 27.98,
    "longitude": 86.92,
    "rainfall_24h_mm": 60,
    "soil_moisture_pct": 70,
    "slope_degrees": 35,
    "susceptibility_index": 0.6,
}


class HTTPIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.server = LAREHTTPServer(("127.0.0.1", 0), LandslideRiskEngine(), 4096)
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        cls.port = cls.server.server_address[1]

    @classmethod
    def tearDownClass(cls) -> None:
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(timeout=2)

    def request(self, method: str, path: str, body: bytes | None = None, headers: dict[str, str] | None = None):
        connection = HTTPConnection("127.0.0.1", self.port, timeout=3)
        connection.request(method, path, body=body, headers=headers or {})
        response = connection.getresponse()
        payload = response.read()
        connection.close()
        return response.status, response.getheader("Content-Type"), json.loads(payload) if payload else None

    def test_health_endpoint(self) -> None:
        status, content_type, payload = self.request("GET", "/healthz")
        self.assertEqual(status, 200)
        self.assertIn("application/json", content_type or "")
        self.assertEqual(payload["status"], "ok")

    def test_assessment_endpoint(self) -> None:
        status, _, payload = self.request("POST", "/v1/assess", json.dumps(OBSERVATION).encode(), {"Content-Type": "application/json"})
        self.assertEqual(status, 200)
        self.assertEqual(payload["station_id"], "HILL-HTTP")

    def test_rejects_wrong_content_type(self) -> None:
        status, _, payload = self.request("POST", "/v1/assess", b"{}", {"Content-Type": "text/plain"})
        self.assertEqual(status, 415)
        self.assertEqual(payload["error"], "unsupported_media_type")

    def test_rejects_invalid_observation(self) -> None:
        status, _, payload = self.request("POST", "/v1/assess", b"{bad", {"Content-Type": "application/json"})
        self.assertEqual(status, 400)
        self.assertEqual(payload["error"], "invalid_observation")

    def test_rejects_oversized_request(self) -> None:
        body = b" " * 4097
        status, _, payload = self.request("POST", "/v1/assess", body, {"Content-Type": "application/json"})
        self.assertEqual(status, 413)
        self.assertEqual(payload["error"], "payload_too_large")

    def test_unknown_route_returns_404(self) -> None:
        status, _, payload = self.request("GET", "/missing")
        self.assertEqual(status, 404)
        self.assertEqual(payload["error"], "not_found")


if __name__ == "__main__":
    unittest.main()
