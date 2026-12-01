"""Request dependencies every router may use (AD-14)."""

from typing import Annotated

from fastapi import Depends, Request

from app.settings import Settings


def app_settings(request: Request) -> Settings:
    """The settings `create_app` was built with (read once at startup, AD-14)."""
    settings: Settings = request.app.state.settings
    return settings


AppSettings = Annotated[Settings, Depends(app_settings)]
