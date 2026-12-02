"""The one email module (AD-11). It picks one sender at startup:

- `RESEND_API_KEY` set: Resend, through `send_async`. `reset_by` is `email`, and only
  this sender counts toward the daily cap (`RESET_DAILY_CAP`, AD-10).
- `local`/`ci` without a key: the mock. It writes one log line, `[email:mock]`, with the
  rendered email, so a reset works locally with no email service (NFR-6). That line is
  the one log line allowed to hold an address and a link (NFR-3).
- `playtest` without a key: the null sender. It sends nothing and logs only the template
  name and `user_id`. `reset_by` is `team`: the team prints links with the CLI (NFR-11).

Every sender renders the same Jinja2 text template and reports whether the email was
accepted. A failure is logged with `code` and `user_id` only.
"""

import logging
import uuid
from pathlib import Path
from typing import Any, Protocol

import resend
from jinja2 import Environment, FileSystemLoader, StrictUndefined

from app.settings import Settings
from app.shared.api.errors import ResetBy

logger = logging.getLogger("app.email")

RESET_TEMPLATE = "reset_link.txt.j2"
SUBJECTS = {RESET_TEMPLATE: "Lag nytt passord i LifeMode"}
MOCK_MARK = "[email:mock]"
SEND_FAILED = "email_failed"

_templates = Environment(
    loader=FileSystemLoader(Path(__file__).parent / "templates"),
    autoescape=False,  # plain text; nothing here is HTML
    undefined=StrictUndefined,
    keep_trailing_newline=True,
)


def render(template: str, context: dict[str, Any]) -> str:
    return _templates.get_template(template).render(**context)


class EmailSender(Protocol):
    reset_by: ResetBy
    # True only for the sender whose emails cost: Resend. The daily cap applies to it.
    capped: bool

    async def send(
        self, template: str, *, to: str, user_id: uuid.UUID, context: dict[str, Any]
    ) -> bool:
        """Renders and sends one email; True when it was accepted."""
        ...


class ResendSender:
    reset_by: ResetBy = "email"
    capped = True

    def __init__(self, api_key: str, email_from: str) -> None:
        resend.api_key = api_key
        self._from = email_from

    async def send(
        self, template: str, *, to: str, user_id: uuid.UUID, context: dict[str, Any]
    ) -> bool:
        try:
            body = render(template, context)
            await resend.Emails.send_async(
                {"from": self._from, "to": [to], "subject": SUBJECTS[template], "text": body}
            )
        except Exception:
            # The error's text may hold the address, so only the code is logged (NFR-3).
            logger.warning(
                "email not accepted", extra={"code": SEND_FAILED, "user_id": str(user_id)}
            )
            return False
        logger.info("email sent", extra={"template": template, "user_id": str(user_id)})
        return True


class MockSender:
    reset_by: ResetBy = "email"
    capped = False

    async def send(
        self, template: str, *, to: str, user_id: uuid.UUID, context: dict[str, Any]
    ) -> bool:
        body = render(template, context)
        logger.info(f"{MOCK_MARK} Til: {to}\nEmne: {SUBJECTS[template]}\n\n{body}")
        return True


class NullSender:
    reset_by: ResetBy = "team"
    capped = False

    async def send(
        self, template: str, *, to: str, user_id: uuid.UUID, context: dict[str, Any]
    ) -> bool:
        logger.info("email not sent", extra={"template": template, "user_id": str(user_id)})
        return False


def pick_sender(settings: Settings) -> EmailSender:
    """Resend by key, else the mock in `local`/`ci` and the null sender elsewhere (AD-11)."""
    if settings.resend_api_key:
        return ResendSender(settings.resend_api_key, settings.email_from)
    if settings.app_env in ("local", "ci"):
        return MockSender()
    return NullSender()
