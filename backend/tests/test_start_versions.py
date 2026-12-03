"""Which library and config a new playthrough pins (AD-7), and the startup check on it.

Unit tests: `start_versions` reads only the content and `app_env`, so no database runs.
"""

from typing import Literal

import pytest

from app.main import create_app
from app.registry import build_kernel
from app.settings import Settings
from app.shared.engine.content_model import ContentSet, LibraryVersion
from app.shared.persistence.game import start_versions
from app.shared.tests.engine_fixtures import config, library

AppEnv = Literal["local", "ci", "playtest"]


def _content(*libraries: LibraryVersion) -> ContentSet:
    configs = {item.manifest.config: config(item.manifest.config) for item in libraries}
    return ContentSet(configs=configs, libraries={item.name: item for item in libraries})


def _settings(app_env: AppEnv) -> Settings:
    # Only `app_env` is read; the other settings would need a deployment's secrets.
    return Settings.model_construct(app_env=app_env)


def test_playtest_picks_the_newest_frozen_library() -> None:
    content = _content(
        library("v1", "v1", frozen=True),
        library("v2", "v2", frozen=True),
        library("v3", "v3"),
    )
    assert start_versions(content, _settings("playtest")) == ("v2", "v2")


@pytest.mark.parametrize("app_env", ["ci", "local"])
def test_ci_and_local_pick_the_newest_library_frozen_or_not(app_env: AppEnv) -> None:
    content = _content(library("v1", "v1", frozen=True), library("v2", "v2"))
    assert start_versions(content, _settings(app_env)) == ("v2", "v2")


def test_playtest_picks_the_newest_library_when_none_is_frozen() -> None:
    content = _content(library("v1", "v1"), library("v2", "v2"))
    assert start_versions(content, _settings("playtest")) == ("v2", "v2")


def test_versions_compare_as_numbers_and_test_libraries_are_ignored() -> None:
    content = _content(
        library("v2", "v2", frozen=True),
        library("v10", "v3", frozen=True),
        library("test-v11", "test-v1", frozen=True),
    )
    for app_env in ("playtest", "ci"):
        assert start_versions(content, _settings(app_env)) == ("v10", "v3")


def test_the_config_is_the_one_the_manifest_names() -> None:
    content = _content(library("v1", "v1"), library("v2", "v1"))
    assert start_versions(content, _settings("ci")) == ("v2", "v1")


def test_only_test_libraries_means_no_start_versions() -> None:
    content = _content(library("test-v1", "test-v1"))
    assert start_versions(content, _settings("ci")) is None


def test_create_app_refuses_content_with_only_test_libraries() -> None:
    settings = Settings(app_env="ci", database_url="postgresql://lifemode@localhost/unused")  # type: ignore[call-arg]
    content = _content(library("test-v1", "test-v1"))
    with pytest.raises(RuntimeError, match="no play library"):
        create_app(build_kernel(), settings, content)
