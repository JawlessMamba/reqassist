"""Write the API's OpenAPI schema to a file (or stdout) without a database or real keys.
The frontend generates its TypeScript types from it:  cd frontend && npm run gen:api

    uv run python -m scripts.export_openapi ../frontend/lib/api/openapi.json
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

# Only building the schema: placeholder settings are enough, nothing connects anywhere.
for key, value in {
    "SUPABASE_URL": "https://placeholder.supabase.co",
    "SUPABASE_SERVICE_ROLE_KEY": "placeholder-key",
    "DATABASE_URL": "postgresql://placeholder:placeholder@localhost:5432/placeholder",
    "GROQ_API_KEY": "placeholder-key",
    "APP_ENV": "development",
}.items():
    os.environ[key] = value

from app.core.config import Settings  # noqa: E402
from app.main import create_app  # noqa: E402


def main() -> None:
    app = create_app(Settings(_env_file=None), recover_runs=False)  # type: ignore[call-arg]
    schema = json.dumps(app.openapi(), indent=2, ensure_ascii=False) + "\n"
    if len(sys.argv) > 1:
        Path(sys.argv[1]).write_text(schema, encoding="utf-8")
    else:
        sys.stdout.write(schema)


if __name__ == "__main__":
    main()
