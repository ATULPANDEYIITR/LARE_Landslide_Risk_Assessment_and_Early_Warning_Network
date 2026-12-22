"""Validated input and output models for LARE."""

from __future__ import annotations

import math
import re
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime, UTC
from typing import Any


class InputValidationError(ValueError):
    """Raised when an observation is malformed or outside accepted bounds."""


_STATION_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]{0,63}$")
_REQUIRED_FIELDS = frozenset({"station_id", "observed_at", "latitude", "longitude"})
_MEASUREMENT_LIMITS: dict[str, tuple[float, float]] = {
    "rainfall_1h_mm": (0.0, 1000.0),
    "rainfall_24h_mm": (0.0, 1000.0),
    "rainfall_72h_mm": (0.0, 1000.0),
    "soil_moisture_pct": (0.0, 100.0),
    "slope_degrees": (0.0, 90.0),
    "susceptibility_index": (0.0, 1.0),
    "displacement_mm_24h": (0.0, 1000.0),
}
_ALLOWED_FIELDS = _REQUIRED_FIELDS | frozenset(_MEASUREMENT_LIMITS)


def _number(name: str, value: Any, minimum: float, maximum: float) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise InputValidationError(f"{name} must be a number")
    try:
        parsed = float(value)
    except (OverflowError, ValueError) as exc:
        raise InputValidationError(f"{name} must be a finite number") from exc
    if not math.isfinite(parsed):
        raise InputValidationError(f"{name} must be finite")
    if not minimum <= parsed <= maximum:
        raise InputValidationError(f"{name} must be between {minimum:g} and {maximum:g}")
    return parsed


def _parse_timestamp(value: Any) -> datetime:
    if not isinstance(value, str) or not value.strip():
        raise InputValidationError("observed_at must be an ISO-8601 timestamp with timezone")
    normalized = value.strip()
    if normalized.endswith(("Z", "z")):
        normalized = normalized[:-1] + "+00:00"
    try:
        parsed = datetime.fromisoformat(normalized)
    except ValueError as exc:
        raise InputValidationError("observed_at must be a valid ISO-8601 timestamp") from exc
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise InputValidationError("observed_at must include an explicit timezone offset")
    return parsed.astimezone(UTC)


@dataclass(frozen=True, slots=True)
class Observation:
    """A timestamped measurement set from one monitoring station."""

    station_id: str
    observed_at: datetime
    latitude: float
    longitude: float
    rainfall_1h_mm: float | None = None
    rainfall_24h_mm: float | None = None
    rainfall_72h_mm: float | None = None
    soil_moisture_pct: float | None = None
    slope_degrees: float | None = None
    susceptibility_index: float | None = None
    displacement_mm_24h: float | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.station_id, str) or not _STATION_ID.fullmatch(self.station_id):
            raise InputValidationError(
                "station_id must be 1-64 characters using letters, digits, dot, underscore, colon, or hyphen"
            )
        if not isinstance(self.observed_at, datetime) or self.observed_at.tzinfo is None or self.observed_at.utcoffset() is None:
            raise InputValidationError("observed_at must be a datetime with an explicit timezone")
        object.__setattr__(self, "observed_at", self.observed_at.astimezone(timezone.utc))
        object.__setattr__(self, "latitude", _number("latitude", self.latitude, -90.0, 90.0))
        object.__setattr__(self, "longitude", _number("longitude", self.longitude, -180.0, 180.0))
        for name, (minimum, maximum) in _MEASUREMENT_LIMITS.items():
            value = getattr(self, name)
            if value is not None:
                object.__setattr__(self, name, _number(name, value, minimum, maximum))

    @classmethod
    def from_mapping(cls, data: Mapping[str, Any]) -> Observation:
        if not isinstance(data, Mapping):
            raise InputValidationError("observation must be a JSON object")
        unknown = set(data) - _ALLOWED_FIELDS
        if unknown:
            names = ", ".join(sorted(str(item) for item in unknown))
            raise InputValidationError(f"unknown field(s): {names}")
        missing = _REQUIRED_FIELDS - set(data)
        if missing:
            names = ", ".join(sorted(missing))
            raise InputValidationError(f"missing required field(s): {names}")

        station_id = data["station_id"]
        if not isinstance(station_id, str) or not _STATION_ID.fullmatch(station_id):
            raise InputValidationError(
                "station_id must be 1-64 characters using letters, digits, dot, underscore, colon, or hyphen"
            )

        values: dict[str, Any] = {
            "station_id": station_id,
            "observed_at": _parse_timestamp(data["observed_at"]),
            "latitude": _number("latitude", data["latitude"], -90.0, 90.0),
            "longitude": _number("longitude", data["longitude"], -180.0, 180.0),
        }
        for name, (minimum, maximum) in _MEASUREMENT_LIMITS.items():
            raw = data.get(name)
            values[name] = None if raw is None else _number(name, raw, minimum, maximum)
        return cls(**values)

    def measurement_values(self) -> dict[str, float | None]:
        return {name: getattr(self, name) for name in _MEASUREMENT_LIMITS}


@dataclass(frozen=True, slots=True)
class Assessment:
    """Explainable result for one observation."""

    station_id: str
    observed_at: datetime
    score: float | None
    level: str
    coverage_percent: float
    factor_scores: dict[str, float]
    factor_values: dict[str, float]
    factor_weights: dict[str, float]
    factor_units: dict[str, str]
    missing_factors: tuple[str, ...]
    model_version: str

    def to_dict(self) -> dict[str, Any]:
        factors = {
            name: {
                "value": self.factor_values[name],
                "unit": self.factor_units[name],
                "weight": self.factor_weights[name],
                "score": self.factor_scores[name],
            }
            for name in self.factor_scores
        }
        return {
            "station_id": self.station_id,
            "observed_at": self.observed_at.isoformat().replace("+00:00", "Z"),
            "score": None if self.score is None else round(self.score, 2),
            "level": self.level,
            "coverage_percent": round(self.coverage_percent, 2),
            "factors": factors,
            "missing_factors": list(self.missing_factors),
            "model_version": self.model_version,
            "interpretation": "heuristic screening index; not a calibrated probability or official warning",
        }
