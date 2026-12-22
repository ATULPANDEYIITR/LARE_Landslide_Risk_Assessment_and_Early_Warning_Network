"""Transparent heuristic landslide-risk screening model."""

from __future__ import annotations

import math
from collections.abc import Mapping
from dataclasses import dataclass, field
from types import MappingProxyType

from . import MODEL_VERSION
from .models import Assessment, InputValidationError, Observation

_DEFAULT_WEIGHTS = {
    "rainfall_1h_mm": 0.15,
    "rainfall_24h_mm": 0.20,
    "rainfall_72h_mm": 0.15,
    "soil_moisture_pct": 0.15,
    "slope_degrees": 0.10,
    "susceptibility_index": 0.15,
    "displacement_mm_24h": 0.10,
}
_DEFAULT_LOWER = {
    "rainfall_1h_mm": 0.0,
    "rainfall_24h_mm": 0.0,
    "rainfall_72h_mm": 0.0,
    "soil_moisture_pct": 30.0,
    "slope_degrees": 10.0,
    "susceptibility_index": 0.0,
    "displacement_mm_24h": 0.0,
}
_FACTOR_UNITS = {
    "rainfall_1h_mm": "mm",
    "rainfall_24h_mm": "mm",
    "rainfall_72h_mm": "mm",
    "soil_moisture_pct": "%",
    "slope_degrees": "degrees",
    "susceptibility_index": "index",
    "displacement_mm_24h": "mm",
}
_DEFAULT_UPPER = {
    "rainfall_1h_mm": 40.0,
    "rainfall_24h_mm": 120.0,
    "rainfall_72h_mm": 250.0,
    "soil_moisture_pct": 95.0,
    "slope_degrees": 60.0,
    "susceptibility_index": 1.0,
    "displacement_mm_24h": 10.0,
}


@dataclass(frozen=True, slots=True)
class RiskModelConfig:
    """Factor weights and illustrative normalization ranges."""

    weights: Mapping[str, float] = field(default_factory=lambda: dict(_DEFAULT_WEIGHTS))
    lower_bounds: Mapping[str, float] = field(default_factory=lambda: dict(_DEFAULT_LOWER))
    upper_bounds: Mapping[str, float] = field(default_factory=lambda: dict(_DEFAULT_UPPER))
    minimum_coverage: float = 0.60
    watch_threshold: float = 25.0
    warning_threshold: float = 50.0
    very_high_threshold: float = 75.0

    def __post_init__(self) -> None:
        expected = set(_DEFAULT_WEIGHTS)
        if set(self.weights) != expected or set(self.lower_bounds) != expected or set(self.upper_bounds) != expected:
            raise ValueError("weights and bounds must define exactly the supported measurement factors")
        normalized_weights: dict[str, float] = {}
        normalized_lower: dict[str, float] = {}
        normalized_upper: dict[str, float] = {}
        for name, weight in self.weights.items():
            if isinstance(weight, bool) or not isinstance(weight, (int, float)):
                raise TypeError(f"weight for {name} must be a finite positive number")
            raw_lower, raw_upper = self.lower_bounds[name], self.upper_bounds[name]
            if isinstance(raw_lower, bool) or isinstance(raw_upper, bool) or not isinstance(raw_lower, (int, float)) or not isinstance(raw_upper, (int, float)):
                raise TypeError(f"bounds for {name} must be finite numbers")
            try:
                weight_value = float(weight)
                lower = float(raw_lower)
                upper = float(raw_upper)
            except (TypeError, ValueError, OverflowError) as exc:
                raise ValueError(f"weight and bounds for {name} must be numeric") from exc
            if not math.isfinite(weight_value) or weight_value <= 0:
                raise ValueError(f"weight for {name} must be a finite positive number")
            if not math.isfinite(lower) or not math.isfinite(upper) or upper <= lower:
                raise ValueError(f"upper bound for {name} must be greater than its lower bound")
            normalized_weights[name] = weight_value
            normalized_lower[name] = lower
            normalized_upper[name] = upper
        if not math.isclose(sum(normalized_weights.values()), 1.0, rel_tol=0.0, abs_tol=1e-9):
            raise ValueError("factor weights must sum to 1.0")
        object.__setattr__(self, "weights", MappingProxyType(normalized_weights))
        object.__setattr__(self, "lower_bounds", MappingProxyType(normalized_lower))
        object.__setattr__(self, "upper_bounds", MappingProxyType(normalized_upper))
        raw_thresholds = (self.watch_threshold, self.warning_threshold, self.very_high_threshold)
        if isinstance(self.minimum_coverage, bool) or any(isinstance(item, bool) for item in raw_thresholds):
            raise ValueError("coverage and risk thresholds must be numeric")
        try:
            coverage = float(self.minimum_coverage)
            thresholds = tuple(float(item) for item in raw_thresholds)
        except (TypeError, ValueError, OverflowError) as exc:
            raise ValueError("coverage and risk thresholds must be numeric") from exc
        if not math.isfinite(coverage) or not 0.0 < coverage <= 1.0:
            raise ValueError("minimum_coverage must be greater than 0 and at most 1")
        if not all(math.isfinite(item) for item in thresholds) or not (
            0.0 < thresholds[0] < thresholds[1] < thresholds[2] <= 100.0
        ):
            raise ValueError("risk thresholds must be increasing values between 0 and 100")
        object.__setattr__(self, "minimum_coverage", coverage)
        object.__setattr__(self, "watch_threshold", thresholds[0])
        object.__setattr__(self, "warning_threshold", thresholds[1])
        object.__setattr__(self, "very_high_threshold", thresholds[2])


DEFAULT_CONFIG = RiskModelConfig()


class LandslideRiskEngine:
    """Calculate an explainable screening index from a validated observation."""

    def __init__(self, config: RiskModelConfig = DEFAULT_CONFIG) -> None:
        self.config = config

    def assess(self, observation: Observation | Mapping[str, object]) -> Assessment:
        if isinstance(observation, Mapping):
            observation = Observation.from_mapping(observation)
        if not isinstance(observation, Observation):
            raise InputValidationError("assess expects an Observation or mapping")

        values = observation.measurement_values()
        present = {name: value for name, value in values.items() if value is not None}
        present_weight = sum(self.config.weights[name] for name in present)
        total_weight = sum(self.config.weights.values())
        coverage = present_weight / total_weight
        missing = tuple(name for name in self.config.weights if name not in present)

        factor_scores: dict[str, float] = {}
        factor_values: dict[str, float] = {}
        for name, value in present.items():
            assert value is not None
            low, high = self.config.lower_bounds[name], self.config.upper_bounds[name]
            factor_scores[name] = max(0.0, min(100.0, (value - low) / (high - low) * 100.0))
            factor_values[name] = value

        if coverage + 1e-12 < self.config.minimum_coverage:
            score = None
            level = "INSUFFICIENT_DATA"
        else:
            score = sum(factor_scores[name] * self.config.weights[name] for name in present) / present_weight
            if score < self.config.watch_threshold:
                level = "LOW"
            elif score < self.config.warning_threshold:
                level = "WATCH"
            elif score < self.config.very_high_threshold:
                level = "WARNING"
            else:
                level = "VERY_HIGH"

        return Assessment(
            station_id=observation.station_id,
            observed_at=observation.observed_at,
            score=score,
            level=level,
            coverage_percent=coverage * 100.0,
            factor_scores=factor_scores,
            factor_values=factor_values,
            factor_weights={name: self.config.weights[name] for name in factor_scores},
            factor_units={name: _FACTOR_UNITS[name] for name in factor_scores},
            missing_factors=missing,
            model_version=MODEL_VERSION,
        )
