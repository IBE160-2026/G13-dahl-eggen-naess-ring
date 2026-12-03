"""The sign-up guard (FR-50, AD-15): only listed addresses may sign up.

Sign-up runs it while PLAYTEST_RECORDS is on, in the request transaction, after
validation and bcrypt and before the email-in-use check, so an unlisted address
never learns whether it has a user. `FOR SHARE` holds the row until sign-up
commits, so a reload that removes the address waits for it.
"""

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.features.playtest.models import TesterCode
from app.shared.api.errors import AppError, ErrorCode, FieldCode, FieldError


async def sign_up_guard(session: AsyncSession, normalized_email: str) -> AppError | None:
    listed = await session.scalar(
        select(TesterCode.normalized_address)
        .where(TesterCode.normalized_address == normalized_email)
        .with_for_update(read=True)
    )
    if listed is None:
        field = FieldError(field="email", code=FieldCode.sign_up_closed)
        return AppError(ErrorCode.sign_up_closed, 403, [field])
    return None
