from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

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
