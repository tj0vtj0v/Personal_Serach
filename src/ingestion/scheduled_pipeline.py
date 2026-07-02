#!/usr/bin/env python3
"""Run the ingestion and indexing pipeline on a fixed schedule."""

import os
import sys
import time
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from ingestion.run_pipeline import main as run_pipeline

DEFAULT_INTERVAL_SECONDS = 24 * 60 * 60
DEFAULT_RETRY_SECONDS = 5 * 60
DEFAULT_TIMEZONE = "Europe/Berlin"


def _read_positive_int(name: str, default: int) -> int:
    raw_value = os.environ.get(name)
    if raw_value is None:
        return default

    try:
        value = int(raw_value)
    except ValueError:
        print(f"Invalid {name}={raw_value!r}; using {default}", flush=True)
        return default

    if value <= 0:
        print(f"Invalid {name}={raw_value!r}; using {default}", flush=True)
        return default

    return value


def _run_once() -> bool:
    try:
        run_pipeline()
        return True
    except SystemExit as exc:
        code = exc.code if isinstance(exc.code, int) else 1
        return code == 0
    except Exception as exc:
        print(f"Scheduled indexing run failed: {exc}", flush=True)
        return False


def main() -> None:
    interval_seconds = _read_positive_int(
        "INDEXING_INTERVAL_SECONDS",
        DEFAULT_INTERVAL_SECONDS,
    )
    retry_seconds = _read_positive_int(
        "INDEXING_RETRY_SECONDS",
        DEFAULT_RETRY_SECONDS,
    )

    print(
        f"Scheduled indexing enabled: interval={interval_seconds}s retry={retry_seconds}s",
        flush=True,
    )
    timezone = ZoneInfo(os.environ.get("TZ", DEFAULT_TIMEZONE))

    while True:
        succeeded = _run_once()
        sleep_seconds = interval_seconds if succeeded else retry_seconds
        next_run = datetime.now(timezone) + timedelta(seconds=sleep_seconds)
        print(
            f"Next indexing run at {next_run.isoformat(timespec='seconds')} "
            f"({timezone.key})",
            flush=True,
        )
        time.sleep(sleep_seconds)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        sys.exit(0)
