"""Droplet operator commands. Apply Alembic before running any jobs."""

import argparse
import json
import logging
from datetime import datetime

from sqlalchemy import text



def main():
    # Load settings before importing the engine. Scheduled local jobs have no shell env.
    bootstrap = argparse.ArgumentParser(add_help=False)
    bootstrap.add_argument("--env-file")
    settings, _ = bootstrap.parse_known_args()
    if settings.env_file:
        from dotenv import load_dotenv
        load_dotenv(settings.env_file, override=True)
    from backend.models.database import session_scope
    from backend.platform.adapters import ADAPTERS
    from backend.platform.sync import run_source

    parser = argparse.ArgumentParser(description=__doc__, parents=[bootstrap])
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("backfill", "sync"):
        command = commands.add_parser(name)
        command.add_argument("--source", choices=[*ADAPTERS, "all"], required=True)
        if name == "backfill":
            command.add_argument("--years", type=int, choices=range(1, 6), default=1)
            command.add_argument("--end", type=datetime.fromisoformat,
                                 help="Explicit timezone-qualified end for a backfill")
    commands.add_parser("warm-cache")
    commands.add_parser("cache-status")
    status = commands.add_parser("status")
    status.add_argument("--source", choices=ADAPTERS)
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    if args.command in {"warm-cache", "cache-status"}:
        from backend.cache.popularity import warm_cache, warm_places
        if args.command == "warm-cache":
            result = warm_cache(session_scope)
        else:
            with session_scope() as session:
                places, missing = warm_places(session)
            result = dict(cities=[{k: p[k] for k in ("id", "name", "municipalityName", "ags", "visits")} for p in places], missing=missing)
            from backend.cache.environment import client
            from redis.exceptions import RedisError
            try:
                memory = client().info("memory")
                result["redis"] = {key: memory[key] for key in ("used_memory", "used_memory_dataset", "maxmemory")}
                result["redis"]["evicted_keys"] = client().info("stats")["evicted_keys"]
            except RedisError:
                result["redis"] = {"status": "unavailable"}
        print(json.dumps(result, indent=2, ensure_ascii=False))
        return int(result.get("status") == "unavailable" or bool(result.get("missing")))
    if args.command == "status":
        with session_scope() as session:
            rows = session.execute(text("""
                SELECT id,source_id,mode,status,start_at,end_at,started_at,finished_at,summary
                FROM source_runs WHERE (CAST(:source AS text) IS NULL OR source_id=:source)
                ORDER BY started_at DESC LIMIT 30
            """), {"source": args.source}).mappings()
            print(json.dumps([dict(row) for row in rows], indent=2, default=str))
        return
    until = getattr(args, "end", None)
    if until and (until.tzinfo is None or until.utcoffset() is None):
        parser.error("--end requires a UTC offset")
    sources = list(ADAPTERS) if args.source == "all" else [args.source]
    results = [run_source(source, years=getattr(args, "years", None), until=until) for source in sources]
    print(json.dumps(results, indent=2))
    return int(any(result["status"] in ("failed", "partial") for result in results))


if __name__ == "__main__":
    raise SystemExit(main())
