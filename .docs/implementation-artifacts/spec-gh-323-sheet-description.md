---
title: 'GH-323: a sheet reads its body text when it opens'
type: 'bugfix'
created: '2026-12-09'
status: 'done'
route: 'oneshot'
review_loop_iteration: 0
context: []
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** In the manual check of Story 3.2 (macOS, VoiceOver), opening a sheet read only its title and the first button, not its body text: the interest sheet's calculation, the wellbeing explanation, the delete warning. `Sheet` sets `aria-labelledby` on the `<dialog>` but no `aria-describedby`, and `showModal()` moves focus to the × button, so the text is only reached if the player moves the VoiceOver cursor themselves (#323, NFR-2, WCAG 1.3.1 and 4.1.2; EXPERIENCE: Sheet).

**Approach:** `Sheet` takes an optional `describedBy` id (the same name `LockedButton` uses) and puts it in `aria-describedby` on the dialog. Each sheet whose text matters points it at that text. Information sheets point at all their body text except the buttons, confirm sheets at the warning, and form sheets get nothing, since their fields have labels. EXPERIENCE's Sheet row says this.

</frozen-after-approval>

## Implementation Notes

- Sheets on `main`: `InterestSheet` (intro, calculation, pointer and BSU line, each with its own id), `WellbeingTile` (`info_body`), `DeleteAccountSheet` (the warning `<p>`), `MenuActions` «Logge ut på alle enheter?» (the `<p>`). `ChangePasswordSheet` and `NicknameSheet` are forms with labelled fields and get no description.
- `BsuWithdrawSheet` is only on `story/3.2-bsu` (#307). It gets its `describedBy` in #307 after this merges (noted on #307).
- `describedBy` takes a space-separated id list, as `aria-describedby` does. `InterestSheet` gives each of its four text elements an id instead of wrapping them in a new `div`, so the sheet's layout and spacing stay as they are. `display: contents` was not used: some browsers drop such an element from the accessibility tree.
- jsdom computes the interest sheet's description with a space between the list items («9 500 kr × 2,87 % …»), so the lines are read apart, not run together.
- Tests: `Sheet.test.tsx` (described by the named text; no `aria-describedby` without the prop), plus a `toHaveAccessibleDescription` check in `Hub.test.tsx` (interest sheet), `WellbeingTile.test.tsx`, and `MenuActions.test.tsx` (log out everywhere, delete user).
- Source updated: EXPERIENCE's Sheet row (component behaviour table).
- Checks: frontend `lint`, `format:check`, `typecheck` and `test` (538 passed) are green. No e2e or backend change.
- IDs: NFR-2, UX-DR32 (Sheet), UX-DR16 (interest sheet), AD-19; EXPERIENCE «Sheet».
- After review: `describedBy` is documented as one id or a list, the Sheet test uses a two-id list, `InterestSheet` passes `describedBy` only while a sheet is shown, EXPERIENCE's wording covers a confirm sheet with a form, and `manual-checks.md` has a screen-reader row for #323, since jsdom can't prove what VoiceOver reads.

## Review Triage Log

Blind Hunter, one pass.

| # | Finding | Verdict | Evidence | Route |
|---|---|---|---|---|
| 1 | Only checked in jsdom, not in a screen reader | medium | `toHaveAccessibleDescription` proves the ARIA, not what VoiceOver announces on `showModal()` | patch: grouped with 2 |
| 2 | `manual-checks.md` has no row to re-check the sheets | medium | The NFR-2 record (AD-20) is where a person re-checks it | patch: row added |
| 3 | «Noted on #307» but no note exists | medium | True at review time | patch: note posted on #307 |
| 4 | Spec contradicts itself on InterestSheet's `div` | low | First note said «wrapped in one `div`» | patch |
| 5 | Sheet test doesn't cover an id list | low | Test used one wrapping `div` | patch: two ids |
| 6 | JSDoc says a single id | low | The prop takes a list | patch |
| 7 | EXPERIENCE rule ambiguous for «Slette brukeren?» | low | That sheet is a form and a confirm | patch: wording |
| 8 | InterestSheet points at missing ids while closed | low | Elements render only when `sheet` is set; a closed dialog is out of the a11y tree, but the fix is one condition | patch |
| 9 | UX-DR32 and `context` missing | low | The frozen Intent can't change; IDs go in these notes and the PR | patch: notes |
| 10 | Frontmatter stale, spec untracked | false | This step sets `done` and commits the spec with the code | reject |
| 11 | No test that the form sheets lack a description | low | Rare to regress; the generic Sheet test covers it | reject |
| 12 | Error notices in sheets not announced | false | `DeleteAccountSheet`, `ChangePasswordSheet` and `NicknameSheet` call `announce()` on failure | reject |
