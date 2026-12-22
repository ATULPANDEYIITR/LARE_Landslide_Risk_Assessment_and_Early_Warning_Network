# LARE: Landslide Risk Assessment and Early-Warning Network

LARE is a small, transparent landslide-risk screening service. It accepts station observations, validates measurements, calculates an explainable heuristic index, and exposes the result through a JSON command-line interface and a local HTTP API.

> **Safety notice:** LARE is a software demonstration and decision-support prototype. Its default weights and thresholds are illustrative, not calibrated to any location, geology, rainfall regime, or sensor network. It is not a validated forecasting model, an official warning service, or an evacuation authority. Do not use its output to issue public alerts or make life-safety decisions. Operational use requires qualified local geotechnical review, representative historical data, field validation, documented threshold approval, monitoring, and integration with the responsible authorities.

## Features

- Strict validation for station identifiers, timezone-aware timestamps, coordinates, and measurement ranges.
- Explainable 0–100 heuristic risk index with per-factor scores and configurable model parameters.
- Explicit INSUFFICIENT_DATA outcome when the weighted input coverage is below the configured minimum.
- JSON CLI for repeatable single-observation assessments.
- Threaded HTTP API with /healthz and POST /v1/assess, bounded request bodies, safe error responses, and no external runtime dependencies.
- Unit and HTTP integration tests, GitHub Actions CI, and a non-root Docker image.

## Requirements

- Python 3.11 or newer.
- No third-party runtime dependencies.
- Docker is optional for container use.

## Quick start

Create and activate a virtual environment:

    python -m venv .venv

On Windows PowerShell:

    .\.venv\Scripts\Activate.ps1

On macOS or Linux:

    source .venv/bin/activate

Install the package:

    python -m pip install --upgrade pip
    python -m pip install -e .

Run the tests:

    python -m unittest discover -s tests -v

## Assess one observation

Create a file named observation.json with this content:

    {
      "station_id": "HILL-001",
      "observed_at": "2026-12-22T12:00:00Z",
      "latitude": 27.98,
      "longitude": 86.92,
      "rainfall_1h_mm": 18.0,
      "rainfall_24h_mm": 72.0,
      "rainfall_72h_mm": 140.0,
      "soil_moisture_pct": 68.0,
      "slope_degrees": 32.0,
      "susceptibility_index": 0.65,
      "displacement_mm_24h": 1.5
    }

Run the assessment:

    lare assess observation.json

Or pipe JSON through standard input:

    cat observation.json | lare assess -

The command prints a JSON assessment. Invalid input returns a non-zero exit code and a concise error message on standard error.

## HTTP API

Start the local service:

    lare serve --host 127.0.0.1 --port 8080

PowerShell example:

    $body = Get-Content .\observation.json -Raw
    Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8080/v1/assess -ContentType 'application/json' -Body $body

Health check:

    curl http://127.0.0.1:8080/healthz

| Method | Path | Purpose |
|---|---|---|
| GET | /healthz | Process health and model version. |
| POST | /v1/assess | Validate one observation and return its screening assessment. |

The assessment endpoint requires Content-Type: application/json and a JSON object. The default maximum request body is 64 KiB. Unknown fields, malformed JSON, non-finite numbers, and out-of-range measurements are rejected.

## Input schema

Required fields: station_id, observed_at, latitude, and longitude.

Optional measurements (at least 60% of configured factor weight must be present to produce a score):

| Field | Unit | Accepted range |
|---|---:|---:|
| rainfall_1h_mm | mm | 0–1,000 |
| rainfall_24h_mm | mm | 0–1,000 |
| rainfall_72h_mm | mm | 0–1,000 |
| soil_moisture_pct | % | 0–100 |
| slope_degrees | degrees | 0–90 |
| susceptibility_index | index | 0–1 |
| displacement_mm_24h | mm | 0–1,000 |

Timestamps must be ISO-8601 strings with an explicit UTC offset, such as 2026-12-22T12:00:00Z or 2026-12-22T17:30:00+05:30.

## Model interpretation

LARE maps each available measurement to a 0–100 factor score using the illustrative lower and upper bounds in src/lare/risk.py. It combines these using configured weights and renormalizes over the available measurements. The default bands are:

| Index | Internal band |
|---:|---|
| 0–24.99 | LOW |
| 25–49.99 | WATCH |
| 50–74.99 | WARNING |
| 75–100 | VERY_HIGH |

These are internal software labels, not government alert levels or calibrated probabilities. INSUFFICIENT_DATA is returned instead of a numeric index when observed input coverage is below 60% of the configured total factor weight. The output includes factor-level contributions and model version to support review.

For local use, construct RiskModelConfig and pass it to LandslideRiskEngine. The default model is intentionally explicit and inspectable; it should be replaced with locally approved values before any field evaluation.

## Configuration

Copy .env.example to .env for local reference. The application reads the following process environment variables:

| Variable | Default | Description |
|---|---|---|
| LARE_HOST | 127.0.0.1 | Bind address. Keep loopback for local use. |
| LARE_PORT | 8080 | HTTP port. |
| LARE_MAX_REQUEST_BYTES | 65536 | Maximum accepted HTTP request body (1 KiB–1 MiB). |

CLI flags --host and --port override environment values. The .env file is not loaded automatically; export variables in the shell or configure them in the deployment environment.

## Architecture

- src/lare/models.py: validated observation and result data structures.
- src/lare/risk.py: model configuration, factor normalization, coverage calculation, and risk banding.
- src/lare/server.py: bounded, threaded standard-library HTTP server.
- src/lare/cli.py: command-line interface.
- tests/: input validation, scoring, CLI, and HTTP integration tests.

## Docker

Build and run locally:

    docker build -t lare:local .
    docker run --rm -p 8080:8080 lare:local

The container runs as a non-root user and binds to 0.0.0.0 inside the container. Do not publish it directly to the internet. Add an authenticated reverse proxy, TLS, network restrictions, operational monitoring, and locally approved model configuration before any shared deployment.

## Security and operational limits

- The default HTTP server has no authentication, TLS, persistence, rate limiting, or multi-tenant access control. It is intended for loopback development and controlled private-network evaluation only.
- Do not send personal information or sensitive infrastructure details in station identifiers.
- Do not expose the service publicly without an authenticated, TLS-terminating gateway and appropriate access controls.
- No sensor ingestion, external data provider, geospatial layers, trained ML model, automated alert dispatch, or emergency notification integration is included.
- Validate sensor calibration, time synchronization, missing-data behavior, geographic coverage, false-alarm rates, missed-event rates, and local lead-time requirements before operational deployment.

## Troubleshooting

- lare: command not found: activate the virtual environment and rerun python -m pip install -e .; alternatively use python -m lare.
- INSUFFICIENT_DATA: provide measurements whose configured weights total at least the model's minimum coverage.
- Invalid timestamp: include an explicit timezone offset in ISO-8601 format.
- Address already in use: select another port with lare serve --port 8081.
- HTTP 413: reduce the JSON body size or adjust LARE_MAX_REQUEST_BYTES within the supported limit.

## Development

The project uses the Python standard library at runtime. Run all checks with:

    python -m compileall -q src tests main.py
    python -m unittest discover -s tests -v

See PLAN.md, PROGRESS.md, CHANGELOG.md, docs/architecture.md, and docs/model-card.md.
