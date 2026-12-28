from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes.auth import router as auth_router
from app.api.routes.incidents import router as incidents_router
from app.api.routes.intelligence import router as intelligence_router
from app.api.routes.predictions import router as predictions_router
from app.api.routes.rag import router as rag_router
from app.api.routes.tickets import router as tickets_router
from app.core.config import get_settings


def create_app() -> FastAPI:
    """Create and configure the IntelliDesk X FastAPI application."""
    settings = get_settings()
    allowed_origins = settings.cors_origins

    application = FastAPI(
        title=settings.app_name,
        description=settings.app_description,
        version=settings.app_version,
        debug=settings.debug,
    )

    application.add_middleware(
        CORSMiddleware,
        allow_origins=allowed_origins,
        allow_credentials="*" not in allowed_origins,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    application.include_router(auth_router, prefix="/api/v1")
    application.include_router(tickets_router, prefix="/api/v1")
    application.include_router(incidents_router, prefix="/api/v1")
    application.include_router(predictions_router, prefix="/api/v1")
    application.include_router(rag_router, prefix="/api/v1")
    application.include_router(intelligence_router, prefix="/api/v1")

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

    return application


app = create_app()
