from __future__ import annotations

import contextlib
import io
import json
import unittest
from unittest.mock import patch

from lare.cli import main


OBSERVATION = {
    "station_id": "HILL-CLI",
    "observed_at": "2026-12-22T12:00:00Z",
    "latitude": 27.98,
    "longitude": 86.92,
    "rainfall_24h_mm": 60,
    "soil_moisture_pct": 70,
    "slope_degrees": 35,
    "susceptibility_index": 0.6,
}


class CLITests(unittest.TestCase):
    def test_assess_reads_stdin_and_prints_json(self) -> None:
        output = io.StringIO()
        with patch("sys.stdin", io.StringIO(json.dumps(OBSERVATION))), contextlib.redirect_stdout(output):
            code = main(["assess", "-"])
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(output.getvalue())["station_id"], "HILL-CLI")

    def test_assess_returns_error_for_invalid_json(self) -> None:
        errors = io.StringIO()
        with patch("sys.stdin", io.StringIO("{")), contextlib.redirect_stderr(errors):
            code = main(["assess", "-"])
        self.assertEqual(code, 2)
        self.assertIn("lare:", errors.getvalue())


if __name__ == "__main__":
    unittest.main()
