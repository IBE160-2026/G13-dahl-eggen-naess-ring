"""Reading the tester-code file (FR-50), without a database."""

import pytest

from app.features.playtest.codes import CodeFileError, parse_codes


def _problems(text: str) -> tuple[str, ...]:
    with pytest.raises(CodeFileError) as caught:
        parse_codes(text)
    return caught.value.problems


def test_rows_are_normalized_and_kept_in_order() -> None:
    text = " Ola@Eks.NO , A1 \nkari.nord+x@eks.no,B1\n"
    assert parse_codes(text) == {"ola@eks.no": "A1", "kari.nord+x@eks.no": "B1"}


@pytest.mark.parametrize("header", ["email,code", "EMAIL,Code", " email , code "])
def test_an_optional_first_row_header_is_skipped(header: str) -> None:
    assert parse_codes(f"{header}\nola@eks.no,A1\n") == {"ola@eks.no": "A1"}


def test_the_header_only_counts_as_the_first_row() -> None:
    assert _problems("ola@eks.no,A1\nemail,code\n") == ("line 2: invalid email address",)


def test_blank_lines_a_bom_and_crlf_are_accepted() -> None:
    text = "\ufeffemail,code\r\n\r\nola@eks.no,A1\r\n   \r\nkari@eks.no,B1"
    assert parse_codes(text) == {"ola@eks.no": "A1", "kari@eks.no": "B1"}


def test_quoted_fields_work() -> None:
    assert parse_codes('"ola@eks.no","A,1"\n') == {"ola@eks.no": "A,1"}


def test_an_empty_list_is_allowed() -> None:
    assert parse_codes("") == {}
    assert parse_codes("email,code\n\n") == {}


def test_codes_compare_exactly_case_included() -> None:
    assert parse_codes("ola@eks.no,abc\nkari@eks.no,ABC\n") == {
        "ola@eks.no": "abc",
        "kari@eks.no": "ABC",
    }


@pytest.mark.parametrize(
    ("text", "problems"),
    [
        ("ola@eks.no,A1\nOLA@eks.no ,B1\n", ("line 2: address repeats line 1",)),
        ("ola@eks.no,A1\nkari@eks.no, A1\n", ("line 2: code repeats line 1",)),
        ("ola@,A1\n", ("line 1: invalid email address",)),
        ("ola@eks.no,  \n", ("line 1: empty code",)),
        ("ola@eks.no,A 1\n", ("line 1: code has whitespace or control characters",)),
        ("ola@eks.no,A\x001\n", ("line 1: code has whitespace or control characters",)),
        ("ola@eks.no\n", ("line 1: expected 2 columns, found 1",)),
        ("ola@eks.no,A1,x\n", ("line 1: expected 2 columns, found 3",)),
    ],
)
def test_a_bad_line_refuses_the_file(text: str, problems: tuple[str, ...]) -> None:
    assert _problems(text) == problems


def test_every_problem_is_listed_by_line_without_address_or_code() -> None:
    text = "email,code\nola@eks.no,HEMMELIG\nikke-en-adresse,KODE2\nola@eks.no,HEMMELIG\n"
    problems = _problems(text)
    assert problems == (
        "line 3: invalid email address",
        "line 4: address repeats line 2",
        "line 4: code repeats line 2",
    )
    for secret in ("ola", "ikke-en-adresse", "HEMMELIG", "KODE2"):
        assert not [p for p in problems if secret in p]
