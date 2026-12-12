"""Every test the NFR-7 coverage table names still exists (NFR-7, Story 10.4, #486).

`frontend/e2e/nfr-7-coverage.md` maps each NFR-7 case to its test by name, so a renamed or
deleted test would silently break a row. This test reads the table's Test column and checks
every reference: a pytest node id against what pytest itself collects from the named files
(parameter ids included), and a Vitest or Playwright test by its title in the named file.
Collection runs no fixtures, so no database is needed.

What the Test cell may hold, in order:
- `tests/x.py::test_a` or `tests/x.py::test_a[9]` (or `tests/x.py::TestC::test_a`): a pytest
  test, its path from `backend/`; without `[...]`, any of its parameters will do;
- `::test_b`: another test in the same file as the reference before it;
- `[3]`: another parameter of the test before it;
- `frontend/....test.ts` followed by «title»: a Vitest or Playwright test, the first argument
  of an `it(` or `test(` call (not `.skip` or `.todo`, and not in a comment). A title with
  «» of its own is written as is: ««Året ›» opens the year»; the title runs to the » that
  closes its first «, so its own «» must pair up;
- any other code (`state`, `null`) and text is prose and ignored. Code that looks like a path
  but is none of the above makes the row unreadable.

The rows are numbered 1..N in order through the file, so a deleted row is named too. In a
table whose header has `#` and `Test`, every row but the `---` line must start with its
number; one that doesn't (empty, `★`, `TBD`) is named as unreadable.
"""

import os
import re
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
ROOT = BACKEND.parent
TABLE = ROOT / "frontend" / "e2e" / "nfr-7-coverage.md"

_SEPARATOR = re.compile(r":?-+:?")
# A JS string (kept) or a comment (blanked) in a test file.
_JS_STRING_OR_COMMENT = re.compile(
    r"(\"(?:\\.|[^\"\\\n])*\"|'(?:\\.|[^'\\\n])*'|`(?:\\.|[^`\\])*`)|//[^\n]*|/\*.*?\*/",
    re.S,
)
_NODE = re.compile(r"([\w./-]+\.py)::(\w+(?:::\w+)*)(\[.+\])?")
_SAME_FILE = re.compile(r"::(\w+(?:::\w+)*)(\[.+\])?")
_PARAMETER = re.compile(r"\[.+\]")
_FRONTEND = re.compile(r"frontend/[\w./-]+\.(?:ts|tsx)")
_PATH_LIKE = re.compile(r"/|::|\.(?:py|ts|tsx|js)$")
_FIRST_NUMBER = re.compile(r"\d+")


@dataclass(frozen=True)
class PytestRef:
    row: int
    node: str  # `file::test` (any parameter) or `file::test[id]` (that one)

    @property
    def file(self) -> str:
        return self.node.split("::", 1)[0]


@dataclass(frozen=True)
class FrontendRef:
    row: int
    file: str  # from the repo root
    title: str


Ref = PytestRef | FrontendRef


def _tokens(cell: str) -> list[tuple[str | None, str | None]]:
    """The cell's code spans as (code, None) and «titles» as (None, title), in order. A title
    runs to the » that closes its first «, so «» inside it pair up; an unclosed « is
    (None, None)."""
    tokens: list[tuple[str | None, str | None]] = []
    i = 0
    while i < len(cell):
        if cell[i] == "`":
            end = cell.find("`", i + 1)
            if end == -1:
                break
            if end > i + 1:
                tokens.append((cell[i + 1 : end], None))
            i = end + 1
        elif cell[i] == "«":
            depth, end = 0, -1
            for j in range(i, len(cell)):
                depth += {"«": 1, "»": -1}.get(cell[j], 0)
                if depth == 0:
                    end = j
                    break
            if end == -1:
                tokens.append((None, None))
                break
            tokens.append((None, cell[i + 1 : end]))
            i = end + 1
        else:
            i += 1
    return tokens


def _parse_cell(row: int, cell: str) -> tuple[list[Ref], list[str]]:
    refs: list[Ref] = []
    problems: list[str] = []
    last_file: str | None = None
    last_test: str | None = None
    pending_frontend: str | None = None

    def unreadable(why: str) -> None:
        problems.append(f"row {row}: unreadable: {why}")

    for code, title in _tokens(cell):
        if code is None and title is None:
            unreadable("a «title» with no closing »")
            continue
        if title is not None:
            if pending_frontend is not None:
                refs.append(FrontendRef(row, pending_frontend, title))
                pending_frontend = None
            continue
        assert code is not None
        if pending_frontend is not None:
            unreadable(f"`{pending_frontend}` has no «title» after it")
            pending_frontend = None
        if node := _NODE.fullmatch(code):
            last_file, last_test = node.group(1), f"{node.group(1)}::{node.group(2)}"
            refs.append(PytestRef(row, code))
        elif node := _SAME_FILE.fullmatch(code):
            if last_file is None:
                unreadable(f"`{code}` with no file before it in the cell")
                continue
            last_test = f"{last_file}::{node.group(1)}"
            refs.append(PytestRef(row, f"{last_file}{code}"))
        elif _PARAMETER.fullmatch(code):
            if last_test is None:
                unreadable(f"`{code}` with no test before it in the cell")
                continue
            refs.append(PytestRef(row, f"{last_test}{code}"))
        elif _FRONTEND.fullmatch(code):
            pending_frontend = code
        elif _PATH_LIKE.search(code):
            unreadable(f"`{code}` is neither a pytest node id nor a frontend test file")
    if pending_frontend is not None:
        unreadable(f"`{pending_frontend}` has no «title» after it")
    if not refs and not problems:
        problems.append(f"row {row}: names no test")
    return refs, problems


def parse_table(text: str) -> tuple[list[Ref], list[str]]:
    """The references in every numbered row's Test cell, and the rows that can't be read or
    aren't numbered 1..N in order."""
    refs: list[Ref] = []
    problems: list[str] = []
    test_column: int | None = None
    expected = 1
    for line in text.splitlines():
        if not line.lstrip().startswith("|"):
            test_column = None
            continue
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if cells[0] == "#":
            test_column = cells.index("Test") if "Test" in cells else None
            continue
        if all(_SEPARATOR.fullmatch(cell) for cell in cells):
            continue
        number = _FIRST_NUMBER.search(cells[0])
        if number is None:
            if test_column is not None:
                problems.append(
                    f"a row after row {expected - 1}: unreadable: its first cell "
                    f"`{cells[0]}` isn't a row number"
                )
            continue
        row = int(number.group())
        if not cells[0].isdigit():
            problems.append(f"row {row}: unreadable: its number `{cells[0]}` isn't a plain number")
        elif row != expected:
            problems.append(f"row {row}: out of order, expected row {expected}")
        expected = row + 1
        if test_column is None or test_column >= len(cells):
            problems.append(f"row {row}: unreadable: its table has no Test column")
            continue
        row_refs, row_problems = _parse_cell(row, cells[test_column])
        refs += row_refs
        problems += row_problems
    return refs, problems


def _titled(title: str) -> re.Pattern[str]:
    """`it(` or `test(` with `title` as its first argument; one modifier such as `.only` is
    allowed; `.skip` and `.todo` (that test doesn't run) and `test.describe` (a group) are not."""
    return re.compile(
        r"(?<![\w.])(?:it|test)(?:\.(?!skip\b|todo\b|describe\b)\w+)?\(\s*(['\"`])"
        + re.escape(title)
        + r"\1"
    )


def _without_comments(source: str) -> str:
    """`source` with its `//` and `/* */` comments blanked; strings are kept as they are, so a
    `//` inside one is no comment."""
    return _JS_STRING_OR_COMMENT.sub(lambda match: match.group(1) or " ", source)


def check(refs: list[Ref], collected: set[str], backend: Path, root: Path) -> list[str]:
    """One line per reference whose file or test is gone."""
    missing: list[str] = []
    for ref in refs:
        if isinstance(ref, FrontendRef):
            path = root / ref.file
            if not path.is_file():
                missing.append(f"row {ref.row}: {ref.file} does not exist («{ref.title}»)")
            elif not _titled(ref.title).search(_without_comments(path.read_text(encoding="utf-8"))):
                missing.append(f"row {ref.row}: {ref.file} has no test «{ref.title}»")
        elif not (backend / ref.file).is_file():
            missing.append(f"row {ref.row}: {ref.file} does not exist ({ref.node})")
        elif "[" in ref.node.split("::", 1)[1]:
            if ref.node not in collected:
                missing.append(f"row {ref.row}: {ref.node} is not collected")
        elif not any(node == ref.node or node.startswith(f"{ref.node}[") for node in collected):
            missing.append(f"row {ref.row}: {ref.node} is not collected")
    return missing


def collect(files: list[str]) -> tuple[set[str], str]:
    """The node ids pytest collects from `files` (paths from `backend/`), and its output."""
    if not files:
        return set(), ""
    env = {key: value for key, value in os.environ.items() if not key.startswith("PYTEST_")}
    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "pytest",
            "--collect-only",
            "-q",
            "-p",
            "no:cacheprovider",
            "--continue-on-collection-errors",
            *files,
        ],
        cwd=BACKEND,
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=300,
        check=False,
    )
    output = result.stdout + result.stderr
    nodes = {line.strip() for line in result.stdout.splitlines() if "::" in line}
    return nodes, output if result.returncode != 0 else ""


def test_every_test_the_nfr7_table_names_exists() -> None:
    refs, problems = parse_table(TABLE.read_text(encoding="utf-8"))
    assert refs, f"no references found in {TABLE}"
    files = sorted(
        {ref.file for ref in refs if isinstance(ref, PytestRef) and (BACKEND / ref.file).is_file()}
    )
    collected, errors = collect(files)
    missing = check(refs, collected, BACKEND, ROOT)
    report = "\n".join(problems + missing)
    if errors:
        report += f"\n\npytest --collect-only did not finish cleanly:\n{errors[-3000:]}"
    assert not problems and not missing, f"{TABLE.name}:\n{report}"


# --- the parser and the check on made-up rows -------------------------------------------------

HEADER = "| # | Case | Test | Level |\n| --- | --- | --- | --- |\n"


def _parse(*rows: str) -> tuple[list[Ref], list[str]]:
    return parse_table(HEADER + "\n".join(rows) + "\n")


def test_a_full_node_id_and_a_bare_function_are_read_as_named() -> None:
    refs, problems = _parse(
        "| 1 | a | ★ `tests/x.py::test_a[9]` | API |",
        "| 2 | b | `app/f/tests/test_y.py::test_b` (see note 1) | Engine |",
        "| 3 | c | `tests/x.py::TestC::test_c[1]` | API |",
    )
    assert problems == []
    assert refs == [
        PytestRef(1, "tests/x.py::test_a[9]"),
        PytestRef(2, "app/f/tests/test_y.py::test_b"),
        PytestRef(3, "tests/x.py::TestC::test_c[1]"),
    ]


def test_a_continuation_takes_the_file_and_a_parameter_the_test_before_it() -> None:
    refs, problems = _parse(
        "| 1 | c | `tests/x.py::test_a[1]` and `[3]`; also `::test_b` and `[q]`, "
        "`::TestC::test_c` and `[2]` | API |"
    )
    assert problems == []
    assert refs == [
        PytestRef(1, "tests/x.py::test_a[1]"),
        PytestRef(1, "tests/x.py::test_a[3]"),
        PytestRef(1, "tests/x.py::test_b"),
        PytestRef(1, "tests/x.py::test_b[q]"),
        PytestRef(1, "tests/x.py::TestC::test_c"),
        PytestRef(1, "tests/x.py::TestC::test_c[2]"),
    ]


def test_a_continuation_with_nothing_before_it_is_unreadable() -> None:
    _, problems = _parse("| 1 | d | `::test_b` | API |", "| 2 | e | `[3]` | API |")
    assert problems == [
        "row 1: unreadable: `::test_b` with no file before it in the cell",
        "row 2: unreadable: `[3]` with no test before it in the cell",
    ]


def test_a_frontend_file_takes_the_title_after_it_and_prose_is_ignored() -> None:
    refs, problems = _parse(
        "| 1 | f | `tests/x.py::test_a[null]` (`state` is `null`); «not a title»: "
        "`frontend/src/a.test.ts`, «a refusal never touches the store» (Vitest) | API |"
    )
    assert problems == []
    assert refs == [
        PytestRef(1, "tests/x.py::test_a[null]"),
        FrontendRef(1, "frontend/src/a.test.ts", "a refusal never touches the store"),
    ]


def test_a_frontend_file_without_a_title_or_an_unknown_path_is_unreadable() -> None:
    _, problems = _parse(
        "| 1 | g | `frontend/src/a.test.ts` (Vitest) | API |",
        "| 2 | h | `frontend/src/a.test.ts` `tests/x.py::test_a` «late» | API |",
        "| 3 | i | `tests/game_api/support.py` | API |",
    )
    assert problems == [
        "row 1: unreadable: `frontend/src/a.test.ts` has no «title» after it",
        "row 2: unreadable: `frontend/src/a.test.ts` has no «title» after it",
        "row 3: unreadable: `tests/game_api/support.py` is neither a pytest node id nor a "
        "frontend test file",
    ]


def test_a_row_with_no_test_is_named() -> None:
    refs, problems = _parse("| 1 | j | to do | API |", "| 2 | k | `state` | API |")
    assert refs == []
    assert problems == ["row 1: names no test", "row 2: names no test"]


def test_a_gap_a_duplicate_or_a_number_that_isnt_plain_is_named() -> None:
    _, problems = _parse(
        "| 1 | a | `tests/x.py::test_a` | API |",
        "| 3 | b | `tests/x.py::test_a` | API |",
        "| 3 | c | `tests/x.py::test_a` | API |",
        "| 4a | d | `tests/x.py::test_a` | API |",
        "| **5** | e | `tests/x.py::test_a` | API |",
        "| 6 | f | `tests/x.py::test_a` | API |",
    )
    assert problems == [
        "row 3: out of order, expected row 2",
        "row 3: out of order, expected row 4",
        "row 4: unreadable: its number `4a` isn't a plain number",
        "row 5: unreadable: its number `**5**` isn't a plain number",
    ]


def test_a_row_whose_first_cell_isnt_a_number_is_unreadable() -> None:
    _, problems = _parse(
        "| 1 | a | `tests/x.py::test_a` | API |",
        "|     | b | `tests/x.py::test_b` | API |",
        "| ★ | c | `tests/x.py::test_c` | API |",
        "| TBD | d | `tests/x.py::test_d` | API |",
        "| 2 | e | `tests/x.py::test_e` | API |",
    )
    assert problems == [
        "a row after row 1: unreadable: its first cell `` isn't a row number",
        "a row after row 1: unreadable: its first cell `★` isn't a row number",
        "a row after row 1: unreadable: its first cell `TBD` isn't a row number",
    ]


def test_a_title_with_its_own_guillemets_is_read_whole() -> None:
    refs, problems = _parse(
        "| 1 | a | `frontend/e2e/aaret.spec.ts` ««Året ›» opens the year» (Playwright); "
        "`frontend/src/b.test.ts` «says «nei» then «ja»», «prose» | API |",
        "| 2 | b | `frontend/src/b.test.ts` «unclosed «title» | API |",
    )
    assert refs == [
        FrontendRef(1, "frontend/e2e/aaret.spec.ts", "«Året ›» opens the year"),
        FrontendRef(1, "frontend/src/b.test.ts", "says «nei» then «ja»"),
    ]
    assert problems == [
        "row 2: unreadable: a «title» with no closing »",
        "row 2: unreadable: `frontend/src/b.test.ts` has no «title» after it",
    ]


def test_a_table_with_no_test_column_is_unreadable() -> None:
    refs, problems = parse_table(
        "| # | Case | Level |\n| --- | --- | --- |\n| 1 | a `tests/x.py::test_a` | API |\n"
    )
    assert refs == []
    assert problems == ["row 1: unreadable: its table has no Test column"]


def test_a_renamed_or_deleted_test_fails_naming_the_row_and_the_reference(
    tmp_path: Path,
) -> None:
    backend = tmp_path / "backend"
    (backend / "tests").mkdir(parents=True)
    (backend / "tests" / "x.py").write_text("", encoding="utf-8")
    (tmp_path / "frontend").mkdir()
    (tmp_path / "frontend" / "a.test.ts").write_text(
        'describe("a group", () => {\n'
        '  it("kept", () => {});\n'
        "  it.only(`kept too`, () => {});\n"
        "  it.skip('skipped', () => {});\n"
        "  // 'in a comment'\n"
        "  // it('gone', () => {});\n"
        '  /* test("gone too", () => {});\n'
        "  */\n"
        '  it("keeps // in its title", () => {});\n'
        "});\n",
        encoding="utf-8",
    )
    collected = {"tests/x.py::test_new", "tests/x.py::test_p[1]", "tests/x.py::TestC::test_c"}
    refs, _ = _parse(
        "| 1 | l | `tests/x.py::test_new` and `::test_p` and `[1]`; `::TestC::test_c` | API |",
        "| 2 | m | `tests/x.py::test_old` | API |",
        "| 3 | n | `tests/x.py::test_p[2]` | API |",
        "| 4 | o | `tests/gone.py::test_a` | API |",
        "| 5 | p | `frontend/a.test.ts` «kept»; `frontend/a.test.ts` «kept too» | API |",
        "| 6 | q | `frontend/a.test.ts` «renamed» | API |",
        "| 7 | r | `frontend/a.test.ts` «a group»; `frontend/a.test.ts` «skipped» | API |",
        "| 8 | s | `frontend/a.test.ts` «in a comment» | API |",
        "| 9 | t | `frontend/gone.test.ts` «kept» | API |",
        "| 10 | u | `frontend/a.test.ts` «gone»; `frontend/a.test.ts` «gone too» | API |",
        "| 11 | v | `frontend/a.test.ts` «keeps // in its title» | API |",
    )
    assert check(refs, collected, backend, tmp_path) == [
        "row 2: tests/x.py::test_old is not collected",
        "row 3: tests/x.py::test_p[2] is not collected",
        "row 4: tests/gone.py does not exist (tests/gone.py::test_a)",
        "row 6: frontend/a.test.ts has no test «renamed»",
        "row 7: frontend/a.test.ts has no test «a group»",
        "row 7: frontend/a.test.ts has no test «skipped»",
        "row 8: frontend/a.test.ts has no test «in a comment»",
        "row 9: frontend/gone.test.ts does not exist («kept»)",
        "row 10: frontend/a.test.ts has no test «gone»",
        "row 10: frontend/a.test.ts has no test «gone too»",
    ]
