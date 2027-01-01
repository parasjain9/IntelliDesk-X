from collections import deque
from collections.abc import Callable
import ipaddress
import logging
import math
from threading import Lock
import time
from typing import Any

from fastapi import Depends, HTTPException, Request, status

from app.core.config import get_settings
from app.core.security import require_role
from app.models.user import User

logger = logging.getLogger(__name__)

# Atomic fixed-window counter with TTL for Redis-backed distributed rate limiting.
# Returns {current_count, ttl_seconds}.
_REDIS_RATE_LIMIT_LUA = """
local current = redis.call('INCR', KEYS[1])
if current == 1 then
  redis.call('EXPIRE', KEYS[1], tonumber(ARGV[1]))
end
local ttl = redis.call('TTL', KEYS[1])
if ttl < 0 then
  redis.call('EXPIRE', KEYS[1], tonumber(ARGV[1]))
  ttl = tonumber(ARGV[1])
end
return {current, ttl}
"""


class RateLimitExceededError(Exception):
    """Raised when a caller exceeds the configured request rate limit."""

    def __init__(self, retry_after_seconds: int) -> None:
        self.retry_after_seconds = max(1, int(retry_after_seconds))
        super().__init__(
            f"Too many requests. Please wait {self.retry_after_seconds} seconds and try again."
        )


class RateLimitUnavailableError(RuntimeError):
    """Raised when distributed rate limiting is required/configured but unavailable."""


def _parse_trusted_proxy_networks(
    raw: str,
) -> list[ipaddress.IPv4Network | ipaddress.IPv6Network]:
    networks: list[ipaddress.IPv4Network | ipaddress.IPv6Network] = []
    for entry in raw.split(","):
        candidate = entry.strip()
        if not candidate:
            continue
        try:
            networks.append(ipaddress.ip_network(candidate, strict=False))
        except ValueError:
            logger.warning("Ignoring invalid TRUSTED_PROXY_IPS entry.")
    return networks


def _is_ip_in_networks(
    raw_ip: str,
    networks: list[ipaddress.IPv4Network | ipaddress.IPv6Network],
) -> bool:
    if not networks:
        return False
    try:
        addr = ipaddress.ip_address(raw_ip.strip())
    except ValueError:
        return False
    return any(addr in net for net in networks)


def get_client_ip(request: Request, trusted_proxies_raw: str | None = None) -> str:
    """Resolve the client IP address safely without trusting arbitrary headers.

    X-Forwarded-For is consulted ONLY when the direct socket peer matches an
    explicitly configured TRUSTED_PROXY_IPS IP/CIDR entry. When trusted, walks
    right-to-left and returns the first IP outside the trusted proxy set so
    client-spoofed leftmost entries cannot bypass rate limiting.
    """
    direct_host = request.client.host if request.client and request.client.host else ""
    if not direct_host:
        return "unknown"

    raw_proxies = (
        trusted_proxies_raw
        if trusted_proxies_raw is not None
        else get_settings().trusted_proxy_ips
    )
    trusted_networks = _parse_trusted_proxy_networks(raw_proxies)
    if not trusted_networks or not _is_ip_in_networks(direct_host, trusted_networks):
        return direct_host

    forwarded_for = request.headers.get("x-forwarded-for", "")
    if not forwarded_for.strip():
        return direct_host

    hops = [hop.strip() for hop in forwarded_for.split(",") if hop.strip()]
    for hop in reversed(hops):
        try:
            ipaddress.ip_address(hop)
        except ValueError:
            continue
        if not _is_ip_in_networks(hop, trusted_networks):
            return hop

    return direct_host


class InMemoryRateLimitBackend:
    """Thread-safe per-process sliding-window fallback for dev/test only."""

    def __init__(self) -> None:
        self._lock = Lock()
        self._hits: dict[str, deque[float]] = {}

    def check_and_record(
        self,
        *,
        key: str,
        max_requests: int,
        window_seconds: int,
    ) -> None:
        now = time.monotonic()
        cutoff = now - window_seconds
        with self._lock:
            bucket = self._hits.setdefault(key, deque())
            while bucket and bucket[0] <= cutoff:
                bucket.popleft()
            if len(bucket) >= max_requests:
                retry_after = max(1, math.ceil(window_seconds - (now - bucket[0])))
                raise RateLimitExceededError(retry_after_seconds=retry_after)
            bucket.append(now)

    def reset(self) -> None:
        with self._lock:
            self._hits.clear()


class RedisRateLimitBackend:
    """Distributed Redis-backed rate limiter suitable for multi-worker deployments."""

    def __init__(self, redis_url: str, *, key_prefix: str = "intellidesk:rl") -> None:
        self._redis_url = redis_url
        self._key_prefix = key_prefix
        self._lock = Lock()
        self._client: Any | None = None
        self._script: Any | None = None

    def _get_client(self) -> Any:
        if self._client is not None:
            return self._client

        with self._lock:
            if self._client is not None:
                return self._client

            try:
                import redis  # noqa: PLC0415
            except ImportError:
                logger.error("Redis rate limiter unavailable: redis package is not installed.")
                raise RateLimitUnavailableError(
                    "Distributed rate limiting backend is unavailable."
                ) from None

            try:
                client = redis.Redis.from_url(
                    self._redis_url,
                    socket_connect_timeout=2,
                    socket_timeout=2,
                    decode_responses=True,
                )
            except Exception as exc:
                logger.error(
                    "Redis client initialization failed: error_type=%s",
                    type(exc).__name__,
                )
                raise RateLimitUnavailableError(
                    "Distributed rate limiting backend is unavailable."
                ) from None

            self._client = client
            return client

    def _get_script(self) -> Any:
        if self._script is not None:
            return self._script

        client = self._get_client()
        with self._lock:
            if self._script is not None:
                return self._script

            try:
                script = client.register_script(_REDIS_RATE_LIMIT_LUA)
            except Exception as exc:
                logger.error(
                    "Redis rate limiter initialization failed: error_type=%s",
                    type(exc).__name__,
                )
                raise RateLimitUnavailableError(
                    "Distributed rate limiting backend is unavailable."
                ) from None

            self._script = script
            return script

    def ping(self) -> bool:
        """Check Redis connectivity using the cached client and bounded timeouts."""
        client = self._get_client()
        try:
            return bool(client.ping())
        except Exception as exc:
            logger.error(
                "Redis readiness ping failed: error_type=%s",
                type(exc).__name__,
            )
            return False

    def check_and_record(
        self,
        *,
        key: str,
        max_requests: int,
        window_seconds: int,
    ) -> None:
        script = self._get_script()
        namespaced_key = f"{self._key_prefix}:{key}"
        try:
            current, ttl = script(keys=[namespaced_key], args=[int(window_seconds)])
        except RateLimitUnavailableError:
            raise
        except Exception as exc:
            logger.error(
                "Redis rate limiter check failed: error_type=%s",
                type(exc).__name__,
            )
            raise RateLimitUnavailableError(
                "Distributed rate limiting backend is unavailable."
            ) from None

        if int(current) > int(max_requests):
            raise RateLimitExceededError(retry_after_seconds=max(1, int(ttl)))


_in_memory_backend = InMemoryRateLimitBackend()
_redis_backend_lock = Lock()
_redis_backends: dict[str, RedisRateLimitBackend] = {}


def _get_redis_backend(redis_url: str) -> RedisRateLimitBackend:
    with _redis_backend_lock:
        backend = _redis_backends.get(redis_url)
        if backend is None:
            backend = RedisRateLimitBackend(redis_url)
            _redis_backends[redis_url] = backend
        return backend


def enforce_rate_limit(
    *,
    bucket: str,
    subject_key: str,
    max_requests: int,
    window_seconds: int,
) -> None:
    """Enforce rate limit using Redis when configured, else dev-only fallback.

    Fails closed (RateLimitUnavailableError) in production when Redis is missing
    or unreachable, never silently downgrading to per-process memory limits.
    """
    settings = get_settings()
    if not settings.rate_limit_enabled:
        if settings.is_production:
            raise RateLimitUnavailableError("Rate limiting must be enabled in production.")
        return

    key = f"{bucket}:{subject_key}"
    redis_url = (settings.redis_url or "").strip()

    if redis_url:
        backend = _get_redis_backend(redis_url)
        backend.check_and_record(
            key=key,
            max_requests=max_requests,
            window_seconds=window_seconds,
        )
        return

    if settings.is_production:
        logger.error("Rate limiting misconfigured: REDIS_URL is required in production.")
        raise RateLimitUnavailableError(
            "Distributed rate limiting backend is not configured."
        )

    _in_memory_backend.check_and_record(
        key=key,
        max_requests=max_requests,
        window_seconds=window_seconds,
    )


def check_redis_readiness() -> str:
    """Return 'healthy', 'unhealthy', or 'not_configured' for Redis readiness."""
    settings = get_settings()
    redis_url = (settings.redis_url or "").strip()
    if not redis_url:
        return "unhealthy" if settings.is_production else "not_configured"

    try:
        backend = _get_redis_backend(redis_url)
        return "healthy" if backend.ping() else "unhealthy"
    except RateLimitUnavailableError:
        return "unhealthy"
    except Exception as exc:
        logger.error("Redis readiness check failed: error_type=%s", type(exc).__name__)
        return "unhealthy"


def reset_rate_limiters() -> None:
    """Clear in-memory rate-limit state (used for isolated tests)."""
    _in_memory_backend.reset()
    with _redis_backend_lock:
        _redis_backends.clear()


def ip_rate_limit(
    bucket: str,
    max_requests_attr: str,
    window_seconds_attr: str,
) -> Callable[..., None]:
    """FastAPI dependency applying IP-based rate limiting (anti-enumeration safe)."""

    def _dependency(request: Request) -> None:
        settings = get_settings()
        max_requests = int(getattr(settings, max_requests_attr))
        window_seconds = int(getattr(settings, window_seconds_attr))
        client_ip = get_client_ip(request, settings.trusted_proxy_ips)
        try:
            enforce_rate_limit(
                bucket=bucket,
                subject_key=f"ip:{client_ip}",
                max_requests=max_requests,
                window_seconds=window_seconds,
            )
        except RateLimitExceededError as exc:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail=str(exc),
                headers={"Retry-After": str(exc.retry_after_seconds)},
            ) from None
        except RateLimitUnavailableError:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Rate limiting service is temporarily unavailable.",
            ) from None

    return _dependency


def user_rate_limit(
    bucket: str,
    max_requests_attr: str,
    window_seconds_attr: str,
    *,
    allowed_roles: tuple[str, ...] = ("agent", "admin"),
) -> Callable[..., User]:
    """FastAPI dependency enforcing RBAC BEFORE consuming per-user rate limit."""

    def _dependency(
        current_user: User = Depends(require_role(*allowed_roles)),
    ) -> User:
        settings = get_settings()
        max_requests = int(getattr(settings, max_requests_attr))
        window_seconds = int(getattr(settings, window_seconds_attr))
        try:
            enforce_rate_limit(
                bucket=bucket,
                subject_key=f"user:{current_user.id}",
                max_requests=max_requests,
                window_seconds=window_seconds,
            )
        except RateLimitExceededError as exc:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail=str(exc),
                headers={"Retry-After": str(exc.retry_after_seconds)},
            ) from None
        except RateLimitUnavailableError:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Rate limiting service is temporarily unavailable.",
            ) from None
        return current_user

    return _dependency
