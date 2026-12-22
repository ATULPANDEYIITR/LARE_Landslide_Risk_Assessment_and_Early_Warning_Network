"""Command-line entry point for LARE."""

from __future__ import annotations

import argparse
import json
import os
import sys
from collections.abc import Sequence
from pathlib import Path

from .models import InputValidationError
from .risk import LandslideRiskEngine
from .server import serve


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="lare", description="LARE landslide-risk screening tools")
    commands = parser.add_subparsers(dest="command", required=True)
    assess = commands.add_parser("assess", help="assess one JSON observation")
    assess.add_argument("input", help="JSON file path, or '-' to read standard input")
    run_server = commands.add_parser("serve", help="start the local JSON HTTP API")
    run_server.add_argument("--host", default=os.getenv("LARE_HOST", "127.0.0.1"))
    try:
        default_port = int(os.getenv("LARE_PORT", "8080"))
    except ValueError:
        default_port = 8080
    run_server.add_argument("--port", type=int, default=default_port)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    if args.command == "assess":
        try:
            raw = sys.stdin.read() if args.input == "-" else Path(args.input).read_text(encoding="utf-8")
            payload = json.loads(raw, parse_constant=lambda value: (_ for _ in ()).throw(ValueError(f"invalid JSON constant: {value}")))
            result = LandslideRiskEngine().assess(payload).to_dict()
        except (OSError, UnicodeDecodeError, json.JSONDecodeError, ValueError, InputValidationError) as exc:
            print(f"lare: {exc}", file=sys.stderr)
            return 2
        print(json.dumps(result, indent=2, allow_nan=False))
        return 0
    if args.command == "serve":
        try:
            serve(args.host, args.port)
        except (OSError, ValueError) as exc:
            print(f"lare: {exc}", file=sys.stderr)
            return 2
        return 0
    return 2
