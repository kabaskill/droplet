"""Resume provider windows, isolating failures and committing checkpoints with observations."""

import json
import logging
from collections import Counter, defaultdict
from datetime import UTC, datetime, timedelta
from uuid import uuid4
from zipfile import BadZipFile

import httpx
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from backend.models.database import session_scope
from backend.platform.adapters import ADAPTERS, DAY, HOUR, ProviderClient
from backend.platform.storage import record_window, store_catalog, store_samples

logger = logging.getLogger("droplet.ingestion")


def chunks(start, end, size):
    while start < end:
        boundary = min(end, start + size)
        yield start, boundary
        start = boundary


def expected_count(adapter, dataset, station, start, end):
    if adapter.id == "pegelonline":
        series = station.metadata["series"][dataset[-1].upper()]
        minutes = series.get("equidistance")
        if isinstance(minutes, (int, float)) and minutes > 0:
            return int((end - start) / timedelta(minutes=minutes))
    return int((end - start) / HOUR)


def pending_windows(session, source, *, backfill=False):
    # Recent syncs only need failed recent work. Never materialize the millions
    # of completed national backfill windows in the job's Python heap.
    rows = session.execute(text("""
        SELECT w.station_id,w.dataset,min(w.start_at) start_at,max(w.end_at) end_at,
               'failed' status,false backfill
        FROM synchronization_windows w JOIN monitoring_stations s ON s.id=w.station_id
        WHERE s.source_id=:source AND w.status='failed' AND NOT w.backfill
        GROUP BY w.station_id,w.dataset
    """), {"source": source}).mappings()
    result = defaultdict(list)
    for row in rows:
        result[row["station_id"], row["dataset"]].append(row)
    if backfill:
        # PostgreSQL merges adjacent completed ranges before returning them.
        # A resumed backfill still skips committed work without loading one row
        # per station per historical hour/day into Python.
        finished = session.execute(text("""
            SELECT station_id,dataset,lower(span) start_at,upper(span) end_at,
                   'observed' status,true backfill
            FROM (
                SELECT w.station_id,w.dataset,
                       range_agg(tstzrange(w.start_at,w.end_at,'[)')) spans
                FROM synchronization_windows w JOIN monitoring_stations s ON s.id=w.station_id
                WHERE s.source_id=:source AND w.backfill
                  AND w.status IN ('observed','partial','no_data','unavailable')
                GROUP BY w.station_id,w.dataset
            ) completed CROSS JOIN LATERAL unnest(spans) span
        """), {"source": source}).mappings()
        for row in finished:
            result[row["station_id"], row["dataset"]].append(row)
    checkpoints = {
        (row.station_id, row.dataset): row.latest for row in session.execute(text("""
            SELECT w.station_id,w.dataset,max(w.end_at) latest
            FROM synchronization_windows w JOIN monitoring_stations s ON s.id=w.station_id
            WHERE s.source_id=:source AND
                (w.succeeded_at IS NOT NULL OR w.status IN ('no_data','unavailable'))
            GROUP BY w.station_id,w.dataset
        """), {"source": source})
    }
    return result, checkpoints


def plan(source, adapter, stations, pending, checkpoints, start, end, available, backfill):
    groups = defaultdict(list)
    for station in stations:
        station_id = f"{source}:{station.provider_id}"
        if not backfill and not station.active:
            continue
        for dataset in station.datasets:
            key = station_id, dataset
            previous = pending.get(key, [])
            lower = start
            if not backfill:
                if checkpoint := checkpoints.get(key):
                    lower = min(end - adapter.overlap, checkpoint - adapter.overlap)
                for row in previous:
                    if row["status"] == "failed" and not row["backfill"]:
                        lower = min(lower, row["start_at"])
            if lower < available:
                yield dataset, [station], lower, min(end, available), False
            # Align grouped UBA request bounds so every day's content is fetched once.
            chunk_start = lower if backfill else max(lower, available)
            if adapter.grouped and not backfill:
                # All stations share calendar-day requests, even when their
                # checkpoints differ. Overlap is safe because writes are upserts.
                chunk_start = max(available, chunk_start.replace(hour=0, minute=0, second=0, microsecond=0))
            finished = [(row["start_at"], row["end_at"]) for row in previous
                        if row["backfill"] and row["status"] != "failed"]
            for left, right in chunks(chunk_start, end, adapter.batch_size):
                if right <= available:
                    continue
                left = max(left, available)
                if backfill and any(first <= left and last >= right for first, last in finished):
                    continue
                group = (dataset, left, right, None if adapter.grouped else station.provider_id)
                groups[group].append(station)
    ordered = sorted(groups.items(), key=lambda item: (item[0][2], item[0][0], item[0][1], item[0][3] or ''),
                     reverse=not backfill)
    for (dataset, left, right, _), group in ordered:
        yield dataset, group, left, right, True


def run_source(source, *, years=None, until=None):
    adapter = ADAPTERS[source]()
    now = datetime.now(UTC)
    # An incremental check can accept already-published records in the latest
    # completed hour. Overlapping windows collect later publications and revisions.
    cutoff = now - adapter.publication_delay if years else now
    end = min(until or now, cutoff).astimezone(UTC).replace(second=0, microsecond=0)
    if source != 'pegelonline':
        end = end.replace(minute=0)
    span = timedelta(days=365 * years) if years else adapter.overlap
    backfill = years is not None
    mode = "backfill" if backfill else "sync"
    run_id = uuid4()
    # Hold a session-level lock on a dedicated connection. Work commits use
    # separate connections, so checkpoint commits cannot release the run lock.
    from backend.models.database import engine

    with engine.connect() as lock:
        if not lock.scalar(text("SELECT pg_try_advisory_lock(hashtextextended(:name,0))"),
                           {"name": "droplet.sync:" + source}):
            return {"source": source, "status": "already_running"}
        lock.commit()
        try:
            with session_scope() as session:
                if backfill and until is None:
                    prior = session.execute(text("""
                        SELECT start_at,end_at FROM source_runs
                        WHERE source_id=:source AND mode='backfill' AND status IN ('running','failed','partial','interrupted')
                          AND end_at-start_at=:span ORDER BY started_at DESC LIMIT 1
                    """), {"source": source, "span": span}).first()
                    if prior:
                        end = prior.end_at
                start = end - span
                session.execute(text("""
                    UPDATE source_runs SET status='interrupted',finished_at=now()
                    WHERE source_id=:source AND status='running'
                """), {"source": source})
                session.execute(text("""
                    INSERT INTO source_runs(id,source_id,mode,start_at,end_at,status)
                    VALUES(:id,:source,:mode,:start,:end,'running')
                """), dict(id=run_id, source=source, mode=mode, start=start, end=end))
            counts = Counter()
            try:
                with httpx.Client(timeout=httpx.Timeout(45, connect=10), follow_redirects=True,
                                  headers={"User-Agent": "Droplet environmental ingestion"}) as http:
                    ingest(source, adapter, ProviderClient(http), start, end, now, backfill, counts)
            except (httpx.HTTPError, ValueError, TypeError, KeyError, OSError, SQLAlchemyError) as exc:
                logger.error("source_run_failed source=%s run_id=%s error=%s", source, run_id, exc)
                counts["failed"] += 1
            has_committed = counts["observed"] or counts["partial"]
            if counts["failed"]:
                status = "partial" if has_committed else "failed"
            elif counts["rows"] or not counts:
                status = "succeeded"
            else:
                status = "no_data"
            with session_scope() as session:
                session.execute(text("""
                    UPDATE source_runs SET status=:status,finished_at=now(),summary=CAST(:summary AS jsonb) WHERE id=:id
                """), dict(id=run_id, status=status, summary=json.dumps(counts)))
            logger.info("source_run_finished source=%s run_id=%s status=%s counts=%s", source, run_id, status, dict(counts))
            return {"source": source, "status": status, **counts}
        finally:
            lock.execute(text("SELECT pg_advisory_unlock(hashtextextended(:name,0))"),
                         {"name": "droplet.sync:" + source})


def ingest(source, adapter, client, start, end, now, backfill, counts):
    stations = list(adapter.stations(client, now))
    if not stations:
        raise ValueError("empty_station_catalogue")
    available = (now - adapter.lookback).replace(minute=0, second=0, microsecond=0) + HOUR
    # PEGELONLINE rejects a start outside the retention limit as time elapses
    # during a national import. Leave a buffer and record that gap explicitly.
    if source == "pegelonline":
        available += HOUR
    available = min(end, available)
    with session_scope() as session:
        store_catalog(session, source, stations, now)
        pending, checkpoints = pending_windows(session, source, backfill=backfill)
    for dataset, group, left, right, fetch in plan(
        source, adapter, stations, pending, checkpoints, start, end, available, backfill
    ):
        batch, error = None, None
        rate_limited = False
        if fetch:
            try:
                batch = adapter.fetch(client, dataset, group, left, right)
            except (httpx.HTTPError, ValueError, TypeError, KeyError, OSError, BadZipFile) as exc:
                error = f"{type(exc).__name__}: {exc}"[:400]
                rate_limited = isinstance(exc, httpx.HTTPStatusError) and exc.response.status_code == 429
                logger.warning("provider_window_failed source=%s dataset=%s start=%s end=%s error=%s",
                               source, dataset, left, right, error)
        for item in group:
            station = f"{source}:{item.provider_id}"
            if not fetch and any(row["start_at"] == left and row["end_at"] == right
                                 for row in pending.get((station, dataset), [])):
                continue
            status, count, detail = "unavailable", 0, "outside_provider_window"
            try:
                with session_scope() as session:
                    if error:
                        status, detail = "failed", error
                    if batch is not None:
                        points = batch.samples.get(item.provider_id, [])
                        count, duplicates = store_samples(session, station, dataset, points)
                        stamps = len({sample.end for sample in points if sample.value is not None})
                        expected = expected_count(adapter, dataset, item, left, right)
                        status = ("no_data" if not count else "partial" if batch.rejected or duplicates
                                  or stamps < expected else "observed")
                        detail = {"no_data": "no_valid_source_records", "partial": "incomplete_or_rejected_records"}.get(status)
                    record_window(session, station, dataset, left, right, status, count, detail, backfill=backfill)
            except SQLAlchemyError:
                logger.exception("station_write_failed source=%s station=%s dataset=%s", source, station, dataset)
                status, count = "failed", 0
                with session_scope() as session:
                    record_window(session, station, dataset, left, right, status, detail="database_write_failed",
                                  backfill=backfill)
            counts[status] += 1
            counts["rows"] += count
        if rate_limited:
            counts["rate_limited"] += 1
            break
