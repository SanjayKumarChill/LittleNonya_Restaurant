from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.core.config import settings
from app.core.logging import get_logger
from app.database import dispose_engine
from app.routes.admin_auth import router as admin_auth_router
from app.routes.admin_content import router as admin_content_router
from app.routes.admin_gallery import router as admin_gallery_router
from app.routes.admin_inbox import router as admin_inbox_router
from app.routes.admin_management import router as admin_management_router
from app.routes.admin_uploads import admin_router as admin_uploads_router
from app.routes.admin_uploads import public_router as uploads_public_router
from app.routes.enquiry import router as enquiry_router
from app.routes.feedback import router as feedback_router
from app.routes.gallery import router as gallery_router
from app.routes.health import router as health_router
from app.routes.menu import router as menu_router
from app.routes.public_site import router as public_site_router
from app.routes.reference import router as reference_router
from app.routes.restaurants import router as restaurants_router
from app.routes.site_content import admin_router as site_content_admin_router
from app.routes.site_content import admin_settings_router
from app.routes.site_content import public_router as site_content_public_router
from app.routes.site_content import public_settings_router
from app.routes.social import router as social_router
from app.routes.special import router as special_router

logger = get_logger(__name__)

API_PREFIX = "/api/v1"


def _safe_validation_errors(exc: RequestValidationError) -> list[dict[str, object]]:
    """Return validation locations without echoing submitted values or exception objects."""
    return [
        {
            "type": str(error.get("type", "validation_error")),
            "loc": [str(location) for location in error.get("loc", ())],
            "msg": "Invalid request data",
        }
        for error in exc.errors()
    ]


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings.validate_for_environment()
    logger.info("Starting %s (%s)", settings.app_name, settings.app_env)
    from app.services.test_deploy import published_host, run_migrations, seed_minimum_records, should_prepare_database

    if published_host():
        settings.admin_cookie_secure = True
    if should_prepare_database():
        try:
            import asyncio

            await asyncio.to_thread(run_migrations)
            from app.database import SessionLocal

            async with SessionLocal() as session:
                await seed_minimum_records(session)
        except Exception:
            logger.exception("Test deployment database setup failed")
            raise
    if settings.app_env != "test":
        try:
            from app.database import SessionLocal
            from app.services.site_content import import_overrides_from_file, read_overrides

            async with SessionLocal() as session:
                existing = await read_overrides(session)
                if not existing:
                    imported = await import_overrides_from_file(session)
                    if imported:
                        logger.info("Imported %s site override(s) from the JSON file", imported)
        except Exception:
            logger.warning("Site override import skipped")
    try:
        yield
    finally:
        await dispose_engine()
        logger.info("Shutting down %s", settings.app_name)


def create_app() -> FastAPI:
    is_prod = settings.app_env == "production"
    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        lifespan=lifespan,
        docs_url=None if is_prod else "/docs",
        redoc_url=None if is_prod else "/redoc",
        openapi_url=None if is_prod else "/openapi.json",
    )

    from app.services.test_deploy import published_host

    cors_kwargs = {
        "allow_credentials": True,
        "allow_methods": ["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        "allow_headers": ["Accept", "Content-Type", "X-CSRF-Token"],
        "allow_private_network": True,
    }
    if published_host():
        cors_kwargs["allow_origin_regex"] = r"https://.*"
    else:
        cors_kwargs["allow_origins"] = settings.cors_origins_list
    app.add_middleware(CORSMiddleware, **cors_kwargs)

    @app.middleware("http")
    async def security_headers_middleware(request: Request, call_next):
        response = await call_next(request)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        response.headers.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
        response.headers.setdefault("Cross-Origin-Opener-Policy", "same-origin")
        if is_prod:
            response.headers.setdefault(
                "Strict-Transport-Security", "max-age=31536000; includeSubDomains; preload"
            )
        if request.url.path.startswith(API_PREFIX):
            response.headers.setdefault(
                "Content-Security-Policy", "default-src 'none'; frame-ancestors 'none'; sandbox"
            )
        if published_host():
            response.headers["X-Robots-Tag"] = "noindex, nofollow"
        if request.url.path.startswith(f"{API_PREFIX}/admin"):
            response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, private"
            response.headers["Pragma"] = "no-cache"
            response.headers["Expires"] = "0"
        return response

    @app.exception_handler(StarletteHTTPException)
    async def http_exception_handler(request: Request, exc: StarletteHTTPException) -> JSONResponse:
        logger.warning("HTTP error %s %s: %s", request.method, request.url.path, exc.detail)
        return JSONResponse(
            status_code=exc.status_code,
            content={"detail": exc.detail},
        )

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
        safe_errors = _safe_validation_errors(exc)
        logger.warning("Validation error %s %s: %s", request.method, request.url.path, safe_errors)
        return JSONResponse(
            status_code=422,
            content={
                "detail": "Validation error",
                "errors": safe_errors,
            },
        )

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
        logger.exception("Unhandled error %s %s", request.method, request.url.path)
        return JSONResponse(
            status_code=500,
            content={"detail": "Internal server error"},
        )

    app.include_router(health_router, prefix=API_PREFIX)
    app.include_router(gallery_router, prefix=API_PREFIX)
    app.include_router(admin_auth_router, prefix=API_PREFIX)
    app.include_router(admin_management_router, prefix=API_PREFIX)
    app.include_router(admin_content_router, prefix=API_PREFIX)
    app.include_router(admin_gallery_router, prefix=API_PREFIX)
    app.include_router(admin_inbox_router, prefix=API_PREFIX)
    app.include_router(admin_uploads_router, prefix=API_PREFIX)
    app.include_router(uploads_public_router, prefix=API_PREFIX)
    app.include_router(enquiry_router, prefix=API_PREFIX)
    app.include_router(feedback_router, prefix=API_PREFIX)
    app.include_router(menu_router, prefix=API_PREFIX)
    app.include_router(public_site_router, prefix=API_PREFIX)
    app.include_router(reference_router, prefix=API_PREFIX)
    app.include_router(restaurants_router, prefix=API_PREFIX)
    app.include_router(special_router, prefix=API_PREFIX)
    app.include_router(social_router, prefix=API_PREFIX)
    app.include_router(site_content_public_router, prefix=API_PREFIX)
    app.include_router(site_content_admin_router, prefix=API_PREFIX)
    app.include_router(public_settings_router, prefix=API_PREFIX)
    app.include_router(admin_settings_router, prefix=API_PREFIX)
    return app


app = create_app()
