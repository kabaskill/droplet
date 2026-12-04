#!/usr/bin/env python3
"""Render production timers, including schedule overrides from an environment file."""
import argparse
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from dotenv import load_dotenv
from backend.schedules import DEFAULT_SCHEDULES, calendar


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--env-file', type=Path)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    if args.env_file:
        load_dotenv(args.env_file, override=True)
    calendars = {source: calendar(source) for source in DEFAULT_SCHEDULES}
    args.output.mkdir(parents=True, exist_ok=True)
    for source in DEFAULT_SCHEDULES:
        (args.output / f'droplet-sync-{source}.timer').write_text(
            f'[Unit]\nDescription=Droplet scheduled {source} ingestion\n\n'
            f'[Timer]\nOnCalendar={calendars[source]}\nPersistent=true\n'
            f'RandomizedDelaySec=30\nUnit=droplet-sync@{source}.service\n\n'
            '[Install]\nWantedBy=timers.target\n'
        )


if __name__ == '__main__':
    main()
