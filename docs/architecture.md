# Architecture

## Request flow

1. A JSON observation enters through the CLI or POST /v1/assess.
2. Observation.from_mapping rejects unknown keys, missing metadata, malformed identifiers, timestamps without a timezone, non-finite values, and measurements outside documented ranges.
3. LandslideRiskEngine maps available measurement values to factor scores using configured lower/upper bounds.
4. Available factor weights are normalized for the score. If available weight coverage is below the configured minimum, the engine returns INSUFFICIENT_DATA and a null score.
5. The assessment is serialized as JSON with its factor scores, missing fields, coverage, level, and model version.

## Runtime boundaries

The runtime is standard-library-only. The HTTP layer is a threaded http.server implementation for local evaluation, not a hardened internet-facing application server. It does not persist observations or expose any sensor-ingestion/background polling process.

## Extension points

- Supply a RiskModelConfig to LandslideRiskEngine for locally reviewed factors, weights, and normalization ranges.
- Add sensor adapters only with explicit source authentication, freshness checks, calibration metadata, retries, and data-quality records.
- Add geospatial or ML components only after acquiring licensed, representative data and establishing an independent validation protocol.
