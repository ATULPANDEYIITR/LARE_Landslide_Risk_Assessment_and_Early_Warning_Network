from __future__ import annotations

import math
import unittest

from lare.models import InputValidationError, Observation


VALID = {
    "station_id": "HILL-001",
    "observed_at": "2026-12-22T12:00:00Z",
    "latitude": 27.98,
    "longitude": 86.92,
    "rainfall_24h_mm": 50,
}


class ObservationTests(unittest.TestCase):
    def test_valid_observation_normalizes_timestamp_to_utc(self) -> None:
        observation = Observation.from_mapping({**VALID, "observed_at": "2026-12-22T17:30:00+05:30"})
        self.assertEqual(observation.observed_at.isoformat(), "2026-12-22T12:00:00+00:00")
        self.assertEqual(observation.rainfall_24h_mm, 50.0)

    def test_optional_measurements_can_be_absent(self) -> None:
        observation = Observation.from_mapping(VALID)
        self.assertIsNone(observation.rainfall_1h_mm)

    def test_rejects_missing_required_field(self) -> None:
        data = dict(VALID)
        del data["station_id"]
        with self.assertRaisesRegex(InputValidationError, "missing required"):
            Observation.from_mapping(data)

    def test_rejects_unknown_field(self) -> None:
        with self.assertRaisesRegex(InputValidationError, "unknown field"):
            Observation.from_mapping({**VALID, "rainfall": 20})

    def test_rejects_naive_timestamp(self) -> None:
        with self.assertRaisesRegex(InputValidationError, "timezone"):
            Observation.from_mapping({**VALID, "observed_at": "2026-12-22T12:00:00"})

    def test_rejects_invalid_coordinates(self) -> None:
        with self.assertRaisesRegex(InputValidationError, "latitude"):
            Observation.from_mapping({**VALID, "latitude": 91})

    def test_rejects_boolean_as_numeric(self) -> None:
        with self.assertRaisesRegex(InputValidationError, "must be a number"):
            Observation.from_mapping({**VALID, "rainfall_24h_mm": True})

    def test_rejects_non_finite_values(self) -> None:
        with self.assertRaisesRegex(InputValidationError, "finite"):
            Observation.from_mapping({**VALID, "rainfall_24h_mm": math.nan})

    def test_rejects_out_of_range_measurement(self) -> None:
        with self.assertRaisesRegex(InputValidationError, "between"):
            Observation.from_mapping({**VALID, "soil_moisture_pct": 101})

    def test_rejects_invalid_station_id(self) -> None:
        with self.assertRaisesRegex(InputValidationError, "station_id"):
            Observation.from_mapping({**VALID, "station_id": "station/one"})

    def test_rejects_integer_too_large_to_convert_to_float(self) -> None:
        with self.assertRaisesRegex(InputValidationError, "finite"):
            Observation.from_mapping({**VALID, "rainfall_24h_mm": 10**10000})

    def test_direct_model_construction_is_also_validated(self) -> None:
        from datetime import datetime
        with self.assertRaisesRegex(InputValidationError, "latitude"):
            Observation("HILL-001", datetime.fromisoformat("2026-12-22T12:00:00+00:00"), 100, 0)


if __name__ == "__main__":
    unittest.main()
