"""Versioned read-through cache. Redis is optional; PostgreSQL owns invalidation."""
import json
from math import ceil
import os
from datetime import UTC, datetime, timedelta

from redis import Redis
from redis.exceptions import RedisError

from backend.repositories.environment import cache_generation
from backend.services.environment_contracts import API_VERSION, VIEW_VERSION, INTERPRETATION_VERSION, canonical, digest


def client():
    return Redis.from_url(os.getenv("REDIS_URL", "redis://localhost:6379/0"),
                          socket_connect_timeout=0.2, socket_timeout=0.2)


def cached_view(session, identity, loader, *, subject=None, now=None, redis=None, expires_at=None):
    now = now or datetime.now(UTC)
    versions = [API_VERSION, VIEW_VERSION, INTERPRETATION_VERSION, cache_generation(session, identity)]
    # Private scope is mandatory at callers and never shares a public cache entry.
    scope = ["user", subject] if subject is not None else ["public"]
    # Reuse one slot per city in this database while a national import commits
    # station batches. The envelope still has to match the full generation.
    key_versions = [*versions[:3], versions[-1][0]] if identity[0] == "city" else versions
    key = "droplet:environment:" + digest([key_versions, scope, identity])
    cache = redis if redis is not None else client()
    status = "miss"
    try:
        raw = cache.get(key)
        if raw:
            envelope = json.loads(raw)
            if (isinstance(envelope, dict) and envelope.get("versions") == versions
                    and now < datetime.fromisoformat(envelope["expiresAt"])):
                return envelope["value"], {"status": "hit", "builtAt": envelope["builtAt"], "generation": versions[-1]}
    except RedisError:
        status = "bypass"
    except (ValueError, TypeError, KeyError):
        pass
    value = loader()
    metadata = {"status": status, "builtAt": now.isoformat(), "generation": versions[-1]}
    # No stale-while-revalidate: age-sensitive states are recomputed at response time.
    expiry = expires_at(value) if expires_at else now + timedelta(seconds=60)
    envelope = {"versions": versions, "builtAt": metadata["builtAt"],
                "expiresAt": expiry.isoformat(), "value": value}
    if status != "bypass":
        try:
            cache.setex(key, max(1, ceil((expiry - now).total_seconds())), canonical(envelope))
        except RedisError:
            metadata["status"] = "bypass"
    return value, metadata
