"""Story 6.6: each real library has exactly one message per employer answer, so every
offer `work` makes arrives with its text (the proposers take the lowest id)."""

import pytest

from app.shared.content.loader import load_content
from app.shared.content.paths import CONTENT_ROOT
from app.shared.engine.content_model import EMPLOYER_ANSWERS, EmployerArrival
from tests.content_fixtures import EFFECTS


@pytest.mark.parametrize("version", ["v1", "test-v1"])
def test_every_employer_answer_has_exactly_one_message(version: str) -> None:
    library = load_content(CONTENT_ROOT, EFFECTS).libraries[version]
    answers = [
        message.arrival.answer
        for message in library.messages.values()
        if isinstance(message.arrival, EmployerArrival)
    ]
    assert sorted(answers) == sorted(EMPLOYER_ANSWERS)
