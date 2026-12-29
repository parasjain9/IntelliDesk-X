from functools import lru_cache
import json
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

_BACKEND_DIR = Path(__file__).resolve().parents[2]
_REPO_ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    """Environment-based application configuration for IntelliDesk X."""

    app_name: str = "IntelliDesk X"
    app_description: str = "AI-Powered Customer Support Intelligence Platform API"
    app_version: str = "0.1.0"
    environment: str = "development"
    debug: bool = False

    # Comma-separated list (e.g. "http://localhost:3000,http://localhost:5173")
    # or JSON array string of allowed CORS origins.
    cors_allowed_origins: str = "http://localhost:3000,http://localhost:5173"

    # Environment-configurable SQLAlchemy database connection URL.
    # Override via DATABASE_URL in .env or the shell environment.
    database_url: str = "postgresql+psycopg://postgres:postgres@localhost:5432/intellidesk_x"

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
    frontend_base_url: str = "http://localhost:5173"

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
