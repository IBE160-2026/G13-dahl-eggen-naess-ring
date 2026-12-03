"""The OpenAPI schema and the Swagger page (AD-13).

`/openapi.json` is served byte for byte as it is committed (indent 2, trailing
newline), so the running app can be compared with the repo's `openapi.json`.
`add_component_schemas` merges schemas FastAPI doesn't see into `components`: the
game request body, which the route validates itself (AD-4).
"""

import json
from collections.abc import Mapping
from typing import Any

from fastapi import FastAPI
from fastapi.openapi.docs import get_swagger_ui_html
from fastapi.responses import HTMLResponse, Response

OPENAPI_PATH = "/openapi.json"


def render_openapi(app: FastAPI) -> str:
    """The committed form of the schema: indent 2 and a trailing newline."""
    return json.dumps(app.openapi(), indent=2, ensure_ascii=False) + "\n"


def add_component_schemas(app: FastAPI, schemas: Mapping[str, Any]) -> None:
    """Merge `schemas` into the generated schema's `components.schemas`, sorted by name.

    A name FastAPI already uses must have the same schema, or this raises.
    """
    generate = app.openapi

    def openapi() -> dict[str, Any]:
        if app.openapi_schema is None:
            schema = generate()
            components = schema.setdefault("components", {}).setdefault("schemas", {})
            for name, value in schemas.items():
                if name in components and components[name] != value:
                    raise ValueError(f"two different schemas are named {name!r}")
                components[name] = value
            schema["components"]["schemas"] = dict(sorted(components.items()))
            app.openapi_schema = schema
        return app.openapi_schema

    app.openapi = openapi  # type: ignore[method-assign]


def install_schema_routes(app: FastAPI, docs_enabled: bool) -> None:
    @app.get(OPENAPI_PATH, include_in_schema=False)
    async def openapi_json() -> Response:
        return Response(render_openapi(app), media_type="application/json")

    if docs_enabled:

        @app.get("/docs", include_in_schema=False)
        async def docs() -> HTMLResponse:
            return get_swagger_ui_html(openapi_url=OPENAPI_PATH, title=f"{app.title} – docs")
