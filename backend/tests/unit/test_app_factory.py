import pytest
from httpx import ASGITransport, AsyncClient

from app.core.config import Environment, Settings
from app.main import create_app


@pytest.mark.parametrize(
    ("environment", "expected_status"),
    [("local", 200), ("test", 200), ("production", 404)],
)
async def test_api_docs_are_hidden_in_production(
    environment: Environment, expected_status: int
) -> None:
    app = create_app(Settings(environment=environment))

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        responses = [await client.get(path) for path in ("/docs", "/redoc", "/openapi.json")]

    assert [r.status_code for r in responses] == [expected_status] * 3
