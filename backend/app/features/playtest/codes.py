"""Reading the tester-code file (FR-50): pure, no database.

The file is UTF-8 CSV with two columns, `email,code`. An optional first row
`email,code` (any case) is a header; blank lines are ignored and a leading BOM is
accepted. Every problem names its line number only, never the address or the code
(NFR-3), and any problem refuses the whole file.
"""

import csv
import io
import unicodedata

from app.shared.api.email import is_valid_email, normalize_email

HEADER = ("email", "code")
BOM = "\ufeff"


class CodeFileError(Exception):
    """The file is refused. Each problem is `line N: ...`, with no address or code."""

    def __init__(self, problems: tuple[str, ...]) -> None:
        super().__init__(f"{len(problems)} problem(s) in the tester-code file")
        self.problems = problems


def _code_ok(code: str) -> bool:
    return bool(code) and not any(
        char.isspace() or unicodedata.category(char).startswith("C") for char in code
    )


def _blank(row: list[str]) -> bool:
    return not row or (len(row) == 1 and not row[0].strip())


def parse_codes(text: str) -> dict[str, str]:
    """Returns {normalized address: code} in file order, or raises `CodeFileError`."""
    reader = csv.reader(io.StringIO(text.removeprefix(BOM), newline=""))
    codes: dict[str, str] = {}
    address_line: dict[str, int] = {}
    code_line: dict[str, int] = {}
    problems: list[str] = []
    first = True
    try:
        for row in reader:
            line = reader.line_num
            if _blank(row):
                continue
            if first:
                first = False
                if tuple(field.strip().lower() for field in row) == HEADER:
                    continue
            if len(row) != 2:
                problems.append(f"line {line}: expected 2 columns, found {len(row)}")
                continue
            address = normalize_email(row[0])
            code = row[1].strip()
            if not is_valid_email(address):
                problems.append(f"line {line}: invalid email address")
            elif address in address_line:
                problems.append(f"line {line}: address repeats line {address_line[address]}")
            else:
                address_line[address] = line
            if not code:
                problems.append(f"line {line}: empty code")
            elif not _code_ok(code):
                problems.append(f"line {line}: code has whitespace or control characters")
            elif code in code_line:
                # Exact comparison, case included, as the UNIQUE constraint does.
                problems.append(f"line {line}: code repeats line {code_line[code]}")
            else:
                code_line[code] = line
            codes[address] = code
    except csv.Error:
        problems.append(f"line {reader.line_num}: not valid CSV")
    if problems:
        raise CodeFileError(tuple(problems))
    return codes
