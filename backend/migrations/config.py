"""The one Alembic configuration, built in code (no alembic.ini).

Used by `python -m app.cli schema upgrade` and by the tests.
"""

from pathlib import Path

from alembic.config import Config

MIGRATIONS_DIR = Path(__file__).resolve().parent


def make_alembic_config(database_url: str | None = None) -> Config:
    """`database_url` overrides the settings' URL (the tests' own database)."""
    config = Config()
    config.set_main_option("script_location", str(MIGRATIONS_DIR))
    if database_url is not None:
        config.attributes["database_url"] = database_url
    return config
