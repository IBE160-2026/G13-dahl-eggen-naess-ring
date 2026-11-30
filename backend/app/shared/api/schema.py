"""The OpenAPI schema and the Swagger page (AD-13).

`/openapi.json` is served byte for byte as it is committed (indent 2, trailing
newline), so the running app can be compared with the repo's `openapi.json`.
"""

import json

from fastapi import FastAPI
from fastapi.openapi.docs import get_swagger_ui_html
from fastapi.responses import HTMLResponse, Response

OPENAPI_PATH = "/openapi.json"


def render_openapi(app: FastAPI) -> str:
    """The committed form of the schema: indent 2 and a trailing newline."""
    return json.dumps(app.openapi(), indent=2, ensure_ascii=False) + "\n"


def install_schema_routes(app: FastAPI, docs_enabled: bool) -> None:
    @app.get(OPENAPI_PATH, include_in_schema=False)
    async def openapi_json() -> Response:
        return Response(render_openapi(app), media_type="application/json")

    if docs_enabled:

        @app.get("/docs", include_in_schema=False)
        async def docs() -> HTMLResponse:
            return get_swagger_ui_html(openapi_url=OPENAPI_PATH, title=f"{app.title} – docs")
