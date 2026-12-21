from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import APIRouter, FastAPI

from app.core.config import API_V1_PREFIX, Settings, get_settings
from app.core.db import create_engine, create_session_factory
from app.core.errors import ERROR_RESPONSES, register_error_handlers
from app.core.http_security import add_http_security
from app.core.rate_limit import RateLimiter
from app.modules.accounts.router import router as accounts_router
from app.modules.auth.router import router as auth_router
from app.modules.backoffice.router import router as backoffice_router
from app.modules.health.router import router as health_router
from app.modules.transactions.router import router as transactions_router
from app.modules.users.router import router as users_router


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    # The engine is lazy: no connection is opened until the first query.
    engine = create_engine(settings)

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        yield
        await engine.dispose()

    app = FastAPI(
        title=settings.app_name,
        version="0.1.0",
        docs_url="/docs" if settings.docs_enabled else None,
        redoc_url="/redoc" if settings.docs_enabled else None,
        openapi_url="/openapi.json" if settings.docs_enabled else None,
        lifespan=lifespan,
        responses=ERROR_RESPONSES,
    )
    app.state.settings = settings
    app.state.session_factory = create_session_factory(engine)
    app.state.rate_limiter = RateLimiter()
    register_error_handlers(app)
    add_http_security(app, settings)

    api = APIRouter(prefix=API_V1_PREFIX)
    api.include_router(auth_router)
    api.include_router(users_router)
    api.include_router(accounts_router)
    api.include_router(transactions_router)
    api.include_router(backoffice_router)

    app.include_router(health_router)
    app.include_router(api)
    return app
