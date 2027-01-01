import logging

from fastapi import Depends, FastAPI, Request, Response, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.api.routes.auth import router as auth_router
from app.api.routes.incidents import router as incidents_router
from app.api.routes.intelligence import router as intelligence_router
from app.api.routes.knowledge import router as knowledge_router
from app.api.routes.notifications import activity_router, notifications_router
from app.api.routes.predictions import router as predictions_router
from app.api.routes.rag import router as rag_router
from app.api.routes.tickets import router as tickets_router
from app.api.routes.users import router as users_router
from app.core.config import get_settings
from app.core.database import get_db
from app.core.rate_limit import check_redis_readiness

logger = logging.getLogger(__name__)

ALLOWED_CORS_METHODS = ["GET", "POST", "PATCH", "DELETE", "OPTIONS"]
ALLOWED_CORS_HEADERS = ["Authorization", "Content-Type", "Accept"]
EXPOSED_CORS_HEADERS = ["Retry-After", "X-Auth-Error", "X-Total-Count"]
HSTS_HEADER_VALUE = "max-age=31536000; includeSubDomains"


def create_app() -> FastAPI:
    """Create and configure the IntelliDesk X FastAPI application."""
    settings = get_settings()
    is_prod = settings.is_production
    if is_prod:
        settings.validate_production_settings()

    allowed_origins = settings.cors_origins
    allow_credentials = bool(allowed_origins) and "*" not in allowed_origins

    application = FastAPI(
        title=settings.app_name,
        description=settings.app_description,
        version=settings.app_version,
        debug=False if is_prod else settings.debug,
        docs_url=None if is_prod else "/docs",
        redoc_url=None if is_prod else "/redoc",
        openapi_url=None if is_prod else "/openapi.json",
    )

    application.add_middleware(
        CORSMiddleware,
        allow_origins=allowed_origins,
        allow_credentials=allow_credentials,
        allow_methods=ALLOWED_CORS_METHODS,
        allow_headers=ALLOWED_CORS_HEADERS,
        expose_headers=EXPOSED_CORS_HEADERS,
    )

    @application.middleware("http")
    async def add_security_headers(request: Request, call_next) -> Response:
        response: Response = await call_next(request)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault(
            "Referrer-Policy",
            "strict-origin-when-cross-origin",
        )
        if is_prod:
            response.headers.setdefault(
                "Strict-Transport-Security",
                HSTS_HEADER_VALUE,
            )
        return response

    application.include_router(auth_router, prefix="/api/v1")
    application.include_router(tickets_router, prefix="/api/v1")
    application.include_router(incidents_router, prefix="/api/v1")
    application.include_router(predictions_router, prefix="/api/v1")
    application.include_router(knowledge_router, prefix="/api/v1")
    application.include_router(rag_router, prefix="/api/v1")
    application.include_router(intelligence_router, prefix="/api/v1")
    application.include_router(notifications_router, prefix="/api/v1")
    application.include_router(activity_router, prefix="/api/v1")
    application.include_router(users_router, prefix="/api/v1")

    @application.get("/", tags=["General"])
    def read_root() -> dict[str, str]:
        """Return project metadata and API status."""
        return {
            "project": settings.app_name,
            "version": settings.app_version,
            "environment": settings.environment,
            "status": "ok",
        }

    @application.get("/health", tags=["Health"])
    def health_check() -> dict[str, str]:
        """Return a simple liveness health status."""
        return {"status": "healthy"}

    @application.get("/health/ready", tags=["Health"])
    def readiness_check(db: Session = Depends(get_db)) -> JSONResponse:
        """Verify PostgreSQL and Redis connectivity without exposing internal details."""
        database_status = "healthy"
        try:
            bind = db.get_bind()
            if bind is not None and bind.dialect.name == "postgresql":
                db.execute(text("SET LOCAL statement_timeout = '2s'"))
            db.execute(text("SELECT 1"))
        except Exception as exc:
            logger.error(
                "Database readiness check failed: error_type=%s",
                type(exc).__name__,
            )
            database_status = "unhealthy"
            try:
                db.rollback()
            except Exception:
                pass

        redis_status = check_redis_readiness()
        dependencies_healthy = (
            database_status == "healthy" and redis_status != "unhealthy"
        )
        http_status = (
            status.HTTP_200_OK
            if dependencies_healthy
            else status.HTTP_503_SERVICE_UNAVAILABLE
        )
        return JSONResponse(
            status_code=http_status,
            content={
                "status": "ready" if dependencies_healthy else "not_ready",
                "dependencies": {
                    "database": database_status,
                    "redis": redis_status,
                },
            },
        )

    return application


app = create_app()
