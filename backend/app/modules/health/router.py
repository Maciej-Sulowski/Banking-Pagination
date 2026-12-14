import logging
from typing import Literal

from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.core.db import SessionDep

logger = logging.getLogger(__name__)

router = APIRouter(tags=["health"])


class HealthResponse(BaseModel):
    status: Literal["ok"]


@router.get("/health", summary="Liveness probe")
async def health() -> HealthResponse:
    return HealthResponse(status="ok")


@router.get("/health/ready", summary="Readiness probe")
async def readiness(session: SessionDep) -> HealthResponse:
    """Check that the database is reachable.

    Kept separate from liveness, because restarting the application does not fix
    a database outage.
    """
    try:
        await session.execute(text("SELECT 1"))
    except (SQLAlchemyError, OSError) as exc:  # asyncpg raises OSError if it cannot connect
        logger.warning("Readiness check failed: %s", type(exc).__name__)
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE, detail="Database is unavailable"
        ) from exc
    return HealthResponse(status="ok")
