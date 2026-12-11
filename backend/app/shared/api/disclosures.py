"""The «Forenklet» disclosures outside the game pipeline (FR-40, FR-43, AD-5, AD-13).

- `POST /api/disclosures/seen`: `{disclosure_id}` (`D1`-`D26`, strict) marks a disclosure
  as seen for the session's account. An idempotent upsert into the kernel's
  `seen_disclosures` (`ON CONFLICT DO NOTHING`), so a repeat is `204` and still one row.
  It is no game action: no state, no `action_log`, no result. The record is keyed by the
  account, so a new life and every device see it (Story 9.3).
- `GET /api/disclosures`: «Om tallene» (surface 27): all 26 disclosures in
  `lists.yaml`'s `disclosure_groups`, each with its title and its text rendered with no
  placeholders. Besides quotes, these are the only texts served outside the view. They
  come from the playthrough's pinned library while the life is `active` or `completed`,
  else (no life, or `ended`) from the start versions (AD-13).

Both need a session (`401 not_logged_in`). Nothing here logs more than `user_id` and the
disclosure's id (as `content_id`, NFR-3).
"""

import logging
from typing import Any

from fastapi import APIRouter, Request
from pydantic import BaseModel, ConfigDict
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert

from app.shared.api.auth import CurrentSession
from app.shared.api.deps import AppSettings
from app.shared.api.errors import AppError, ErrorCode, ErrorEnvelope
from app.shared.engine.content_model import (
    ContentIdMissing,
    ContentSet,
    DisclosureId,
    LibraryVersion,
    disclosure_text,
)
from app.shared.persistence.db import DbSession
from app.shared.persistence.game import start_versions
from app.shared.persistence.models import Playthrough, SeenDisclosure

logger = logging.getLogger("app.disclosures")

# A life whose pinned library «Om tallene» shows; an `ended` one shows the start versions.
PINNED_STATUSES = ("active", "completed")


class SeenRequest(BaseModel):
    """Required. Strict: a JSON `null`, another type or an id outside `D1`-`D26` is
    `422 invalid_input` with the field."""

    model_config = ConfigDict(strict=True)

    disclosure_id: DisclosureId


class DisclosurePageItem(BaseModel):
    """One row of «Om tallene»: the D-number, its short title and its text."""

    id: str
    title: str
    text: str


class DisclosurePageGroup(BaseModel):
    """One theme of «Om tallene», with its rows in order."""

    name: str
    items: list[DisclosurePageItem]


class DisclosurePage(BaseModel):
    """«Om tallene» (surface 27): every disclosure, grouped by theme."""

    groups: list[DisclosurePageGroup]


def disclosure_page(library: LibraryVersion) -> DisclosurePage:
    """Every disclosure of `library`, in its `disclosure_groups` order."""
    return DisclosurePage(
        groups=[
            DisclosurePageGroup(
                name=group.name,
                items=[
                    DisclosurePageItem(
                        id=item.id,
                        title=item.title,
                        text=disclosure_text(library, item.id),
                    )
                    for item in group.items
                ],
            )
            for group in library.lists.disclosure_groups
        ]
    )


NOT_LOGGED_IN: dict[int | str, dict[str, Any]] = {
    401: {"model": ErrorEnvelope, "description": "`not_logged_in`: no valid session."},
    500: {"model": ErrorEnvelope, "description": "`internal_error`."},
}


def build_disclosure_router() -> APIRouter:
    router = APIRouter(prefix="/api", tags=["disclosures"])

    @router.post(
        "/disclosures/seen",
        status_code=204,
        responses={
            **NOT_LOGGED_IN,
            422: {
                "model": ErrorEnvelope,
                "description": "`invalid_input`: `disclosure_id` is missing, of another type "
                "or not one of `D1`-`D26`.",
            },
        },
    )
    async def mark_seen(body: SeenRequest, session: CurrentSession, db: DbSession) -> None:
        """Mark a «Forenklet» disclosure as seen for the account (FR-40). Idempotent."""
        # Returns None, never a Response, so a cookie the session check re-issued still
        # reaches the client (AD-10).
        await db.execute(
            insert(SeenDisclosure)
            .values(user_id=session.user_id, disclosure_id=body.disclosure_id)
            .on_conflict_do_nothing(index_elements=["user_id", "disclosure_id"])
        )
        logger.info(
            "disclosure seen",
            extra={"user_id": str(session.user_id), "content_id": body.disclosure_id},
        )

    @router.get("/disclosures", responses=NOT_LOGGED_IN)
    async def get_disclosures(
        request: Request, session: CurrentSession, db: DbSession, settings: AppSettings
    ) -> DisclosurePage:
        """«Om tallene»: all 26 disclosures from the shown playthrough's library (AD-13)."""
        content: ContentSet = request.app.state.content
        row = (
            await db.execute(
                select(Playthrough.status, Playthrough.library_version).where(
                    Playthrough.user_id == session.user_id
                )
            )
        ).first()
        if row is not None and row.status in PINNED_STATUSES:
            name = row.library_version
        else:
            versions = start_versions(content, settings)
            if versions is None:
                code = ErrorCode.internal_error
                logger.error("no play library loaded", extra={"code": code.value})
                raise AppError(ErrorCode.internal_error, 500)
            name = versions[0]
        library = content.libraries.get(name)
        if library is None:
            # The middleware logs it, as for a game view (shared/engine/view.py).
            raise ContentIdMissing("library", name, name)
        return disclosure_page(library)

    return router
