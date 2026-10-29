"""Versioned read-through cache. Redis is optional; PostgreSQL owns invalidation."""
import json
import os
from datetime import UTC, datetime, timedelta

from redis import Redis
from redis.exceptions import RedisError

from backend.repositories.environment import cache_generation
from backend.services.environment_contracts import API_VERSION, VIEW_VERSION, INTERPRETATION_VERSION, canonical, digest


def client():
    return Redis.from_url(os.getenv("REDIS_URL", "redis://localhost:6379/0"),
                          socket_connect_timeout=0.2, socket_timeout=0.2)


def cached_view(session, identity, loader, *, subject=None, now=None, redis=None):
    now = now or datetime.now(UTC)
    versions = [API_VERSION, VIEW_VERSION, INTERPRETATION_VERSION, cache_generation(session, identity)]
    # Private scope is mandatory at callers and never shares a public cache entry.
    scope = ["user", subject] if subject is not None else ["public"]
    key = "droplet:environment:" + digest([versions, scope, identity])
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
    envelope = {"versions": versions, "builtAt": metadata["builtAt"],
                "expiresAt": (now + timedelta(seconds=60)).isoformat(), "value": value}
    if status != "bypass":
        try:
            cache.setex(key, 60, canonical(envelope))
        except RedisError:
            metadata["status"] = "bypass"
    return value, metadata
