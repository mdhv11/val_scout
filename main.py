from __future__ import annotations

import argparse
import logging
from pathlib import Path
from typing import Sequence

from valscout.config import DEFAULT_PROCESSED_DIR, DEFAULT_RAW_DIR


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="valscout", description="Local VAL Scout tools")
    commands = parser.add_subparsers(dest="command", required=True)

    ingest = commands.add_parser("ingest", help="normalize local GRID VALORANT files")
    ingest.add_argument("--raw", type=Path, default=DEFAULT_RAW_DIR)
    ingest.add_argument("--output", type=Path, default=DEFAULT_PROCESSED_DIR)
    ingest.add_argument("--series", nargs="+", help="ingest only these GRID series IDs")
    ingest.add_argument("--workers", type=int, default=1, help="parallel normalization processes")

    audit = commands.add_parser("audit", help="report weapon observation coverage per ingested series")
    audit.add_argument("--processed", type=Path, default=DEFAULT_PROCESSED_DIR)

    serve = commands.add_parser("serve", help="run the local analytics API")
    serve.add_argument("--host", default="127.0.0.1")
    serve.add_argument("--port", type=int, default=8000)
    serve.add_argument("--reload", action="store_true")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")

    if args.command == "ingest":
        from valscout.ingest.pipeline import ingest_dataset

        ingest_dataset(args.raw, args.output, series_ids=args.series, workers=args.workers)
        return 0

    if args.command == "audit":
        import json

        from valscout.analytics.coverage import weapon_coverage
        from valscout.api.database import connect_store

        print(json.dumps(weapon_coverage(connect_store(args.processed)), indent=2, default=str))
        return 0

    if args.command == "serve":
        import uvicorn

        uvicorn.run("valscout.api.app:app", host=args.host, port=args.port, reload=args.reload)
        return 0

    parser.error(f"unknown command: {args.command}")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
