"""The web page: the React app that `npm run build` puts in frontend/dist."""

from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException
from starlette.responses import Response
from starlette.types import Scope

PAGE = Path(__file__).parents[2] / "frontend" / "dist"


class SinglePage(StaticFiles):
    """React draws every screen from index.html, so an address such as /books/1 also gets that file."""

    async def get_response(self, path: str, scope: Scope) -> Response:
        try:
            response = await super().get_response(path, scope)
        except HTTPException as error:
            is_screen = not path.replace("\\", "/").startswith(("api/", "assets/"))
            if error.status_code != 404 or not is_screen:
                raise
            return await super().get_response("index.html", scope)
        if scope["path"].startswith("/assets/"):  # a changed file gets a new name
            response.headers["Cache-Control"] = "public, max-age=31536000, immutable"
        return response


def mount_page(app: FastAPI, folder: Path = PAGE) -> None:
    if folder.is_dir():  # not built: only the API, as in the tests and while developing with `npm run dev`
        app.mount("/", SinglePage(directory=folder, html=True), name="page")
