"""Versioned read-through cache. PostgreSQL owns invalidation; Redis is optional."""
import json
from math import ceil
import os
import time
from functools import lru_cache
from datetime import UTC, datetime, timedelta
from uuid import uuid4

from redis import Redis
from redis.exceptions import RedisError

from backend.repositories.environment import cache_generation
from backend.services.environment_contracts import API_VERSION, VIEW_VERSION, INTERPRETATION_VERSION, canonical, digest


@lru_cache(maxsize=4)
def _client(url):
    return Redis.from_url(url, socket_connect_timeout=0.2, socket_timeout=0.2, max_connections=32)


def client():
    return _client(os.getenv("REDIS_URL", "redis://localhost:6379/0"))


PUBLISH = """
if redis.call('GET',KEYS[1]) == ARGV[1] then
    redis.call('SETEX',KEYS[2],ARGV[2],ARGV[3])
    return 1
end
return 0
"""
RELEASE = """
if redis.call('GET',KEYS[1]) == ARGV[1] then return redis.call('DEL',KEYS[1]) end
return 0
"""


def cached_view(session, identity, loader, *, subject=None, now=None, redis=None,
                expires_at=None, refresh_ahead=timedelta(0), wait_seconds=3):
    now = now or datetime.now(UTC)
    started = time.monotonic()
    versions = [API_VERSION, VIEW_VERSION, INTERPRETATION_VERSION, cache_generation(session, identity)]
    scope = ["user", subject] if subject is not None else ["public"]
    key_versions = [*versions[:3], versions[-1][0]] if identity[0] == "city" else versions
    key = "droplet:environment:" + digest([key_versions, scope, identity])
    cache = redis if redis is not None else client()
    lock, token = key + ":building", uuid4().hex
    status, owner = "miss", False

    def read():
        try:
            envelope = json.loads(cache.get(key) or "null")
            if (isinstance(envelope, dict) and envelope.get("versions") == versions
                    and now + timedelta(seconds=time.monotonic() - started) + refresh_ahead
                    < datetime.fromisoformat(envelope["expiresAt"])):
                return envelope["value"], {"status": "hit", "builtAt": envelope["builtAt"],
                                           "generation": versions[-1]}
        except (ValueError, TypeError, KeyError):
            pass
        return None

    try:
        if hit := read():
            return hit
        owner = bool(cache.set(lock, token, nx=True, px=30000))
        if not owner:
            # Warmers skip in-flight work. Requests wait briefly, then use the DB
            # without publishing a competing copy if the builder is very slow.
            if refresh_ahead:
                return None, {"status": "busy", "generation": versions[-1]}
            deadline = time.monotonic() + wait_seconds
            while time.monotonic() < deadline:
                time.sleep(0.05)
                if hit := read():
                    return hit
                if not cache.get(lock):
                    owner = bool(cache.set(lock, token, nx=True, px=30000))
                    if owner:
                        break
            if not owner:
                status = "bypass"
        elif hit := read():
            cache.eval(RELEASE, 1, lock, token)
            return hit
    except RedisError:
        status = "bypass"

    try:
        value = loader()
        metadata = {"status": status, "builtAt": now.isoformat(), "generation": versions[-1]}
        expiry = expires_at(value) if expires_at else now + timedelta(seconds=60)
        # Never publish a mixed snapshot under a version read before a concurrent import.
        unchanged = versions[-1] == cache_generation(session, identity)
        if owner and status != "bypass" and unchanged and expiry > now:
            envelope = {"versions": versions, "builtAt": metadata["builtAt"],
                        "expiresAt": expiry.isoformat(), "value": value}
            try:
                published = cache.eval(PUBLISH, 2, lock, key, token,
                                       max(1, ceil((expiry - now).total_seconds() - (time.monotonic() - started))), canonical(envelope))
                if not published:
                    metadata["status"] = "bypass"
            except RedisError:
                metadata["status"] = "bypass"
        elif not unchanged:
            metadata["status"] = "bypass"
        return value, metadata
    finally:
        if owner:
            try:
                cache.eval(RELEASE, 1, lock, token)
            except RedisError:
                pass
