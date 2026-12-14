"""FastAPI application factory, CORS configuration, and global error handlers."""

from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from backend.api.routes_ai import router as ai_router
from backend.api.routes_documents import router as documents_router
from backend.api.routes_health import router as health_router
from backend.api.routes_search import router as search_router
from backend.core.config import Settings, load_settings
from backend.core.exceptions import DocuMindError
from backend.db.database import init_database
from backend.schemas.common import ErrorResponse


def _register_exception_handlers(app: FastAPI) -> None:
    """Register uniform JSON error handlers without leaking internal stack traces."""

    @app.exception_handler(DocuMindError)
    async def handle_domain_error(_: Request, exc: DocuMindError) -> JSONResponse:
        payload = ErrorResponse(detail=exc.detail, error_code=exc.error_code)
        return JSONResponse(status_code=exc.status_code, content=payload.model_dump())

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(_: Request, exc: RequestValidationError) -> JSONResponse:
        first_error = exc.errors()[0] if exc.errors() else {}
        message = str(first_error.get("msg", "Invalid request parameters."))
        payload = ErrorResponse(detail=message, error_code="VALIDATION_ERROR")
        return JSONResponse(status_code=422, content=payload.model_dump())

    @app.exception_handler(Exception)
    async def handle_unexpected_error(_: Request, __: Exception) -> JSONResponse:
        payload = ErrorResponse(
            detail="An unexpected internal error occurred.",
            error_code="INTERNAL_ERROR",
        )
        return JSONResponse(status_code=500, content=payload.model_dump())


def create_app(settings: Settings | None = None) -> FastAPI:
    """Create and configure the DocuMind FastAPI application."""
    active_settings = settings or load_settings()

    @asynccontextmanager
    async def lifespan(_: FastAPI):
        init_database(active_settings.database_path, active_settings.upload_dir)
        yield

    app = FastAPI(title="DocuMind API", version="0.1.0", lifespan=lifespan)
    app.state.settings = active_settings

    app.add_middleware(
        CORSMiddleware,
        allow_origins=active_settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    _register_exception_handlers(app)
    app.include_router(health_router, prefix="/api")
    app.include_router(documents_router, prefix="/api")
    app.include_router(search_router, prefix="/api")
    app.include_router(ai_router, prefix="/api")
    return app


app = create_app()
