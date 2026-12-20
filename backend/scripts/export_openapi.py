"""Write the OpenAPI schema to a file: python -m scripts.export_openapi PATH

The frontend generates its API types from this file.
"""

import json
import sys
from pathlib import Path

from pydantic import SecretStr

from app.core.config import Settings
from app.main import create_app


def export_openapi(path: Path) -> None:
    # The schema does not depend on these values, so no .env or database is needed.
    settings = Settings(
        _env_file=None,
        environment="test",
        postgres_user="unused",
        postgres_password=SecretStr("unused"),
        postgres_db="unused",
        jwt_secret_key=SecretStr("unused" * 6),
    )
    schema = create_app(settings).openapi()
    path.write_text(json.dumps(schema, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    export_openapi(Path(sys.argv[1]))
