from functools import lru_cache
import json
from pathlib import Path
from urllib.parse import urlparse

from pydantic import field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

_BACKEND_DIR = Path(__file__).resolve().parents[2]
_REPO_ROOT = Path(__file__).resolve().parents[3]

DEFAULT_DEV_DATABASE_URL = (
    "postgresql+psycopg://postgres:postgres@localhost:5432/intellidesk_x"
)
DEFAULT_DEV_CORS_ORIGINS = "http://localhost:3000,http://localhost:5173"
DEFAULT_DEV_FRONTEND_URL = "http://localhost:5173"
SUPPORTED_JWT_ALGORITHMS = frozenset({"HS256"})
MIN_JWT_SECRET_BYTES = 32
_INSECURE_HOSTS = frozenset({"localhost", "127.0.0.1", "0.0.0.0", "::1"})
_PLACEHOLDER_SECRET_MARKERS = (
    "replace-with-",
    "changeme",
    "your_resend_api_key",
    "yourdomain.com",
)


def _is_insecure_host(hostname: str | None) -> bool:
    if not hostname:
        return True
    normalized = hostname.strip().lower().strip("[]")
    return normalized in _INSECURE_HOSTS or normalized.endswith(".localhost")


class Settings(BaseSettings):
    """Environment-based application configuration for IntelliDesk X."""

    app_name: str = "IntelliDesk X"
    app_description: str = "AI-Powered Customer Support Intelligence Platform API"
    app_version: str = "0.1.0"
    environment: str = "development"
    debug: bool = False

    # Comma-separated list (e.g. "http://localhost:3000,http://localhost:5173")
    # or JSON array string of allowed CORS origins.
    cors_allowed_origins: str = DEFAULT_DEV_CORS_ORIGINS

    # Environment-configurable SQLAlchemy database connection URL.
    # Override via DATABASE_URL in .env or the shell environment.
    database_url: str = DEFAULT_DEV_DATABASE_URL

    # JWT authentication configuration (no hardcoded secret key).
    # Set JWT_SECRET_KEY in .env or the environment before issuing/verifying tokens.
    jwt_secret_key: str | None = None
    jwt_algorithm: str = "HS256"
    jwt_access_token_expire_minutes: int = 30

    # Email & Resend delivery configuration (no hardcoded API keys).
    # Keep EMAIL_VERIFICATION_ENABLED=false in local development without a verified domain.
    email_verification_enabled: bool = False
    resend_api_key: str | None = None
    resend_from_email: str | None = None
    resend_api_base_url: str = "https://api.resend.com"
    email_timeout_seconds: float = 10.0

    # Email OTP verification policy.
    email_otp_expire_minutes: int = 10
    email_otp_max_attempts: int = 5
    email_otp_resend_cooldown_seconds: int = 30

    # Password reset link policy.
    password_reset_expire_minutes: int = 30
    password_reset_cooldown_seconds: int = 60
    frontend_base_url: str = DEFAULT_DEV_FRONTEND_URL

    # Rate limiting & trusted proxy configuration.
    # Leave REDIS_URL unset only in local development (uses in-memory fallback).
    # Production requires REDIS_URL (redis:// or rediss://) and fails closed.
    rate_limit_enabled: bool = True
    redis_url: str | None = None
    trusted_proxy_ips: str = ""

    rate_limit_login_max_requests: int = 10
    rate_limit_login_window_seconds: int = 60
    rate_limit_register_max_requests: int = 5
    rate_limit_register_window_seconds: int = 300
    rate_limit_verify_email_max_requests: int = 10
    rate_limit_verify_email_window_seconds: int = 60
    rate_limit_resend_otp_max_requests: int = 5
    rate_limit_resend_otp_window_seconds: int = 60
    rate_limit_forgot_password_max_requests: int = 5
    rate_limit_forgot_password_window_seconds: int = 60
    rate_limit_reset_password_max_requests: int = 5
    rate_limit_reset_password_window_seconds: int = 60
    rate_limit_predictions_max_requests: int = 30
    rate_limit_predictions_window_seconds: int = 60
    rate_limit_rag_max_requests: int = 15
    rate_limit_rag_window_seconds: int = 60
    rate_limit_intelligence_max_requests: int = 10
    rate_limit_intelligence_window_seconds: int = 60

    # Queue classification model artifact path (defaults relative to repo root).
    queue_model_path: str = "ml/artifacts/queue_tfidf_linear_svc_balanced.joblib"
    queue_model_name: str = "tfidf_linear_svc_balanced"

    # Priority prediction model artifact path (defaults relative to repo root).
    priority_model_path: str = "ml/artifacts/priority_tfidf_linear_svc.joblib"
    priority_model_name: str = "priority_tfidf_linear_svc_balanced"

    # Pretrained multilingual sentiment analysis model (inference only).
    sentiment_model_name: str = (
        "lxyuan/distilbert-base-multilingual-cased-sentiments-student"
    )

    # Similar ticket retrieval configuration (paths relative to repo root).
    retrieval_model_name: str = "paraphrase-multilingual-MiniLM-L12-v2"
    retrieval_records_path: str = "ml/artifacts/retrieval/retrieval_records.json"
    retrieval_embeddings_path: str = "ml/artifacts/retrieval/ticket_embeddings.npy"
    retrieval_default_similarity_threshold: float = 0.30

    # RAG vector database & knowledge ingestion configuration.
    rag_embedding_model_name: str = "paraphrase-multilingual-MiniLM-L12-v2"
    rag_embedding_dim: int = 384
    rag_default_top_k: int = 5
    rag_default_similarity_threshold: float = 0.30
    rag_ingestion_batch_size: int = 64

    # OpenAI-compatible LLM provider configuration (no hardcoded API keys).
    llm_api_key: str | None = None
    llm_base_url: str = "https://api.openai.com/v1"
    llm_model: str = "gpt-4o-mini"
    llm_timeout: float = 30.0
    llm_max_tokens: int = 512
    llm_temperature: float = 0.2

    model_config = SettingsConfigDict(
        # Load repository-root .env regardless of cwd, allowing optional backend/.env overrides.
        env_file=(_REPO_ROOT / ".env", _BACKEND_DIR / ".env"),
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
        hide_input_in_errors=True,
    )

    @property
    def is_production(self) -> bool:
        """Return True when ENVIRONMENT indicates a production deployment."""
        return self.environment.strip().lower() in {"production", "prod"}

    @field_validator("jwt_algorithm")
    @classmethod
    def validate_jwt_algorithm(cls, value: str) -> str:
        """Restrict JWT signing/verification to explicitly supported algorithms."""
        normalized = value.strip().upper()
        if normalized not in SUPPORTED_JWT_ALGORITHMS:
            allowed = ", ".join(sorted(SUPPORTED_JWT_ALGORITHMS))
            raise ValueError(
                f"JWT_ALGORITHM must be one of: {allowed}."
            )
        return normalized

    @model_validator(mode="after")
    def _enforce_production_defaults(self) -> "Settings":
        if self.is_production:
            self.validate_production_settings()
        return self

    def validate_production_settings(self) -> None:
        """Fail closed when required production security settings are missing or weak.

        Never includes secret values in error messages.
        """
        errors: list[str] = []

        if self.debug:
            errors.append("DEBUG must be false in production.")

        # 1. Database URL validation
        db_url = (self.database_url or "").strip()
        if "database_url" not in self.model_fields_set or not db_url:
            errors.append("DATABASE_URL must be explicitly configured in production.")
        elif db_url == DEFAULT_DEV_DATABASE_URL:
            errors.append("DATABASE_URL must not use the default development value.")
        elif db_url.lower().startswith("sqlite"):
            errors.append("DATABASE_URL must not use SQLite in production.")
        else:
            parsed_db = urlparse(db_url)
            if _is_insecure_host(parsed_db.hostname):
                errors.append(
                    "DATABASE_URL must not target a localhost or loopback host in production."
                )

        # 2. JWT secret entropy validation
        secret = (self.jwt_secret_key or "").strip()
        if not secret:
            errors.append("JWT_SECRET_KEY must be explicitly configured in production.")
        elif len(secret.encode("utf-8")) < MIN_JWT_SECRET_BYTES:
            errors.append(
                f"JWT_SECRET_KEY must be at least {MIN_JWT_SECRET_BYTES} bytes in production."
            )
        elif any(marker in secret.lower() for marker in _PLACEHOLDER_SECRET_MARKERS):
            errors.append("JWT_SECRET_KEY must not use a placeholder value in production.")

        # 3. Frontend base URL validation (HTTPS, non-local)
        frontend_url = (self.frontend_base_url or "").strip()
        if "frontend_base_url" not in self.model_fields_set or not frontend_url:
            errors.append("FRONTEND_BASE_URL must be explicitly configured in production.")
        else:
            parsed_fe = urlparse(frontend_url)
            if parsed_fe.scheme.lower() != "https" or not parsed_fe.hostname:
                errors.append("FRONTEND_BASE_URL must be a valid HTTPS URL in production.")
            elif _is_insecure_host(parsed_fe.hostname):
                errors.append(
                    "FRONTEND_BASE_URL must not use a localhost or loopback host in production."
                )

        # 4. CORS allowed origins validation (explicit HTTPS, no wildcard, non-local)
        if "cors_allowed_origins" not in self.model_fields_set:
            errors.append(
                "CORS_ALLOWED_ORIGINS must be explicitly configured in production."
            )
        else:
            origins = self.cors_origins
            if not origins:
                errors.append("CORS_ALLOWED_ORIGINS must contain at least one HTTPS origin.")
            for origin in origins:
                if origin == "*":
                    errors.append(
                        "CORS_ALLOWED_ORIGINS must not contain wildcard '*' in production."
                    )
                    continue
                parsed_origin = urlparse(origin)
                if parsed_origin.scheme.lower() != "https" or not parsed_origin.hostname:
                    errors.append(
                        "All CORS_ALLOWED_ORIGINS entries must be valid HTTPS URLs in production."
                    )
                elif _is_insecure_host(parsed_origin.hostname):
                    errors.append(
                        "CORS_ALLOWED_ORIGINS must not contain localhost or loopback origins in production."
                    )

        # 5. Email provider configuration when verification is enabled
        if self.email_verification_enabled:
            api_key = (self.resend_api_key or "").strip()
            from_email = (self.resend_from_email or "").strip()
            resend_url = (self.resend_api_base_url or "").strip()

            if not api_key or any(
                marker in api_key.lower() for marker in _PLACEHOLDER_SECRET_MARKERS
            ):
                errors.append(
                    "RESEND_API_KEY must be configured with a valid key when "
                    "EMAIL_VERIFICATION_ENABLED=true in production."
                )
            if not from_email or any(
                marker in from_email.lower() for marker in _PLACEHOLDER_SECRET_MARKERS
            ):
                errors.append(
                    "RESEND_FROM_EMAIL must be configured with a verified sender when "
                    "EMAIL_VERIFICATION_ENABLED=true in production."
                )
            parsed_resend = urlparse(resend_url)
            if parsed_resend.scheme.lower() != "https" or not parsed_resend.hostname:
                errors.append(
                    "RESEND_API_BASE_URL must be a valid HTTPS URL in production."
                )

        # 6. Distributed rate limiting configuration (fail closed in production)
        if not self.rate_limit_enabled:
            errors.append("RATE_LIMIT_ENABLED must be true in production.")
        redis_url = (self.redis_url or "").strip()
        if not redis_url:
            errors.append(
                "REDIS_URL must be explicitly configured for distributed rate limiting in production."
            )
        else:
            parsed_redis = urlparse(redis_url)
            if parsed_redis.scheme.lower() not in {"redis", "rediss"} or not parsed_redis.hostname:
                errors.append(
                    "REDIS_URL must be a valid redis:// or rediss:// URL in production."
                )

        if errors:
            raise ValueError(
                "Invalid production configuration: " + "; ".join(errors)
            )

    @property
    def cors_origins(self) -> list[str]:
        """Parse CORS_ALLOWED_ORIGINS into a clean list of origin strings."""
        raw = self.cors_allowed_origins.strip()
        if not raw:
            return []
        if raw.startswith("["):
            parsed = json.loads(raw)
            if isinstance(parsed, list):
                return [str(origin).strip() for origin in parsed if str(origin).strip()]
        return [origin.strip() for origin in raw.split(",") if origin.strip()]

    @property
    def resolved_queue_model_path(self) -> Path:
        """Resolve queue_model_path relative to the repository root, not cwd."""
        candidate = Path(self.queue_model_path)
        if candidate.is_absolute():
            return candidate
        return _REPO_ROOT / candidate

    @property
    def resolved_priority_model_path(self) -> Path:
        """Resolve priority_model_path relative to the repository root, not cwd."""
        candidate = Path(self.priority_model_path)
        if candidate.is_absolute():
            return candidate
        return _REPO_ROOT / candidate

    @property
    def resolved_retrieval_records_path(self) -> Path:
        """Resolve retrieval_records_path relative to the repository root."""
        candidate = Path(self.retrieval_records_path)
        if candidate.is_absolute():
            return candidate
        return _REPO_ROOT / candidate

    @property
    def resolved_retrieval_embeddings_path(self) -> Path:
        """Resolve retrieval_embeddings_path relative to the repository root."""
        candidate = Path(self.retrieval_embeddings_path)
        if candidate.is_absolute():
            return candidate
        return _REPO_ROOT / candidate


@lru_cache
def get_settings() -> Settings:
    """Return a cached Settings instance so configuration is loaded once."""
    return Settings()
