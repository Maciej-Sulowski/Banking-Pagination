from httpx import ASGITransport, AsyncClient

from app.main import create_app
from tests.conftest import make_settings


async def test_readiness_returns_503_when_database_is_unreachable() -> None:
    settings = make_settings().model_copy(update={"postgres_host": "127.0.0.1", "postgres_port": 1})
    app = create_app(settings)

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.get("/health/ready")

    assert response.status_code == 503
    assert response.json() == {"detail": "Database is unavailable"}
