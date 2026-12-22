from __future__ import annotations

import unittest

from lare.models import InputValidationError
from lare.risk import DEFAULT_CONFIG, LandslideRiskEngine, RiskModelConfig


BASE = {
    "station_id": "HILL-001",
    "observed_at": "2026-12-22T12:00:00Z",
    "latitude": 27.98,
    "longitude": 86.92,
}


class RiskEngineTests(unittest.TestCase):
    def setUp(self) -> None:
        self.engine = LandslideRiskEngine()

    def test_complete_low_input_scores_zero(self) -> None:
        data = {
            **BASE,
            "rainfall_1h_mm": 0,
            "rainfall_24h_mm": 0,
            "rainfall_72h_mm": 0,
            "soil_moisture_pct": 30,
            "slope_degrees": 10,
            "susceptibility_index": 0,
            "displacement_mm_24h": 0,
        }
        result = self.engine.assess(data)
        self.assertEqual(result.level, "LOW")
        self.assertEqual(result.score, 0.0)
        self.assertEqual(result.coverage_percent, 100.0)

    def test_complete_upper_bound_input_scores_very_high(self) -> None:
        data = {
            **BASE,
            "rainfall_1h_mm": 40,
            "rainfall_24h_mm": 120,
            "rainfall_72h_mm": 250,
            "soil_moisture_pct": 95,
            "slope_degrees": 60,
            "susceptibility_index": 1,
            "displacement_mm_24h": 10,
        }
        result = self.engine.assess(data)
        self.assertEqual(result.level, "VERY_HIGH")
        self.assertEqual(result.score, 100.0)

    def test_insufficient_coverage_has_no_numeric_score(self) -> None:
        result = self.engine.assess({**BASE, "rainfall_1h_mm": 10, "rainfall_24h_mm": 20})
        self.assertEqual(result.level, "INSUFFICIENT_DATA")
        self.assertIsNone(result.score)

    def test_exact_coverage_threshold_is_scored(self) -> None:
        data = {
            **BASE,
            "rainfall_24h_mm": 50,
            "soil_moisture_pct": 50,
            "slope_degrees": 25,
            "susceptibility_index": 0.5,
        }
        result = self.engine.assess(data)
        self.assertEqual(result.coverage_percent, 60.0)
        self.assertIsNotNone(result.score)

    def test_missing_factors_are_reported(self) -> None:
        result = self.engine.assess({**BASE, "rainfall_24h_mm": 50, "soil_moisture_pct": 50, "slope_degrees": 25, "susceptibility_index": 0.5})
        self.assertIn("rainfall_1h_mm", result.missing_factors)
        payload = result.to_dict()
        self.assertIn("factors", payload)
        self.assertEqual(payload["model_version"], "heuristic-0.1.0")

    def test_accepts_validated_observation_instance(self) -> None:
        from lare.models import Observation
        observation = Observation.from_mapping({**BASE, "rainfall_24h_mm": 50, "soil_moisture_pct": 50, "slope_degrees": 25, "susceptibility_index": 0.5})
        self.assertEqual(self.engine.assess(observation).station_id, "HILL-001")

    def test_rejects_wrong_assessment_input_type(self) -> None:
        with self.assertRaises(InputValidationError):
            self.engine.assess("not-an-observation")  # type: ignore[arg-type]

    def test_config_rejects_weights_that_do_not_sum_to_one(self) -> None:
        weights = dict(DEFAULT_CONFIG.weights)
        weights["rainfall_1h_mm"] = 0.5
        with self.assertRaisesRegex(ValueError, "sum to 1.0"):
            RiskModelConfig(weights=weights)

    def test_config_rejects_invalid_threshold_order(self) -> None:
        with self.assertRaisesRegex(ValueError, "increasing"):
            RiskModelConfig(watch_threshold=70, warning_threshold=50)

    def test_config_copies_and_freezes_input_mappings(self) -> None:
        weights = dict(DEFAULT_CONFIG.weights)
        config = RiskModelConfig(weights=weights)
        weights["rainfall_1h_mm"] = 0.5
        self.assertEqual(config.weights["rainfall_1h_mm"], 0.15)
        with self.assertRaises(TypeError):
            config.weights["rainfall_1h_mm"] = 0.5  # type: ignore[index]


if __name__ == "__main__":
    unittest.main()
