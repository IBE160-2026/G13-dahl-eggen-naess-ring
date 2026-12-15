---
stepsCompleted: [1, 2, 3, 4]
inputDocuments:
  - .docs/planning-artifacts/prds/prd-IBE160-G13-2026-10-22/prd.md
  - .docs/planning-artifacts/architecture/architecture-IBE160-G13-2026-11-09/ARCHITECTURE-SPINE.md
  - .docs/planning-artifacts/ux-designs/ux-IBE160-G13-2026-11-11/DESIGN.md
  - .docs/planning-artifacts/ux-designs/ux-IBE160-G13-2026-11-11/EXPERIENCE.md
  - .docs/planning-artifacts/readiness-review-2026-11-23/report.md
referenceDocuments:
  - .docs/planning-artifacts/prds/prd-IBE160-G13-2026-10-22/addendum.md
  - .docs/planning-artifacts/briefs/brief-Ibe160-prosjektmappe-2026-09-17/addendum.md
  - .docs/planning-artifacts/architecture/architecture-IBE160-G13-2026-11-09/SOLUTION-DESIGN.md
---

# IBE160-G13 (LifeMode) - Epic Breakdown

## Overview

This document provides the complete epic and story breakdown for IBE160-G13 (LifeMode), decomposing the requirements from the PRD, UX Design if it exists, and Architecture requirements into implementable stories.

**How to read the inventory.** Requirement IDs keep the PRD's numbering (FR-1 to FR-58, NFR-1 to NFR-11), because the architecture, UX, worked examples and issues all refer to them. Functional requirements are one table: ID, title, tier (§4.4), epic and the stories that cite them, with the rule itself in the PRD. NFRs, architecture decisions and UX-DRs are tables of the same kind, each linking to its source: the PRD, the architecture spine and the UX documents hold the full detail, and stories cite them. "Rule N" is Rule Set v1 in the brief addendum. "WE N" is worked example N there.

**Not in this breakdown:** FR-35 (visible future opportunities) is left out of the MVP (#115). FR-51 (minigames, the driving game) is V2 (#51); the licences are payment-only (no driving game). F5 (AI fallback) is V2 (A-26).

## Rules for every story

Every story follows these rules, whether or not its own criteria repeat them. Read them before your epic.

**Rule for every story: the game says no the right way (NFR-7, NFR-9).** A story that builds an action also builds every NFR-7 refusal that belongs to it, whether or not its own criteria repeat it (for example selling a moped the player doesn't own, or placing the same one-off shift twice). For each refusal:

- the game is unchanged, the response carries the current progress, and the player sees a short message in plain Norwegian where they could see the action
- it has its own automated test, with `null` and omitted fields tested separately; the five NFR-7 cases that aren't refusals have their own tests too
- it is logged without the email address or the password

The story isn't done until these are in place. Story 10.4 checks NFR-7's whole list against the tests.

**Rule for every story: no link to what isn't built.** A tab, sticker or link shows only when its page exists. The story that builds a page adds the links to it (`/penger` 3.1, `/aaret` 4.2, `/mobil` 5.1, `/plan` 6.1, `/jobb` 6.3).

**Rule for every story: code goes in its slice (AD-21).** A story's code lives in `backend/app/features/<slice>/` and `frontend/src/features/<slice>/` for the slice named on its **Slice** line, plus `shared/` only when the kernel needs it, or when a second slice needs code that already exists (the rule of two: move it to `shared` in that PR, never copy). A story that adds to another slice's surface, such as tax on the year end or crisis options that use shifts, does it through the kernel's extension points (AD-21's table: month-step slots, actions, effect handlers, crisis options, selection proposers, after-action hooks, continue guards, facts, view parts, upcoming costs, shell hooks, and CLI, jobs and seeds), or in the route in `src/app/` that composes the slices. It never imports the other slice and never writes another slice's state section. CI's boundary checks fail otherwise. A story that builds kernel parts names them on a two-part Slice line (`shared (…) + life`), and a story that registers into a point another slice uses names it on an **Extension points** line. A story that adds registrations in another slice's folder (a crisis option, an upcoming cost) names that slice on a **Touches** line; it adds only registrations there, never an import.

| Slice | Epic | Domain |
|---|---|---|
| `account` | 1 | Sign-up, login, logout, password, reset, email, deletion (the `users` and `sessions` tables are kernel) |
| `life` | 2 | The goal and start screens, avatar, pengegave, events and their options, the wellbeing view part |
| `money` | 3 | Accounts, savings, BSU, costs, spending, unexpected expenses, goal progress |
| `year` | 4 | Year end, recap, endings, ending summary, the play-again screen (the start, end-early and play-again actions are kernel) |
| `phone` | 5 | Messages, open options, follow-ups (the age unlock table is kernel) |
| `work` | 6 | Jobs, hours, shifts, wages, tax, month plan, activities |
| `credit` | 7 | Card, consumer loan, family help, card warning, crisis |
| `belongings` | 8 | Moped, licences, room layers |
| `explain` | 9 | «Hvorfor?», «Tidligere valg», «Forenklet», «Om tallene», savings target, upcoming costs |
| `playtest` | 1, 10 | Tester codes and the sign-up guard (1.8), records, export, clean-up |
| `shared` | — | The kernel (AD-21): Stories 1.1, 1.2, 2.1, 2.8, 2.9, 2.10 and 8.11, and the kernel parts of 1.3, 1.4, 1.8, 2.2, 2.3, 2.5, 2.6, 2.7, 3.4, 3.6, 4.1, 4.4, 4.6, 7.2, 7.5 and 9.1-9.3, named on their Slice lines |

**Tiers (PRD §4.4).** Each story has a **Tier** line under its heading, from the PRD's FR overview (§5): Core must be in, Extension is built only if work on it starts before the freeze, and Can be cut goes first when time runs short. Setup, safety and check stories with no FR tier of their own are Core, because the Core stories or an NFR need them.

| Tier | Stories |
|---|---|
| Extension | 1.10, 2.4, 4.2, 4.3, 7.3, 9.2, 9.3 |
| Can be cut | 8.4, 8.5, 9.5 |
| Core | all the others, 9.1 («Hvorfor?») included |

**Rule for every story: keep the spine's conventions and stack.** Every story keeps the pinned versions ([Stack](architecture/architecture-IBE160-G13-2026-11-09/ARCHITECTURE-SPINE.md#stack)) and the [Consistency Conventions](architecture/architecture-IBE160-G13-2026-11-09/ARCHITECTURE-SPINE.md#consistency-conventions) (naming, time, logging, config split, tests, lint and format, review), whether or not its own criteria repeat them.

**Rule for every story: the trace from plan to code stays visible.** Each story is built on its own branch, and its commits and pull request name it: the title starts with `Story X.Y:`, and the PR body lists the FR, NFR, AD and UX-DR IDs the story cites and the issues it depends on. The spec that `bmad-build` writes for the story is committed in `.docs/implementation-artifacts/` with the code. If the build has to differ from the story or its source, the PR says why, and the story and the source (PRD, spine or UX) are updated in the same PR, so the plan and the code never disagree.

## Story index

All 74 stories in build order. The link goes to the story; Tier and Slice are copied from the story's own lines (kernel parts left out, see the story).

**Epic 1: Konto og innlogging**

| Story | Title | Tier | Slice | Blocked by |
|---|---|---|---|---|
| [1.1](#story-11-run-the-app-from-the-readme-with-one-command) | Run the app from the README with one command | Core | `shared` | — |
| [1.2](#story-12-open-the-first-screen-on-any-device) | Open the first screen on any device | Core | `shared` | — |
| [1.3](#story-13-create-a-user) | Create a user | Core | `shared` + `account` | — |
| [1.4](#story-14-log-in-stay-logged-in-and-log-out) | Log in, stay logged in and log out | Core | `shared` + `account` | — |
| [1.5](#story-15-get-a-new-password-with-a-reset-link) | Get a new password with a reset link | Core | `account` | — |
| [1.6](#story-16-change-my-nickname) | Change my nickname | Core | `account` | — |
| [1.7](#story-17-delete-my-user) | Delete my user | Core | `account` | — |
| [1.8](#story-18-let-only-invited-testers-sign-up-in-the-playtest) | Let only invited testers sign up in the playtest | Core | `shared` + `playtest` | — |
| [1.9](#story-19-reach-the-app-in-the-playtest-environment) | Reach the app in the playtest environment | Core | `— (infra)` | — |
| [1.10](#story-110-change-my-password) | Change my password | Extension | `account` | — |

**Epic 2: Start et liv og spill måned for måned**

| Story | Title | Tier | Slice | Blocked by |
|---|---|---|---|---|
| [2.1](#story-21-write-game-figures-and-events-as-checked-yaml) | Write game figures and events as checked YAML | Core | `shared` | — |
| [2.2](#story-22-choose-my-life-goal-and-start-a-life) | Choose my life goal and start a life | Core | `shared` + `life` | — |
| [2.3](#story-23-get-the-pengegave-and-make-my-first-choice) | Get the pengegave and make my first choice | Core | `shared` + `life` | — |
| [2.4](#story-24-pick-my-avatar) | Pick my avatar | Extension | `life` | — |
| [2.5](#story-25-make-a-choice-in-an-event-and-see-what-happened) | Make a choice in an event and see what happened | Core | `shared` + `life` | — |
| [2.6](#story-26-continue-to-the-next-month) | Continue to the next month | Core | `shared` + `life` | — |
| [2.7](#story-27-see-how-im-doing) | See how I'm doing | Core | `shared` + `life` | — |
| [2.8](#story-28-keep-playing-on-a-bad-connection-and-on-another-device) | Keep playing on a bad connection and on another device | Core | `shared` | — |
| [2.9](#story-29-log-in-as-a-seeded-test-player) | Log in as a seeded test player | Core | `shared` | — |
| [2.10](#story-210-see-only-my-own-game) | See only my own game | Core | `shared` | — |

**Epic 3: Pengene i hverdagen**

| Story | Title | Tier | Slice | Blocked by |
|---|---|---|---|---|
| [3.1](#story-31-move-money-to-savings-and-earn-interest) | Move money to savings and earn interest | Core | `money` | — |
| [3.2](#story-32-save-in-a-bsu) | Save in a BSU | Core | `money` | — |
| [3.3](#story-33-pay-my-costs-and-choose-how-much-i-spend) | Pay my costs and choose how much I spend | Core | `money` | — |
| [3.4](#story-34-let-savings-cover-what-the-current-account-cant) | Let savings cover what the current account can't | Core | `shared` + `money` | — |
| [3.5](#story-35-meet-unexpected-expenses) | Meet unexpected expenses | Core | `money` | — |
| [3.6](#story-36-see-how-close-i-am-to-my-life-goal) | See how close I am to my life goal | Core | `shared` + `money` | — |

**Epic 4: Året, slutten og et nytt liv**

| Story | Title | Tier | Slice | Blocked by |
|---|---|---|---|---|
| [4.1](#story-41-close-the-year-in-december) | Close the year in December | Core | `shared` + `year` | — |
| [4.2](#story-42-see-my-year) | See my year | Extension | `year` | — |
| [4.3](#story-43-get-a-recap-when-i-come-back) | Get a recap when I come back | Extension | `year` | — |
| [4.4](#story-44-reach-one-of-four-endings-at-20) | Reach one of four endings at 20 | Core | `shared` + `year` | — |
| [4.5](#story-45-see-the-three-choices-that-mattered-most) | See the three choices that mattered most | Core | `year` | — |
| [4.6](#story-46-start-a-new-life) | Start a new life | Core | `shared` + `year` | — |

**Epic 5: Mobilen og valgene som står åpne**

| Story | Title | Tier | Slice | Blocked by |
|---|---|---|---|---|
| [5.1](#story-51-read-my-messages-on-the-phone) | Read my messages on the phone | Core | `phone` | — |
| [5.2](#story-52-get-the-right-messages-each-month) | Get the right messages each month | Core | `phone` | — |
| [5.3](#story-53-unlock-options-as-i-grow-up) | Unlock options as I grow up | Core | `phone` | — |
| [5.4](#story-54-take-options-that-stay-open-including-the-big-experience) | Take options that stay open, including the big experience | Core | `phone` | — |
| [5.5](#story-55-meet-follow-ups-to-my-earlier-choices) | Meet follow-ups to my earlier choices | Core | `phone` | — |

**Epic 6: Jobb, fritid og månedsplan**

| Story | Title | Tier | Slice | Blocked by |
|---|---|---|---|---|
| [6.1](#story-61-plan-my-free-evenings) | Plan my free evenings | Core | `work` | — |
| [6.2](#story-62-live-my-planned-activities-when-the-month-ends) | Live my planned activities when the month ends | Core | `work` | — |
| [6.3](#story-63-get-a-job-and-earn-a-wage) | Get a job and earn a wage | Core | `work` | — |
| [6.4](#story-64-work-a-summer-job) | Work a summer job | Core | `work` | — |
| [6.5](#story-65-pay-tax-on-my-wages) | Pay tax on my wages | Core | `work` | — |
| [6.6](#story-66-ask-for-more-or-fewer-hours-and-take-extra-shifts) | Ask for more or fewer hours and take extra shifts | Core | `work` | — |
| [6.7](#story-67-take-one-off-shifts) | Take one-off shifts | Core | `work` | — |

**Epic 7: Kort, lån og kriser**

| Story | Title | Tier | Slice | Blocked by |
|---|---|---|---|---|
| [7.1](#story-71-get-a-credit-card-and-choose-how-to-pay-the-bill) | Get a credit card and choose how to pay the bill | Core | `credit` | — |
| [7.2](#story-72-use-the-card-for-purchases) | Use the card for purchases | Core | `shared` + `credit` | — |
| [7.3](#story-73-take-a-consumer-loan) | Take a consumer loan | Extension | `credit` | — |
| [7.4](#story-74-ask-my-family-for-help) | Ask my family for help | Core | `credit` | — |
| [7.5](#story-75-know-before-i-continue-whether-a-crisis-is-coming) | Know before I continue whether a crisis is coming | Core | `shared` + `credit` | — |
| [7.6](#story-76-get-a-card-warning) | Get a card warning | Core | `credit` | — |
| [7.7](#story-77-get-through-a-crisis-month) | Get through a crisis month | Core | `credit` | — |
| [7.8](#story-78-split-my-card-debt-into-a-payment-plan) | Split my card debt into a payment plan | Core | `credit` | — |

**Epic 8: Moped, lappene, rommet og hele innholdet**

| Story | Title | Tier | Slice | Blocked by |
|---|---|---|---|---|
| [8.1](#story-81-see-my-belongings-in-the-room) | See my belongings in the room | Core | `belongings` | — |
| [8.2](#story-82-take-the-moped-licence) | Take the moped licence | Core | `belongings` | — |
| [8.3](#story-83-buy-own-and-sell-a-moped) | Buy, own and sell a moped | Core | `belongings` | — |
| [8.4](#story-84-get-a-moped-as-a-gift) | Get a moped as a gift | Can be cut | `belongings` | — |
| [8.5](#story-85-get-the-car-licence-and-borrow-the-car) | Get the car licence and borrow the car | Can be cut | `belongings` | — |
| [8.6](#story-86-play-the-events-of-year-1-age-15) | Play the events of year 1 (age 15) | Core | `— (content)` | — |
| [8.7](#story-87-play-the-events-of-year-2-age-16) | Play the events of year 2 (age 16) | Core | `— (content)` | — |
| [8.8](#story-88-play-the-events-of-year-3-age-17) | Play the events of year 3 (age 17) | Core | `— (content)` | — |
| [8.9](#story-89-play-the-events-of-year-4-age-18) | Play the events of year 4 (age 18) | Core | `— (content)` | — |
| [8.10](#story-810-play-the-events-of-year-5-age-19) | Play the events of year 5 (age 19) | Core | `— (content)` | — |
| [8.11](#story-811-check-the-content-on-every-pull-request) | Check the content on every pull request | Core | `shared` | — |

**Epic 9: Forstå tallene**

| Story | Title | Tier | Slice | Blocked by |
|---|---|---|---|---|
| [9.1](#story-91-ask-why-something-changed) | Ask why something changed | Core | `shared` + `explain` | — |
| [9.2](#story-92-see-when-an-earlier-choice-comes-back) | See when an earlier choice comes back | Extension | `shared` + `explain` | — |
| [9.3](#story-93-read-what-the-game-simplifies) | Read what the game simplifies | Extension | `shared` + `explain` | — |
| [9.4](#story-94-see-whats-coming-next-month) | See what's coming next month | Core | `explain` | — |
| [9.5](#story-95-pin-a-savings-target-and-see-this-years-activity-spend) | Pin a savings target and see this year's activity spend | Can be cut | `explain` | — |

**Epic 10: Playtesten**

| Story | Title | Tier | Slice | Blocked by |
|---|---|---|---|---|
| [10.1](#story-101-record-what-testers-do) | Record what testers do | Core | `playtest` | — |
| [10.2](#story-102-export-the-records-by-tester-code) | Export the records by tester code | Core | `playtest` | — |
| [10.3](#story-103-freeze-and-tune-the-content-before-the-playtest) | Freeze and tune the content before the playtest | Core | `— (content)` | — |
| [10.4](#story-104-check-devices-accessibility-and-speed-by-hand-before-the-playtest) | Check devices, accessibility and speed by hand before the playtest | Core | `— (manual checks)` | — |
| [10.5](#story-105-log-in-as-a-test-player-close-to-each-ending) | Log in as a test player close to each ending | Core | `year` | — |
| [10.6](#story-106-clean-up-after-the-playtest) | Clean up after the playtest | Core | `playtest` | — |

## Requirements Inventory

### Functional Requirements

One row per FR. The rule itself is in the PRD (§5, each FR's "Consequences (testable)" list) and in the stories' acceptance criteria; this table is the lookup from an FR to its tier, epic and stories. **Stories** are the stories in the FR's epic that cite it, **Also cited in** the stories in other epics that use the rule.

**Account and login (PRD 5.1)**

| FR | Title | Tier | Epic | Stories | Also cited in |
|---|---|---|---|---|---|
| FR-1 | Create user | Core; per-network sign-up limit can be cut | 1 | 1.3, 1.5, 1.6, 1.8, 1.10 | — |
| FR-2 | Log in | Core | 1 | 1.4, 1.5 | 2.10 |
| FR-3 | Forgotten password | Core; the daily total cap can be cut | 1 | 1.5 | — |
| FR-4 | Change password | Extension | 1 | 1.10 | — |
| FR-5 | Log out and staying logged in | Core; "stay logged in" and Log out on all devices can be cut | 1 | 1.3, 1.4 | — |
| FR-44 | Delete account | Core | 1 | 1.7 | — |

**Saving and devices (PRD 5.2)**

| FR | Title | Tier | Epic | Stories | Also cited in |
|---|---|---|---|---|---|
| FR-6 | Save every choice | Core | 2 | 2.8 | — |
| FR-7 | Nothing waits on the device | Core | 2 | 2.8 | — |
| FR-8 | Check for updates on opening or returning | Core | 2 | 2.8 | — |

**Starting a life (PRD 5.3)**

| FR | Title | Tier | Epic | Stories | Also cited in |
|---|---|---|---|---|---|
| FR-9a | The goals and how they are checked | Core | 2 (choosing the goal) and 4 (checking it after month 60) | 2.2, 4.4 | 5.4 |
| FR-9b | Goals are reachable and earlier play matters | Core | 8 | 8.11 | — |
| FR-9c | Progress during play | Core | 3 | 3.6 | 6.1 |
| FR-10 | Create an avatar | Extension | 2 | 2.4 | 4.4 |
| FR-11 | Pengegave and first choice | Core | 2 | 2.2, 2.3, 2.4 | 4.3 |

**Months, sessions and events (PRD 5.4)**

| FR | Title | Tier | Epic | Stories | Also cited in |
|---|---|---|---|---|---|
| FR-12 | Process each month in a fixed, repeatable way | Core | 2 (rule 1) | 2.6 | — |
| FR-49 | Moving to the next month | Core | 2 | 2.6 | 7.5 |
| FR-13 | Play an active month | Core | 2 | 2.5 | — |
| FR-14 | Summarize a quiet month | Core | 2 | 2.6 | — |
| FR-15 | End a session after one in-game year | Core | 4 | 4.1, 4.3 | 5.3, 5.5 |
| FR-16 | Recap on return | Extension | 4 | 4.3 | 5.2, 5.3, 6.1 |
| FR-17 | Content library | Core; invitation activities and info messages can be cut to their minimum | 8 | 8.6, 8.7, 8.8, 8.9, 8.10 | — |
| FR-58 | Content check | Core | 8 (the schema gate starts in Epic 2) | 2.1, 8.11 | 5.5, 10.3 |
| FR-46a | Active months and pace | Core | 2 | 2.3, 2.5 | 7.6 |
| FR-46b | Which event an active month gets | Core; events can be cut to 40 | 2 | 2.6 | — |
| FR-46c | Follow-ups and collisions | Core | 5 | 5.5 | — |
| FR-18 | Unlock options by age | Core | 5 | 5.3, 5.4 | 4.1, 4.2, 6.3, 9.5 |
| FR-48 | Options that stay open | Core | 5 | 5.4 | 8.2, 8.11 |
| FR-19 | Tips in events and offers | Extension | 8 (the card offer's tip in Epic 7) | 7.1, 8.6, 8.7, 8.8, 8.9, 8.10 | — |

**Month plan and activities (PRD 5.5)**

| FR | Title | Tier | Epic | Stories | Also cited in |
|---|---|---|---|---|---|
| FR-52 | Month plan and activity slots | Core | 6 | 6.1 | — |
| FR-53 | Activities | Core with the basic activities; invitation activities can be cut to their minimum | 6 | 6.1, 6.2 | — |

**Phone and messages (PRD 5.6)**

| FR | Title | Tier | Epic | Stories | Also cited in |
|---|---|---|---|---|---|
| FR-54 | Phone and messages | Core | 5 | 5.1 | — |
| FR-55 | Which messages arrive | Core | 5 | 5.2, 5.3 | 6.2, 8.4, 9.5 |

**Job view (PRD 5.7)**

| FR | Title | Tier | Epic | Stories | Also cited in |
|---|---|---|---|---|---|
| FR-56 | Job view | Core | 6 | 6.3 | — |

**Money view (PRD 5.8)**

| FR | Title | Tier | Epic | Stories | Also cited in |
|---|---|---|---|---|---|
| FR-57 | Savings target, upcoming costs and activity spend | Core for upcoming costs; the savings target and activity spend can be cut | 9 | 9.4, 9.5 | — |

**Money (PRD 5.9)**

| FR | Title | Tier | Epic | Stories | Also cited in |
|---|---|---|---|---|---|
| FR-45 | Accounts and paying for choices | Core | 2 (current account and paying for choices) and 3 (savings cover, payment order, money actions) | 2.5, 3.1, 3.4 | 6.1, 6.2, 7.2, 7.4 |
| FR-20 | Wages | Core | 6 | 6.3, 6.4 | — |
| FR-47 | Working hours | Core | 6 | 6.3, 6.4, 6.6, 6.7 | — |
| FR-21 | Tax | Core | 6 | 6.5 | — |
| FR-22 | Saving and BSU | Core | 3 | 3.1, 3.2 | — |
| FR-23 | Fixed and everyday costs | Core; car fuel can be cut with the car licence | 3 (moped transport and car fuel completed in Epic 8) | 3.3, 8.3, 8.5 | — |
| FR-24 | Unexpected expenses | Core | 3 | 3.5 | 8.3 |
| FR-25 | Consumer loans | Extension | 7 | 7.3 | — |
| FR-26 | Credit card | Core | 7 | 7.1, 7.2 | — |
| FR-27 | Help from family | Core | 7 | 7.4 | — |

**Moped and licences (PRD 5.10)**

| FR | Title | Tier | Epic | Stories | Also cited in |
|---|---|---|---|---|---|
| FR-28 | Moped licence | Core, payment only | 8 | 8.2 | — |
| FR-29 | Own a moped | Core for buying; gift mopeds and the parents' insurance share can be cut | 8 | 8.3, 8.4 | — |
| FR-30 | Car licence | Can be cut | 8 | 8.5 | — |

**Warnings and crises (PRD 5.11)**

| FR | Title | Tier | Epic | Stories | Also cited in |
|---|---|---|---|---|---|
| FR-31 | Card warning | Core | 7 | 7.6, 7.7 | — |
| FR-32a | Crisis triggers and start | Core | 7 | 7.5 | — |
| FR-32b | Crisis events, steps and options | Core | 7 | 7.7, 7.8 | 8.3 |
| FR-32c | How a crisis month ends | Core | 7 | 7.7 | — |

**Wellbeing and the room (PRD 5.12)**

| FR | Title | Tier | Epic | Stories | Also cited in |
|---|---|---|---|---|---|
| FR-33 | Wellbeing | Core | 2 (activity effects added in Epic 6) | 2.7, 6.2 | 8.11 |
| FR-34 | Room layers | Core with 3 layers; more can be cut | 8 | 8.1 | — |

**Explaining consequences (PRD 5.13)**

| FR | Title | Tier | Epic | Stories | Also cited in |
|---|---|---|---|---|---|
| FR-36 | Cause links | Core | 2 (in the ledger from the first money change) | 2.3, 2.5 | 4.5, 9.1 |
| FR-37 | Echo badges | Extension | 9 | 9.2 | — |
| FR-38 | "Hvorfor?" | Core; the BSU comparison can be cut with the in-play lines | 9 | 9.1 | — |
| FR-39 | "If you had chosen differently" | Core on the ending screen; in-play lines can be cut | 4 | 4.5 | — |
| FR-40 | Disclosed simplifications | Extension, aimed to build: A-23 and SM-2 need it | 9 | 9.3 | — |

**Ending and replay (PRD 5.14)**

| FR | Title | Tier | Epic | Stories | Also cited in |
|---|---|---|---|---|---|
| FR-41 | Four endings | Core | 4 (the loss ending is exercised once crises exist, Epic 7) | 4.4 | 10.5 |
| FR-42 | Ending summary | Core; grouped activities can be cut | 4 | 4.5 | 8.3 |
| FR-43 | Play again | Core | 4 | 4.6 | 8.11, 9.3, 10.1 |

**Playtest support (PRD 5.16)**

| FR | Title | Tier | Epic | Stories | Also cited in |
|---|---|---|---|---|---|
| FR-50 | Playtest records | Core | 1 (tester codes and the sign-up limit) and 10 (playtest records) | 1.8, 10.1, 10.2 | — |

Not mapped: FR-35 (left out of the MVP, #115) and FR-51 (V2, #51). NFR-1, NFR-2, NFR-4 and NFR-7 apply to every epic and are tested in each story; NFR-3, NFR-5, NFR-6 and NFR-9 start in Epic 1; NFR-8 is checked with the content in Epic 8; NFR-11 (the environment and the daily check) is set up in Story 1.9; NFR-10 is measured in Epic 10.

### NonFunctional Requirements

One row per NFR. The requirement itself is in the [PRD](prds/prd-IBE160-G13-2026-10-22/prd.md) (§6); the stories that cite it carry the testable part. Where each NFR starts is in the «Not mapped» line under the FR tables. NFR-1, NFR-2, NFR-4 and NFR-7 apply to every story (see Rules for every story), so the list names only the stories that cite them outright.

| NFR | Title | Cited in stories |
|---|---|---|
| [NFR-1](prds/prd-IBE160-G13-2026-10-22/prd.md#nfr-1-platform-and-every-screen-size) | Platform and every screen size | 10.4 |
| [NFR-2](prds/prd-IBE160-G13-2026-10-22/prd.md#nfr-2-accessibility) | Accessibility | 8.1, 10.4 |
| [NFR-3](prds/prd-IBE160-G13-2026-10-22/prd.md#nfr-3-privacy-and-data-minimization) | Privacy and data minimization | 1.2, 1.3, 1.7, 1.8, 2.10, 10.1, 10.2, 10.6 |
| [NFR-4](prds/prd-IBE160-G13-2026-10-22/prd.md#nfr-4-correct-explainable-figures) | Correct, explainable figures | 2.1, 10.3 |
| [NFR-5](prds/prd-IBE160-G13-2026-10-22/prd.md#nfr-5-low-cost) | Low cost | 10.6 |
| [NFR-6](prds/prd-IBE160-G13-2026-10-22/prd.md#nfr-6-runs-from-the-readme) | Runs from the README | 1.1, 2.9, 7.1, 7.7, 10.5 |
| [NFR-7](prds/prd-IBE160-G13-2026-10-22/prd.md#nfr-7-robust-against-wrong-input) | Robust against wrong input | 1.3, 1.8, 2.2, 2.5, 2.10, 3.1, 3.2, 4.6, 5.3, 5.4, 6.4, 7.1, 7.2, 7.3, 7.4, 7.8, 8.3, 8.5, 10.4 |
| [NFR-8](prds/prd-IBE160-G13-2026-10-22/prd.md#nfr-8-tone-and-content) | Tone and content | 4.4, 7.7, 8.6, 8.7, 8.8, 8.9, 8.10 |
| [NFR-9](prds/prd-IBE160-G13-2026-10-22/prd.md#nfr-9-automated-tests) | Automated tests | 2.6, 10.4 |
| [NFR-10](prds/prd-IBE160-G13-2026-10-22/prd.md#nfr-10-responsiveness) | Responsiveness | 10.4 |
| [NFR-11](prds/prd-IBE160-G13-2026-10-22/prd.md#nfr-11-playtest-environment) | Playtest environment | 1.9 |

### Additional Requirements

The rest of what every story builds on is in the architecture spine. It isn't repeated here, so the two can't drift apart:

| What | In the spine | Used by |
|---|---|---|
| The scaffold: repo layout, composition roots, `shared/` and `features/` (no starter template; the project is greenfield) | [Structural Seed](architecture/architecture-IBE160-G13-2026-11-09/ARCHITECTURE-SPINE.md#structural-seed) | Built in 1.1 and 1.2 |
| Pinned versions: Python, uv, FastAPI, SQLAlchemy, Alembic, Postgres 17, Node 24, Next.js and the rest | [Stack](architecture/architecture-IBE160-G13-2026-11-09/ARCHITECTURE-SPINE.md#stack) | Set in 1.1 and 1.2, kept by every story |
| Naming, time, logging, config split, accounts, deletion, daily jobs, health, monitoring, performance, frontend code, lint and format, review, tests | [Consistency Conventions](architecture/architecture-IBE160-G13-2026-11-09/ARCHITECTURE-SPINE.md#consistency-conventions) | Every story (see Rules for every story) |
| What the architecture leaves to stories: the action union and endpoints, state and view fields, content schemas, event authoring, screen layout, the device matrix, go-live items | [Deferred](architecture/architecture-IBE160-G13-2026-11-09/ARCHITECTURE-SPINE.md#deferred) | The story that builds each part |

**Architecture decisions (ARCHITECTURE-SPINE AD-1 to AD-21; frontend AD-17 to AD-20 added 2026-11-23, #122; vertical slices AD-21 added 2026-11-26)**

One row per decision. The decision, its rules and its reasons are in [ARCHITECTURE-SPINE.md](architecture/architecture-IBE160-G13-2026-11-09/ARCHITECTURE-SPINE.md); the stories that cite it carry the testable part. AD-1 and AD-21 apply to every story (see Rules for every story and the CI boundary checks), so the list names only the stories that cite them outright.

| AD | Decision | Cited in stories |
|---|---|---|
| [AD-1](architecture/architecture-IBE160-G13-2026-11-09/ARCHITECTURE-SPINE.md#ad-1--the-engine-is-pure-and-is-the-only-place-game-rules-live) | Pure engine | 1.1 |
| [AD-2](architecture/architecture-IBE160-G13-2026-11-09/ARCHITECTURE-SPINE.md#ad-2--the-server-decides-the-client-sends-only-inputs-adopted) | Server decides | 2.2 |
| [AD-3](architecture/architecture-IBE160-G13-2026-11-09/ARCHITECTURE-SPINE.md#ad-3--postgres-is-storage-only-and-nothing-else-can-reach-it) | Postgres is storage only | 1.1 |
| [AD-4](architecture/architecture-IBE160-G13-2026-11-09/ARCHITECTURE-SPINE.md#ad-4--one-mutation-pipeline) | One mutation pipeline | 2.2, 2.6, 2.10 |
| [AD-5](architecture/architecture-IBE160-G13-2026-11-09/ARCHITECTURE-SPINE.md#ad-5--snapshot-plus-append-only-action-log) | Snapshot plus append-only log | 2.2 |
| [AD-6](architecture/architecture-IBE160-G13-2026-11-09/ARCHITECTURE-SPINE.md#ad-6--determinism-and-exact-money) | Determinism and exact money | 2.1, 2.3, 3.5 |
| [AD-7](architecture/architecture-IBE160-G13-2026-11-09/ARCHITECTURE-SPINE.md#ad-7--content-as-versioned-frozen-yaml) | Content as versioned, frozen YAML | 2.1, 10.3 |
| [AD-8](architecture/architecture-IBE160-G13-2026-11-09/ARCHITECTURE-SPINE.md#ad-8--one-selection-step) | One selection step | 2.6, 5.2 |
| [AD-9](architecture/architecture-IBE160-G13-2026-11-09/ARCHITECTURE-SPINE.md#ad-9--one-ledger-for-every-balance) | One ledger | 2.3, 3.3 |
| [AD-10](architecture/architecture-IBE160-G13-2026-11-09/ARCHITECTURE-SPINE.md#ad-10--own-login-with-revocable-sessions-adopted-in-part) | Own login with revocable sessions | 1.4 |
| [AD-11](architecture/architecture-IBE160-G13-2026-11-09/ARCHITECTURE-SPINE.md#ad-11--email-through-one-module-off-in-the-playtest) | Email through one module | 1.5 |
| [AD-12](architecture/architecture-IBE160-G13-2026-11-09/ARCHITECTURE-SPINE.md#ad-12--one-origin-for-the-browser-vercel-in-front-caddy-before-the-backend-adopted-amended-2026-11-22) | One origin | 1.1, 1.9 |
| [AD-13](architecture/architecture-IBE160-G13-2026-11-09/ARCHITECTURE-SPINE.md#ad-13--the-api-contract-the-player-view-and-errors) | API contract, player view and errors | 1.1, 2.5, 2.7, 4.2, 5.2, 7.3, 9.2, 9.3 |
| [AD-14](architecture/architecture-IBE160-G13-2026-11-09/ARCHITECTURE-SPINE.md#ad-14--environments-configuration-and-operations-adopted-in-part) | Environments and operations | 1.1, 1.3, 1.9, 2.9, 10.2 |
| [AD-15](architecture/architecture-IBE160-G13-2026-11-09/ARCHITECTURE-SPINE.md#ad-15--playtest-data-stays-separate) | Playtest data stays separate | 1.8, 10.2 |
| [AD-16](architecture/architecture-IBE160-G13-2026-11-09/ARCHITECTURE-SPINE.md#ad-16--typed-facts-have-one-owner-content-sees-them-as-derived-flags) | Typed facts have one owner | 2.6, 8.1 |
| [AD-17](architecture/architecture-IBE160-G13-2026-11-09/ARCHITECTURE-SPINE.md#ad-17--the-game-state-decides-the-gate-screens-the-url-decides-the-area) | Game state decides the gate screens, the URL the area | 1.4, 2.2, 2.3, 2.4, 4.1, 4.3, 4.6 |
| [AD-18](architecture/architecture-IBE160-G13-2026-11-09/ARCHITECTURE-SPINE.md#ad-18--one-game-client-owns-the-protocol) | One game client | 1.4, 1.6, 1.10, 2.2, 2.8, 2.10, 4.3, 7.3, 9.3 |
| [AD-19](architecture/architecture-IBE160-G13-2026-11-09/ARCHITECTURE-SPINE.md#ad-19--design-tokens-have-one-source-styles-are-css-modules) | Tokens and CSS Modules | 1.2, 4.2, 8.1 |
| [AD-20](architecture/architecture-IBE160-G13-2026-11-09/ARCHITECTURE-SPINE.md#ad-20--frontend-tests-run-against-the-real-backend-with-the-accessibility-gate-in-ci) | Frontend tests against the real backend | 1.2, 2.9, 10.5 |
| [AD-21](architecture/architecture-IBE160-G13-2026-11-09/ARCHITECTURE-SPINE.md#ad-21--vertical-slices-with-a-shared-kernel) | Vertical slices with a shared kernel | 1.1, 1.2, 2.5, 2.6, 8.11 |

**Issues that shape stories**

From the readiness review on 2026-11-23 and the epics review on 2026-11-27. A story with a **Blocked by** line doesn't start until that issue is settled, and the decided rule then goes into its criteria; the other stories listed cite the issue for one part. What was fixed after the readiness review is in commit 7cc1145 and PRs #127 and #128. The playtest decisions for #82, #125 and #126 (2026-11-29) are in the PRD addendum's last section and written into the stories they shape (1.5, 1.8, 8.11, 10.1, 10.2, 10.3).

**Still open**

| Issue | What is left | Stories |
|---|---|---|
| #92 | The sprint-1 hosting spike with AD-14's full checklist. Needs the app from 1.1 to measure against. | 1.9 |
| #48 | Partly settled: car fuel and what the car licence gives are decided (PRD addendum «Content and figure decisions»). The seeded-run check that the careless run still misses and the careful run still reaches the goals needs the written events. | 8.11, 10.3 |

**Settled on 2026-11-29 and 2026-11-30**

| Issue | Decision | Stories |
|---|---|---|
| #123 | Settled on 2026-11-29, so no story is blocked by it any more. The 44 edge cases in Rule Set v1 and the PRD are decided in the PRD addendum's «Edge-case decisions (#123, 2026-11-29)», with the rules in Rule Set v1 (worked example 29 for one-off shifts and the missing parameter rows included) and the PRD's FRs. 35 are now acceptance criteria in the stories listed, and 7 were already settled in the stories (6.7, 2.2, 2.5, 7.7). | 1.3, 1.4, 1.5, 1.7, 1.10, 2.1, 2.3, 2.6, 3.2, 3.4, 3.5, 4.2, 4.4, 4.5, 5.1, 5.2, 6.1, 6.3, 6.4, 6.6, 6.7, 7.1, 7.2, 7.3, 7.4, 7.5, 9.5, 10.1, 10.3 |
| #82, #125, #126 | Settled: the playtest metrics, playtest safety and the freeze rule, in the PRD addendum's «Playtest decisions» and the stories listed. | 1.5, 1.8, 8.11, 10.1, 10.2, 10.3 |
| #69 | Settled: the rubric for the written explanations is ready for the team's approval (`playtest/rubric-written-explanations.md`). | 10.1 |
| #57 | Settled: the activity catalogue with dated, sourced prices (`briefs/brief-Ibe160-prosjektmappe-2026-09-17/activity-catalogue.md`, 7 basic and 15 invitation activities). «Skolearbeid» is left out, and four fixed friends send the friend messages as decoration only (OQ-18). | 6.1, 6.2 |
| #43 | Settled on 2026-11-30: moped and car distances, moped service and moped repairs have sourced figures in Rule Set v1. The repairs are three unexpected-expense kinds drawn only while the player owns a moped: a new tyre NOK 1,700, brake pads NOK 800 and a drive belt NOK 800. Parts are Norwegian prices; the labour is from a Swedish scooter workshop, since no Norwegian source was found (PRD addendum «Content and figure decisions»). | 3.5, 8.3 |
| #108 | Dropped on 2026-11-30: no teacher review. The quiz uses the team's own five questions from the LK20 aims (`playtest/quiz-for-teacher-review.md`), so Story 10.1 is no longer blocked. | 10.1 |
| #73 | Dropped on 2026-11-30: the team sets the delivery date and checks the §4.4 dates itself, so OQ-13 is no longer tracked as an open question. | — |
| #81 | Signed off on 2026-11-30 by the group, on the strength of independent checks by different AI agents rather than a manual check: a recalculation on 2026-11-29 and a new agent on 2026-11-30 that checked the inputs against Rule Set v1 and recomputed all 166 figures (WE 17a, 22, 23 and the UJ-4 trace) from the rule text, with 0 mismatches. The sign-off row is in `briefs/brief-Ibe160-prosjektmappe-2026-09-17/check-81-moped-fuel.xlsx`. | — |
| #158 | Signed off on 2026-11-30 by the group after an independent recomputation by an AI agent: examples 25, 27, 28 and 29 (127 figures, also where the PRD and the activity catalogue repeat them), 0 mismatches. Rule Set v1 now states the two readings the check found open (percentage rounding, example 28's interest months). | — |
| #117 | Settled on 2026-11-29: D12, D25, D26 and rule 10 now say that the job sets the hours (FR-47) and use EXPERIENCE's words, with no «forbruksnivå» or «plasser» (Rule Set wording only, figures unchanged). | — |

### UX Design Requirements

Source: `ux-IBE160-G13-2026-11-11` (DESIGN.md = look and tokens, EXPERIENCE.md = behaviour). Surface numbers refer to the EXPERIENCE IA table. Surface 22 (driving minigame) is V2. Each row names the requirement; the look and behaviour are in DESIGN.md and EXPERIENCE.md, and the stories that cite it carry the testable part.

**Foundations**

| UX-DR | Requirement | Cited in stories |
|---|---|---|
| UX-DR1 | Design tokens | 1.2 |
| UX-DR2 | Typography | 1.2 |
| UX-DR3 | Responsive shell | 1.2 |
| UX-DR4 | Elevation and shape | 1.2 |
| UX-DR5 | Player-facing vocabulary | 1.2 |

**Components (DESIGN.md Components, EXPERIENCE.md Component Patterns)**

| UX-DR | Requirement | Cited in stories |
|---|---|---|
| UX-DR6 | Timeline | 2.3, 2.6 |
| UX-DR7 | Scene (mirror) | 2.3, 8.1 |
| UX-DR8 | Room layers | 8.1 |
| UX-DR9 | Stickers | 2.6 |
| UX-DR10 | Money chip | 3.1 |
| UX-DR11 | Buttons and locked controls | 1.2 |
| UX-DR12 | Focus ring | 1.2 |
| UX-DR13 | Wellbeing tile (surface 18) | 2.7, 6.2 |
| UX-DR14 | Slot row and add list (surface 15) | 6.1 |
| UX-DR15 | Past-choice note and note card | 6.2, 9.2 |
| UX-DR16 | Info button and interest sheet | 3.1 |
| UX-DR17 | Phone (surfaces 10, 11) | 5.1, 6.2 |
| UX-DR18 | Toast (surface 09) | 5.1 |
| UX-DR19 | Offer card and hours requests (surface 16) | 6.3, 6.6 |
| UX-DR20 | Event and event option (surfaces 12, 13) | 2.5, 9.1 |
| UX-DR21 | Saving, retry and update states | 2.2 |
| UX-DR22 | Offline bar (surface 28) | 2.8 |
| UX-DR23 | Bank (surface 17) | 3.1, 3.6, 9.5 |
| UX-DR24 | Credit card panel (from 18) | 7.1 |
| UX-DR25 | Consumer loan sheet (from 18) | 7.3 |
| UX-DR26 | Crisis check | 7.5 |
| UX-DR27 | Card warning and crisis (surfaces 20, 21) | 7.6, 7.7 |
| UX-DR28 | Disclosure | 9.3 |
| UX-DR29 | Month summary | 3.3, 3.4, 6.2 |
| UX-DR30 | Year chart (surface 19) | 4.2 |
| UX-DR31 | Locked post-it | 5.3 |
| UX-DR32 | Sheet | 1.2 |
| UX-DR33 | Menu (surface 26) | 1.4 |
| UX-DR34 | Facts card, choice row and ending (surface 25) | 4.4 |
| UX-DR35 | Recap and year end (surfaces 23, 24) | 4.1, 4.3 |
| UX-DR44 | Amount entry for money actions (in EXPERIENCE since 2026-11-30, #151) | 3.1 |

**Surfaces and flows**

| UX-DR | Requirement | Cited in stories |
|---|---|---|
| UX-DR36 | Account surfaces (01-04, 26 and 29) | 1.3 |
| UX-DR37 | Start surfaces (05-07) | 2.2, 2.3, 2.4 |
| UX-DR38 | Hub (surface 08) | 2.6 |
| UX-DR39 | «Om tallene» (surface 27) | 9.3 |
| UX-DR40 | Unread and "something new" marks | 5.1, 6.1, 6.6 |
| UX-DR45 | «Nytt passord» (surface 29) and the playtest reset copy (02, 04) | 1.5 |

**Accessibility floor (EXPERIENCE Accessibility Floor, Interaction Primitives)**

| UX-DR | Requirement | Cited in stories |
|---|---|---|
| UX-DR41 | Focus management | 2.2 |
| UX-DR42 | Live region and announcements | 1.2 |
| UX-DR43 | Interaction primitives | 1.2 |

## Epic List

Ten epics, each a vertical slice: backend, frontend and tests for the same player outcome (the group builds both sides), with the code in the epic's own slice folder (AD-21). Order: 1 → 2 → 3 → 4 → 5 → 6 → 7 → 8 → 9 → 10, one after the other. Within that order, a Core story comes before Extension and Can-be-cut stories once the stories it uses are done: 9.1 («Hvorfor?») can start after 2.5 and 9.4 (upcoming costs) after Epic 3, before 8.4, 8.5 and 9.2-9.5, so a time cut never removes them. Stories that use only finished stories can run in parallel, and each epic's Notes name the ones that can start early. Each epic uses only earlier epics; where a story shows something a later epic builds, it says so, and the later story adds that part.

### Epic 1: Konto og innlogging
A player can create a user, log in and out, change and reset the password, log out on all devices and delete the user. The app runs locally with one command and in the playtest environment, where only invited testers can sign up.
**Changed 2026-12-14 (#568):** no testers are invited. The playtest environment runs as a demo environment where only the team signs up, so the team can show that the app runs hosted and has checked the hosting assumptions (Story 1.9).
**FRs covered:** FR-1, FR-2, FR-3, FR-4, FR-5, FR-44, FR-50 (tester codes and the sign-up limit)
**Notes:** Story 1.1 is the scaffold from the Structural Seed: repo layout with `shared/` and `features/`, compose with Caddy, backend, Postgres and frontend, and CI with lint, format, staleness checks and the slice boundary checks, with two stub slices (`account`, `life`) and a self-test that plants violations (AD-21). Story 1.2 adds the frontend shell with `shared/styles/tokens.css` and the shared primitives in `shared/ui/` (AD-19). Every story PR is reviewed before merge, in GitHub or live with the group (spine, Review). The sprint-1 hosting spike (#92) belongs here. NFR-3 player information page `/personvern`, NFR-5, NFR-6 (README run), NFR-9 (CI) and NFR-11 (environment) start here.

### Epic 2: Start et liv og spill måned for måned
A player picks a life goal and an avatar, gets the pengegave and makes the first real choice, then plays active months with events and quiet months, sees wellbeing change, and continues on another device without losing anything.
**FRs covered:** FR-6, FR-7, FR-8, FR-9a (choosing the goal), FR-10, FR-11, FR-12, FR-13, FR-14, FR-33, FR-36, FR-45 (current account and paying for choices), FR-46a, FR-46b, FR-49
**Notes:** Builds the engine core (AD-1, AD-6), the mutation pipeline (AD-4, AD-5), the ledger with cause links (AD-9), content loading with the schema gate (AD-7), the player view (AD-13) and the frontend game client and gates (AD-17, AD-18). Stories 2.1, 2.8, 2.9 and 2.10 are kernel stories, and 2.2, 2.3, 2.5, 2.6 and 2.7 build their kernel parts in `shared/`, named on their Slice lines: the pipeline, envelope, the start action, `sendAction`, the game store, `gateFor` and the focus manager (2.2); the ledger, draws, scene and timeline (2.3); cause links, results and the result list (2.5); the month loop with its slots, the kernel actions and the selection step (2.6); wellbeing (2.7). Each later slice plugs in through AD-21's extension points. Uses a small starter set of events. #81 is signed off (2026-11-30), and #123 is settled in the criteria (2026-11-29).

### Epic 3: Pengene i hverdagen
A player moves money between the current account, savings and BSU, earns interest, pays fixed and everyday costs, picks a spending level, meets unexpected expenses, and sees progress towards the life goal.
**FRs covered:** FR-9c, FR-22, FR-23, FR-24, FR-45 (savings cover, the payment order table, money actions)
**Notes:** The bank screen (Penger) and the month summary. A life can be played with no job (WE 15); wages and tax come in Epic 6.

### Epic 4: Året, slutten og et nytt liv
A player gets the year end each December and a recap on return, reaches one of four endings at 20 with the three choices that mattered and what would have happened otherwise, and can start a new life.
**FRs covered:** FR-9a (checking the goal), FR-15, FR-16, FR-39, FR-41, FR-42, FR-43
**Notes:** The loss ending's rule is built here and exercised once crises exist (Epic 7). The year end and the recap are built here; messages, follow-up hints, planned activities and tax are added to them in Epics 5 and 6, each as that slice's view part or rows (AD-21), so `year` never imports `phone` or `work`.

### Epic 5: Mobilen og valgene som står åpne
A player gets messages, invitations and offers on the phone, sees options unlock with age and stay open until taken, and meets follow-ups to earlier events.
**FRs covered:** FR-18, FR-46c, FR-48, FR-54, FR-55
**Notes:** Uses the starter events from Epic 2. Each option's own rules come with its epic (6, 7 and 8).

### Epic 6: Jobb, fritid og månedsplan
A player takes a part-time, summer or full-time job, asks for more or fewer hours, takes extra and one-off shifts, earns wages and pays tax, and plans activities in the free evenings.
**FRs covered:** FR-20, FR-21, FR-47, FR-52, FR-53, FR-56
**Notes:** Needs the age unlocks from Epic 5 (the job opens in month 3). The activity catalogue with sourced prices (#57) comes before the activity stories.

### Epic 7: Kort, lån og kriser
A player can take a credit card and a consumer loan, borrow from family, gets the card warning, and handles crisis months with up to three steps and a payment plan.
**FRs covered:** FR-25, FR-26, FR-27, FR-31, FR-32a, FR-32b, FR-32c
**Notes:** Needs the steady wage, hours and activities from Epic 6: a card and a loan need a steady wage, and crisis options use shifts and jobs.

### Epic 8: Moped, lappene, rommet og hele innholdet
A player takes the moped licence, buys and sells a moped, gets or pays for the car licence and borrows the parents' car, sees belongings in the mirror's room, and plays the full event library with tips.
**FRs covered:** FR-9b, FR-17, FR-19, FR-28, FR-29, FR-30, FR-34, FR-58
**Notes:** Car fuel can go on the card, so Epic 7 comes first. The full library (8.6-8.10, one story per year) comes last, since events use jobs, cards, loans and the moped; the content check (8.11) is listed with it. Drafting events starts now, ahead of the epic order, under the content lead named in the sprint status, at about 25 events a week (regular and crisis together) until FR-17's minimums are met (PRD §4.4, #126). Drafts follow the addendum's schemas and are checked by Story 2.1's schema gate once it exists; OQ-3 is closed (2026-11-30), so the moped and car events no longer wait for figures. Story 8.11 needs only the engine and the starter set, so it can be built before 8.6; its reports then help the authors and the tuning (#48, 10.3) while the library grows. NFR-8 tone is checked with the content. Each year story (8.6-8.10) writes its share of the boomerang pairs (at least 2 openers whose follow-ups land within the playthrough), the crisis events and the offer messages for that year's ages, so the minimums in 8.10 are met year by year. Tuning with real event costs (#48) runs on the drafts and is due 3 days before the content freeze. If the library is short at the freeze, Story 10.3's playtest minimum applies (AD-7).

### Epic 9: Forstå tallene
A player can ask «Hvorfor?», sees «Tidligere valg» on effects of earlier choices, reads «Forenklet» notes and «Om tallene», pins a savings target and sees what comes next month.
**FRs covered:** FR-37, FR-38, FR-40, FR-57
**Notes:** Story 9.1 («Hvorfor?», FR-38) and Story 9.4 (what comes next month, FR-57) are Core, are always built and are never cut. 9.2 and 9.3 are Extension and 9.5 is Can be cut, so scope can be cut there first.

### Epic 10: Playtesten
The group can run the playtest: records per tester and export by tester code, the content freeze, the manual and measured checks before the playtest, the test players close to each ending, and the clean-up afterwards. Epic 1 covers the tester-only sign-up, the playtest environment and the daily check.
**FRs covered:** FR-50 (playtest records)
**Notes:** Also NFR-10 (measured). The playtest-safety decisions (#125) are in Stories 1.5 (reset without email), 1.8 (tester-only sign-up) and 10.2 (the database fallback). NFR-11's environment and daily check are set up in Story 1.9. The metric definitions are in PRD §7.1 (#82), and the rubric (`playtest/rubric-written-explanations.md`, #69) is ready for the team's approval. The quiz uses the team's own questions, with no teacher review (#108, dropped 2026-11-30).
**Changed 2026-12-14 (#568):** no playtest before the delivery. Stories 10.1, 10.2 and 10.5 stand as built. 10.3 is done without the freeze, 10.4 runs against the demo environment, and 10.6 takes the demo environment down. See `.docs/planning-artifacts/sprint-change-proposal-2026-12-14.md`. **Changed 2026-12-15 (#484):** 10.4 is done with part 1 only; the hand checks are dropped.

## Epic 1: Konto og innlogging

A player can create a user, log in and out, change and reset the password, log out on all devices and delete the user. The app runs locally with one command and in the playtest environment, where only invited testers can sign up.
**Changed 2026-12-14 (#568):** no testers are invited. The playtest environment runs as a demo environment where only the team signs up, so the team can show that the app runs hosted and has checked the hosting assumptions (Story 1.9).

### Story 1.1: Run the app from the README with one command

**Tier:** Core

**Slice:** `shared`

As an examiner,
I want to start the whole app with one command on a clean machine,
So that I can run and grade it without the team's keys or secrets (NFR-6).

**Acceptance Criteria:**

**Given** a clean machine with only Docker installed and no `.env` file
**When** I follow the README and run `docker compose up`
**Then** Caddy serves `http://localhost:<port>`, with Postgres 17, the backend and the frontend as compose services, and `GET /api/health` answers `200` once the database answers
**And** Caddy sends `/api/*` and `/openapi.json` to the backend with the path unchanged and everything else to the frontend, and the backend serves no frontend files and enables no CORS (AD-12)

**Given** the backend image starts
**When** `APP_ENV` is missing
**Then** it refuses to start, and every setting is a pydantic-settings field in `backend/app/settings.py` listed in `.env.example`, with `compose.yaml` setting the local defaults inline (AD-14)
**And** the compose entrypoint runs `python -m app.cli schema upgrade` before the app starts, and the app never migrates inside its own startup

**Given** the first Alembic migration
**When** it creates a table
**Then** the RLS helper turns row-level security on with no policies, and a CI test fails on any table without RLS (AD-3)

**Given** a pull request
**When** CI runs
**Then** it runs `ruff check`, `ruff format --check`, the import-boundary checks (`shared.engine` and every `features.*.engine` pure, AD-1; slices independent of each other, `shared` never importing a slice, AD-21), the engine packages also barred from `settings`, the app's shell and the composition roots; two stub slices, `account` and `life`, each with an empty `engine/`, and a self-test that plants one violation per forbidden target of each contract, plus one banned dynamic import, in a temporary copy and fails unless `lint-imports` or ruff fails on each; the banned-api rules (AD-1, and the dynamic imports AD-21 lists under `app/`); the test that slice foreign keys and relationships point only at kernel tables (AD-21); pytest with `--import-mode=importlib` against a Postgres 17 service container, with real-app and cross-slice tests in `backend/tests/` outside the `app` package, the `openapi.json` staleness check and the single-Alembic-head check, and fails if any fails
**And** every `/api` response carries `Cache-Control: no-store`, logs are JSON lines written by one access-log middleware without client addresses or query strings, and unhandled exceptions return `500 internal_error` in the AD-13 error envelope
**And** the backend refuses to start when `APP_ENV` isn't `local`, `ci` or `playtest`, or when, outside `local` and `ci`, a secret is shorter than 32 bytes or equal to its placeholder (AD-14)

### Story 1.2: Open the first screen on any device

**Tier:** Core

**Slice:** `shared`

As a new player,
I want the first screen to open quickly and look right on my phone or laptop,
So that I can choose to create a user or log in.

**Acceptance Criteria:**

**Given** the compose stack is running
**When** I open `/`
**Then** I see surface 01 with «Lag bruker» and «Logg inn», in a Next.js 16.4 App Router app with TypeScript `strict`, `<html lang="nb">` and the title «… · LifeMode»
**And** the page has no horizontal scroll at 320, 390, 900 and 1280 px, and follows the responsive shell (UX-DR3), with tabs only for areas that are built

**Given** `DESIGN.md`'s frontmatter
**When** the token script runs
**Then** it writes `frontend/src/shared/styles/tokens.css` with the AD-19 mapping (`--color-*`, `--sc-*`, `--radius-*`, `--space-*`, `--font-*`), the file is committed, and CI fails if it is stale
**And** stylelint and ESLint fail on any colour value outside `tokens.css`, in CSS, TSX or SVG (AD-19, UX-DR1)

**Given** the shared primitives in `shared/ui/`
**When** a later story needs a sheet, a locked control or an announcement
**Then** it uses the native `<dialog>` sheet (UX-DR32), the locked control with `aria-disabled` and `aria-describedby` (UX-DR11), the focus ring (UX-DR12), and the one polite live region mounted by the root layout through `announce()` (UX-DR42)
**And** Bricolage Grotesque and Kalam load with `next/font/local` from files in the repo, a `Content-Security-Policy` with `default-src 'self'` is sent on every page, and no request leaves the origin (NFR-3, UX-DR2)

**Given** a pull request
**When** CI runs
**Then** ESLint (including `fetch`, `XMLHttpRequest`, `EventSource` and `window.fetch`, `globalThis.fetch` and `self.fetch` banned outside `shared/api/`, and the import zones `app` → `features` → `shared` with no feature → feature and no feature → app, generated from the folders in `src/features/` and resolved with the TypeScript resolver, with a lint fixture holding one violation of each kind, an `@/` import included, that must fail, AD-21), Prettier `--check`, stylelint, `tsc --noEmit` and Vitest run, and Playwright runs against the compose stack in Chromium, WebKit and Firefox with `@axe-core/playwright` on `/` using the WCAG 2.2 AA tags, failing on any `serious` or `critical` finding (AD-20)
**And** `error.tsx`, `global-error.tsx` and `not-found.tsx` show Norwegian text with a link back
**And** the primitives follow the three elevation levels and shapes (UX-DR4), chrome text uses EXPERIENCE's word table (UX-DR5), and every control is tap-or-select and keyboard-operable with targets of at least 24 × 24 px (44 × 44 for options and tabs), no dragging, no timers and motion off under reduced motion (UX-DR43)

### Story 1.3: Create a user

**Tier:** Core; the per-network sign-up limit can be cut

**Slice:** `shared` (the `users`, `sessions` and `auth_attempts` models, session creation and the minimal session check in `shared/api/auth.py`) + `account`; `/hjem` as a placeholder (changed in Story 1.3: its ACs need the session cookie and `GET /api/game`)

As a new player,
I want to create a user with my email, a password and a nickname,
So that my game is saved and only I can reach it (FR-1).

**Acceptance Criteria:**

**Given** I am on `/ny-bruker`
**When** the page loads
**Then** I see email, password, a nickname field with a live preview («Hva skal vi kalle deg?»), «Forbli innlogget» unticked, and the short player information above the submit button, and `/personvern` holds the full text (NFR-3's player information list, the one source for its contents, #125), reachable before any account exists
**And** the fields use `autocomplete` values that let paste and password managers work (UX-DR36)

**Given** I have filled in the form
**When** I submit
**Then** a check step shows my email address for me to confirm or change, and going back keeps what I typed (WCAG 3.3.7)

**Given** valid input and an unused address
**When** I confirm
**Then** a `users` row is created with the email normalized by one function (outer spaces trimmed, case-insensitive; dots and `+` tags kept), the password stored as `bcrypt(base64(sha256(password)))`, and the nickname validated by the FR-1 function (trimmed, 2-16 characters, letters including æ/ø/å, digits, spaces, hyphens)
**And** a session row is created with an httpOnly, `SameSite=Lax` cookie (Secure outside `local`/`ci`), no email is sent, and I land on `/hjem`
**And** in this epic `/hjem` is a simple page that says I am logged in, and `GET /api/game` answers only `401`, or `200` with `status` `none` and the player's `nickname` (changed in Story 1.6: the menu reads the nickname there); Story 2.2 adds the rest

**Given** an address that already has a user
**When** I confirm
**Then** I get `409 email_in_use` with its field and links to «Logg inn» and the reset page, and this is the only response that reveals an address has a user

**Given** invalid input
**When** I submit
**Then** I get `422 invalid_input` listing every failing field (`too_short`, `too_long`, `invalid_chars`, `invalid_email`), all errors show at once with `aria-invalid`, linked messages and focus on the first error, worded as in EXPERIENCE
**And** a nickname over 16 characters after trimming, or a password over 128 characters (settings), gets `too_long` on its field, with the maximum in the message («Kallenavnet kan ha høyst 16 tegn.», «Passordet kan ha høyst 128 tegn.») and a test for each (FR-1, #123)
**And** sign-ups from one network above the limit (default 60 an hour, settings) get `429 rate_limited` with the neutral message, counted in `auth_attempts` by HMAC keys
**And** no log line holds the email address, password or nickname, and each refusal has an automated test with `null` and omitted fields tested separately (NFR-7)
**And** the nickname is normalized to NFC before it is checked and counted, so «æ», «ø» and «å» typed as combining characters are accepted
**And** the confirm button is single-flight, so a double tap sends one sign-up, and a completed sign-up clears the game store (`reset()`) before the first `GET /api/game`, so nothing from an earlier player in this browser shows

### Story 1.4: Log in, stay logged in and log out

**Tier:** Core; «Forbli innlogget» and «Logg ut på alle enheter» can be cut

**Slice:** `shared` (extends Story 1.3's session check in `shared/api/auth.py` with sliding expiry, the `last_active_at` write and the forgery tests) + `account`

As a player,
I want to log in on any device, choose whether to stay logged in, and log out when I'm done,
So that I can play on my own phone and on a shared school PC safely (FR-2, FR-5).

**Acceptance Criteria:**

**Given** I am on `/logg-inn`
**When** I enter a wrong email or password
**Then** I get `401 login_failed` with one neutral message on the form, never saying which field was wrong, and the form keeps my email

**Given** 10 failed logins for one address from one network within 15 minutes
**When** another login for that address comes from that network
**Then** it is paused for 15 minutes with the neutral message, while other networks still work (all values in settings); that the reset link still works is tested in Story 1.5
**And** the client address comes only from the header Caddy sets, and forged `X-Forwarded-For`, `X-Real-IP` and `x-vercel-forwarded-for` headers have no effect (tested)

**Given** I log in with «Forbli innlogget» unticked
**When** I am inactive for 30 minutes or the browser ends its session
**Then** my next request gets `401 not_logged_in` and I am sent to `/logg-inn`
**And** with it ticked, the session lasts until I log out or until 30 days pass without play; expiry slides at most once a minute, and only the auth dependency writes `users.last_active_at` (AD-10)

**Given** I am logged in
**When** I open `/meny` and choose «Logg ut» or «Logg ut på alle enheter» (with a confirmation)
**Then** (from the menu's 56 px rows, UX-DR33) my session row, or all my session rows, are deleted, and a device logged out elsewhere gets `401 not_logged_in` on its next request and shows the login screen
**And** a logout whose response is lost is not treated as done: the page stays in the menu with «Prøv igjen» until it gets a `2xx` or a `401`

**Given** I confirm «Logg ut på alle enheter»
**When** the server handles it
**Then** every session row of mine is deleted, this device's included, and every reset link of mine that hasn't been used is deleted in the same transaction, so an old link can't reset the password afterwards (FR-3, FR-5, #123); the reset links come in Story 1.5, which adds that delete and its test to this path
**And** after the `2xx` this device calls `reset()` and lands on `/logg-inn`, like any device logged out elsewhere, with a test for each part

**Given** I am logged in
**When** I open `/`, `/logg-inn` or `/ny-bruker`
**Then** the page calls `GET /api/game` once, and the `200` replaces the route with `/hjem` (AD-17, AD-18)
**And** when I am not logged in or my session has ended, the `401 not_logged_in` leaves me on the page with no redirect, and any other failure leaves the form usable
**And** a Playwright test on the compose stack (Story 1.2) checks these redirects and that an ended session opening `/hjem` ends on `/logg-inn` with no loop; Story 10.4 repeats the check by hand in the playtest environment
**And** a successful login clears the failed attempts counted for that address and network

### Story 1.5: Get a new password with a reset link

**Tier:** Core; the daily total cap on reset emails can be cut

**Slice:** `account`

As a player who forgot the password,
I want a one-time link to set a new password,
So that I can get back to my game (FR-3).

**Acceptance Criteria:**

**Given** I am on `/glemt-passord`
**When** I submit any address
**Then** the screen always shows the same message, unknown addresses write the same attempt rows (only a known address also gets its link row before the answer; Story 1.5 review, D1), and the limits per address (1 a minute, 5 a day) and the daily total cap apply (settings)

**Given** an address with a user
**When** a link is created
**Then** it is `{PUBLIC_BASE_URL}/nytt-passord#token=<token>`, stored as a SHA-256 hash, usable once for 60 minutes, and a new link cancels older ones
**And** the email module sends it through Resend when keyed, writes it to the backend log as `[email:mock]` in `local`/`ci` without a key, and sends nothing in the playtest (AD-11), where a request on `/glemt-passord` makes no link, so the team's CLI link stays the only one
**And** `python -m app.cli reset-link <email>` prints a link for the playtest without logging the address
**And** «Logg ut på alle enheter» (Story 1.4) deletes my unused links, and so does a password change once Story 1.10 is built, each with a test (FR-4, FR-5)

**Given** I open a valid link
**When** `/nytt-passord` loads
**Then** it reads the token from the fragment, removes it from the address bar, and posts the token and my new password
**And** on success every device is logged out, this device is logged in, and the game is unchanged
**And** this works while logins for the address are paused (Story 1.4, FR-2)

**Given** a used, expired or replaced link
**When** I submit
**Then** I get `410 reset_link_invalid` with `reset_by`, and surface 29 shows the used-or-expired state from EXPERIENCE (UX-DR45): with `email`, «Lenken virker ikke lenger. Den er brukt, for gammel eller byttet ut med en nyere lenke.» and a link to a new one; with `team`, «Lenken virker ikke lenger. Ta kontakt med teamet for ny lenke.» and no link to `/glemt-passord`

**Given** the playtest, where the null sender is active (AD-11)
**When** I submit any address on `/glemt-passord`
**Then** the `200` response carries `reset_by: "team"` for every address, and surface 04 shows «Ta kontakt med teamet» and «I testperioden sender vi ikke e-post. Ta kontakt med teamet, så får du en ny lenke på samme måte som du fikk invitasjonen.» (EXPERIENCE State Patterns, #125)
**And** with an email sender active, `reset_by` is `email` and surface 04 shows the mocked «Sjekk e-posten din» text, with a test for each sender
**And** `/nytt-passord` opened without a token shows «Lenken er ikke hel. Åpne lenken på nytt fra meldingen du fikk.», a new password outside the FR-1 lengths gets `422 invalid_input` on that field, and a completed reset clears the game store (`reset()`) before the first `GET /api/game`

### Story 1.6: Change my nickname

**Tier:** Core (FR-1). Changing the password is Story 1.10, which is Extension and can be cut on its own

**Slice:** `account`

As a player,
I want to change my nickname from the menu,
So that I can be called what I like (FR-1).

**Acceptance Criteria:**

**Given** I am in `/meny`
**When** I open the «Kallenavn» row and save a valid nickname (changed in Story 1.6: the row is named «Kallenavn» and shows the nickname, as in the mockup's `V.meny`)
**Then** `users.nickname` changes through the same FR-1 validation function, and the menu and every later view show the new nickname
**And** the sheet is one level deep, single-flight with its submit locked while saving, and never retried automatically (AD-18)
**And** an invalid nickname gets `422 invalid_input` with its FR-1 field code shown in the sheet, with a test

### Story 1.7: Delete my user

**Tier:** Core; the 12-month deletion job can be cut

**Slice:** `account`
**Extension points:** shell hooks (on-account-deleted: `delete_account` calls each registered hook as `hook(session, deleted)`; Story 10.1 registers `playtest`'s); jobs (the daily cleanup and inactivity jobs, run by `main.py`'s job runner, each registered as `(name, order, run(session, now, kernel, settings))`; changed in Story 1.7: jobs get `settings` for their limits)

**Route (added in Story 1.7):** `DELETE /api/account` with the JSON body `{password}`. It reads the session and user in a short transaction of its own before counting, so it holds one pool connection at a time (AD-4); Story 1.10 reuses this.

As a player,
I want to delete my user and everything stored about me,
So that no data about me is kept when I stop playing (FR-44, NFR-3).

**Acceptance Criteria:**

**Given** I am in `/meny`
**When** I choose «Slett bruker», confirm, and enter my current password
**Then** one `delete_account(session, user_id, kernel, playtest_records=…)` deletes the user row and every child row by cascade (sessions, reset links and any table later stories add) and runs every slice's registered on-account-deleted hook after its `DELETE … RETURNING`, in the same transaction, each called as `hook(session, deleted)` with `deleted = DeletedUser(user_id, normalized_email, is_test, playtest_records)` (Story 10.1 registers the playtest records' one, and replaced `removed` with the switch), every device is logged out, and I land on `/`
**And** the same address can sign up again, and a wrong password gives `403 wrong_password` with nothing deleted

**Given** I enter a wrong current password in «Slett bruker»
**When** the server checks it
**Then** it counts as a failed login for my address and this network in `auth_attempts`, and when the count reaches the login limit (10 in 15 minutes, settings) logins for my address from this network pause as in Story 1.4; while they are paused, «Slett bruker» gets `429 rate_limited` with the neutral message, whatever the password, nothing is counted or deleted, and this session stays, so guessing on a shared PC left logged in is limited exactly as on the login form (FR-44, #123) (changed 2026-12-13, #246: the request at the limit used to get `401 not_logged_in` and delete this session row, so someone else's failed logins on the same network, such as a school NAT, could log the player out)
**And** a correct password clears the count, as a successful login does, with a test for each case

**Given** I submit the delete form
**When** the request is pending, or its response is lost
**Then** the sheet is single-flight with its submit locked while saving and never retried automatically (AD-18); a lost response shows «Prøv igjen» and is not taken as done or failed
**And** if a retry gets `401 not_logged_in` after a lost delete whose check couldn't decide, the account was already deleted, so the device calls `reset()` and lands on `/` with no error shown, with a test (#123). If the check got `200`, the account was still there, so a later `401` is an ordinary logout to `/logg-inn?utlogget=1`, with a test (changed 2026-12-06 in herding 4, #244: a false «deleted» breaks the privacy promise in FR-44 and NFR-3, while a false «logged out» is only confusing)

**Given** the backend is running
**When** the daily jobs run at their fixed UTC hour, each under an advisory lock
**Then** accounts with no activity for 12 months (settings) are deleted through `delete_account`, and expired sessions, expired reset links and attempt rows older than 24 hours are deleted, all as idempotent deletes (Jobs convention)
**And** a login writes `last_active_at` too, so a visit shorter than one slide counts as activity even after its session expires, and a session's `last_seen_at` counts beside it (changed in Story 1.7)

### Story 1.8: Let only invited testers sign up in the playtest

**Tier:** Core

**Slice:** `shared` (`users.is_test`) + `playtest`
**Extension points:** shell hooks (sign-up guard: `playtest` registers `sign_up_guard(session, normalized_email)`, which `account`'s sign-up calls)

As the team,
I want only the testers we invited to be able to sign up in the playtest,
So that the playtest stays within the 18-20-year-olds the privacy assessment covers (FR-50, NFR-3, #125).

**Acceptance Criteria:**

**Given** the email-to-tester-code list
**When** a team member runs the CLI command that loads it in the playtest environment
**Then** each address is normalized by the FR-1 function and stored with its code in `tester_codes`, a table with no link to `users`, and nothing else stores codes (AD-15)

**Given** `PLAYTEST_RECORDS` is on
**When** someone signs up with an address that isn't in `tester_codes`
**Then** the sign-up is refused with the neutral message «Påmeldingen er bare for inviterte testere. Bruk e-postadressen invitasjonen ble sendt til, eller ta kontakt med teamet.» (EXPERIENCE State Patterns, Sign-up closed), and with the switch off (local, the examiner's run) sign-up is open, with a test for each state
**And** the guard runs before the email-in-use check, so an address that isn't in `tester_codes` gets the same refusal whether or not a user with that address exists, and never `409 email_in_use`, with a test

**Given** the team's own and check accounts, whose addresses are on the list too
**When** a team member marks them with the CLI command
**Then** `users.is_test` is set, and Stories 10.1 and 10.2 leave those accounts out of the records and the export
**And** loading the list again replaces it, with each normalized address once, and the guard's refusal is one NFR-7 code (`403 sign_up_closed`) with a test

### Story 1.9: Reach the app in the playtest environment

**Changed 2026-12-14 (#568):** no testers are invited. The environment is completed as a demo environment on Railway **Free** (not Hobby; AD-14). Done when the spike results are in the repo. Only the team's addresses are on the tester list, and each account is marked `is_test` (`playtest mark-test`) right after sign-up, before it plays. Also checked in the spike: deleting a user through the Vercel proxy, since the request carries a JSON body (#197). The database fallback (#317) isn't exercised. The player information's named data holder (#181) and the delete sheet's playtest wording (#218) aren't needed, because no player outside the team signs up. Its «So that» becomes: so that the team can show that the app runs hosted, and the team has checked the hosting assumptions. If the demo environment can't be made to work before the delivery, 1.9 is cut instead (`sprint-change-proposal-2026-12-14.md` §3): the environment is taken down as in Story 10.6, and the README, `PRODUCT.md`, PRD §0, FR-50, NFR-5 and NFR-11, architecture AD-14 and AD-15, the spine's technology table and SOLUTION-DESIGN's hosting table, the Epic 1 notes and Story 1.9's note are changed to say so.

**Tier:** Core

**Changed 2026-12-15 (#92):** the story is closed with a deviation. The environment is deployed and answers, but the group chose not to measure the rest of the spike checklist, because it was written for the playtest that was cancelled. **Met, checked from outside or read in the dashboards:** `/api` goes through Vercel and Caddy to the backend, Caddy answers `403 origin_refused` without the secret, Serverless is off, no clear cold start after 20 idle minutes (one measurement), and the Data API is off. **Not met:** the daily check is built but not switched on (`PLAYTEST_URL` isn't set); server time, pooler clients, the client-address header, cookies through the proxy and Supabase counting the check as activity aren't measured; deleting a user through the proxy wasn't checked when the story was closed, but was checked by hand later the same day and works (#197, closed); a refused sign-up, a preview deployment and the deploy hook aren't tried; and the usage alert and limit don't apply on Free. Before anyone outside the team uses the environment, the client-address header, forged headers and cookies must be checked and the daily check switched on. One exception was made the same day: the lecturer is on the tester list, so they can play the demo. Details: `docs/playtest/spike-results.md`.

**Slice:** `— (infra)`

As the team,
I want the app deployed to Vercel, Railway and Supabase with the sprint-1 checks done,
So that testers can reach it at one address and we know the hosting assumptions hold (AD-12, AD-14, NFR-11, #92).

**Acceptance Criteria:**

**Given** a push to the `playtest` branch
**When** Railway deploys it, and the team then runs Vercel's deploy hook for the same commit (a push alone doesn't deploy the frontend)
**Then** the Vercel project (Root Directory `frontend`, `regions: ["fra1"]`) proxies `/api` and `/api/*` (`/api(/.*)?`) to Caddy on Railway with `x-origin-secret` set from `ORIGIN_SECRET` and rewrite caching off, and Railway runs Caddy and the backend in EU West with sleeping off, the pre-deploy schema upgrade and the backend healthcheck, from `.railway/railway.ts`
**And** the database is Supabase Free in Frankfurt through the session pooler, with a pool of 5 and no overflow, the Data API off and RLS on every table

**Given** the first deploy to the playtest environment
**When** the address can be reached
**Then** `PLAYTEST_RECORDS` is on, so only addresses in `tester_codes` can sign up (Story 1.8), and with an empty list nobody can

**Given** a request to Caddy without the right `x-origin-secret`
**When** it arrives
**Then** Caddy answers `403 origin_refused` (except `/caddy-health`, Railway's healthcheck, which Caddy answers itself with an empty `200`), a preview deployment gets `403` on `/api`, and Caddy refuses to start with a secret shorter than 32 bytes or equal to the placeholder

**Given** the playtest environment exists
**When** the daily GitHub Actions check runs
**Then** it logs in with a test account, asserts Caddy's `403` without the secret, fails on any `error` log line in the last 24 hours, and alerts the team on failure
**And** the spike results (server time per request, no cold start, usage, pooler clients during a deploy, client-address header, cookies passed through, no `/api` caching, Supabase counting the check as activity) are written to the repo, and the usage alert (USD 6) and hard limit (USD 10) are set

### Story 1.10: Change my password

**Tier:** Extension (FR-4); it can be cut without cutting the nickname change (Story 1.6)

**Slice:** `account`

**Route (added in Story 1.10):** `PUT /api/account/password` with the JSON body `{current_password, new_password}`, so `PATCH /api/account` stays the nickname change. It reuses Story 1.7's caller read, wrong-password counting and limit path, and checks the new password's length before counting, so a too-short one costs neither a count nor bcrypt. On success this device goes on with a new session and cookie, so a copied cookie stops working too (changed in the code review of PR #207). The menu row reads «Endre passord», as in the mockup (changed in Story 1.10).

As a player,
I want to change my password from the menu,
So that I can keep my account safe (FR-4).

**Acceptance Criteria:**

**Given** I am in `/meny`
**When** I open «Endre passord» and enter my current password and a new one of at least the FR-1 minimum
**Then** the old password stops working at once, my other devices are logged out, this device stays logged in, and the game is unchanged
**And** a wrong current password gives `403 wrong_password` on that field, and a too-short one gives `422 invalid_input`
**And** the sheet is one level deep, single-flight with its submit locked while saving, and never retried automatically (AD-18)

**Given** a new password over 128 characters
**When** I submit
**Then** it gets `422 invalid_input` with `too_long` on the new-password field and «Passordet kan ha høyst 128 tegn.», as in Story 1.3 (FR-1, #123)

**Given** I enter a wrong current password
**When** the server checks it
**Then** it counts as a failed login for my address and this network, and at the login limit logins pause; while paused the change gets `429 rate_limited` and this session stays, exactly as in Story 1.7 (FR-4, #123; changed 2026-12-13, #246)

**Given** the password change succeeds
**When** it is saved
**Then** every reset link of mine that hasn't been used is deleted in the same transaction, so a link asked for before the change no longer works, with a test (FR-4, #123)

## Epic 2: Start et liv og spill måned for måned

A player picks a life goal and an avatar, gets the pengegave and makes the first real choice, then plays active months with events and quiet months, sees wellbeing change, and continues on another device without losing anything.

### Story 2.1: Write game figures and events as checked YAML

**Tier:** Core

**Slice:** `shared`

As a content author,
I want to write the game's figures and events as versioned YAML files that are checked on every pull request,
So that the game reads one source of truth and a broken file never reaches a player (AD-7, NFR-4).

**Acceptance Criteria:**

**Given** `content/config/v1/`, `content/config/test-v1/` and `content/library/v1/`
**When** the backend starts
**Then** the loader validates every version into the engine's Pydantic content model, computes each version's fingerprint over its non-text fields, and refuses to start on a broken file
**And** rates and wages are `Decimal` from quoted strings, and a float anywhere in a figure fails the load (AD-6)

**Given** a figure in `content/config/v1/`
**When** it is read
**Then** it carries its Rule Set v1 parameter row, source and date, including `start_year` (2026), the wellbeing threshold and band offset, the active months (January, April, July, October) and the pengegave range (NOK 10,000-30,000)

**Given** a pull request that changes content
**When** CI runs the content check
**Then** the schema gate and the fixed-list names fail on any error, and game text that writes a four-digit year or a month name fails (AD-7); the other FR-58 gates only warn while the library is unfrozen
**And** the schema gate's checks are one function that checks a single item against the loaded library, and both the loader and the content check call it (AD-7)
**And** the library has a starter set of regular events with a free option each, at least two that can be drawn in every in-game year from 15 to 19, and one boomerang pair, so a life can be played to 20 with events before the full library (8.6-8.10)

**Given** an unfrozen version, where items may change freely (AD-7)
**When** an author removes or renames an item id that running playthroughs may still reference
**Then** the same PR's description says to run `cli clear-game-data` in every environment with playthroughs on that version (local, and the playtest before the freeze; CI starts fresh), and the seeded users are seeded again
**And** a state that still references an id its pinned version doesn't have fails through one content-lookup function with one named error that logs the id and that command, answered as `500 internal_error`, never a bare `KeyError`, with a test (#123)

### Story 2.2: Choose my life goal and start a life

**Tier:** Core

**Slice:** `shared` (pipeline, envelope, the start action, `sendAction` and the game store, `gateFor` and the focus manager) + `life`
**Extension points:** facts (provides `life_goal`)

As a new player,
I want to pick one of three life goals,
So that my life starts with a goal I chose (FR-9a, FR-11).

**Acceptance Criteria:**

**Given** I am logged in with no playthrough
**When** I open `/hjem`
**Then** `GET /api/game` answers `200` with a view whose `status` is `none` and that carries the start screens' texts and the versions a start would pin, and the frontend shows the life-goal screen (surface 05) as a full-screen gate (AD-17)
**And** the three goals show as option radio cards with their targets from config (UX-DR37)

**Given** I confirm a goal
**When** the frontend sends the start action through `sendAction` with a new `request_id`
**Then** one `POST /api/game/actions` pipeline locks the user row, creates the `playthroughs` row with a seed from `secrets`, the pinned library and config versions and the state document, appends the `action_log` row last, and saves it all in one transaction (AD-4, AD-5)
**And** the response is `{result?, state, server_time, recap_threshold, client_times}`, and the game store replaces its envelope with it (AD-18)
**And** a gate entering or leaving counts as a route change: one focus manager moves focus to the new screen's `h1`, sets «<screen> · LifeMode», and announces the change, and nothing re-renders a focused control without restoring focus (UX-DR41)

**Given** the start action
**When** it carries a library version that is no longer the one a start would pin, or an active playthrough already exists (a `completed` or `ended` one is replaced, Story 4.6)
**Then** it is refused (`409 game_changed` or the matching NFR-7 code) with the current view and nothing saved, and the start screens show again

**Given** any request to the game API
**When** the server reads it
**Then** it takes only the player's inputs in NFR-7 and the protocol fields, ignores unknown fields, refuses a missing or wrongly typed one, and works out every result and figure itself (AD-2)
**And** no `GET` changes state, and only `POST /api/game/actions` is ever retried automatically (AD-2)

**Given** the same `request_id` is sent twice
**When** the second arrives
**Then** nothing is applied again and the response marks the result `replayed`, tested for start and for every later action (NFR-7)
**And** the game client is single-flight: while the action is pending, the controls are locked and read «Lagrer …» (UX-DR21)
**And** a `request_id` already logged with a different action is refused with `422 request_id_reused`, never replayed as the first action's result

### Story 2.3: Get the pengegave and make my first choice

**Tier:** Core

**Slice:** `shared` (ledger, draws, scene, timeline) + `life`

As a new player,
I want to get my pengegave and choose what to do with it,
So that my first choice is about real money (FR-11).

**Acceptance Criteria:**

**Given** I have just picked a goal, so `pending` is `setup_gift` (Story 2.4 later puts the look step in between)
**When** the step opens
**Then** the pengegave (NOK 10,000-30,000, config) was drawn once by `draws.py` from (seed, month, draw key) when the goal was confirmed, and is stored in the draw store
**And** surface 07 shows the gift and the first choice on one full-screen setup step with no tabs, as in the mockup (`#gave`): the inert timeline for January, the mirror, «Du har fått <beløp>», «Hva gjør du med pengegaven?» and the options of the fixed pengegave event with their engine-formatted kroner (UX-DR37)
**And** this story builds the mirror scene and the timeline that later screens reuse: the scene as inline SVG with named groups and colours from `--sc-*`, the Kalam marker on the glass, and only the artwork as `role="img"` with its text alternative and marker text from the view (UX-DR7); the timeline's heading and 12 segments, inert here (UX-DR6); Story 2.6 makes the timeline live on the hub and adds the stickers
**And** the amount reaches the current account through the ledger with a system cause, so every krone has a cause (AD-9, FR-36)

**Given** a nickname of up to 16 characters (FR-1)
**When** the Kalam marker shows it on the glass
**Then** it shows the whole nickname on at most two lines inside its box (at most 27 % of the scene's width): at the `marker` size when that fits, otherwise at `marker-small`, breaking at a space or hyphen, or inside the word when there is none; it is never cut off, and the text alternative always holds the whole nickname (DESIGN Scene, #123)
**And** a Playwright check at 320 px with a 16-character nickname with no spaces asserts that the marker stays inside its box and doesn't cover the window

**Given** the options on surface 07
**When** I pick one
**Then** the pipeline applies it as month 1's real choice (FR-46a), the ledger moves the money with the option as the cause, including to the savings account for an option that saves (interest and transfers come in Epic 3), and `setup_gift` is done
**And** the result shows as surface 13 with one «Fortsett», and month 1 has no other event: after `setup_gift`, `pending` is `none`, never `event`

**Given** I stop playing before the first choice
**When** I log in again
**Then** the game resumes at the first step not done, with the same pengegave and no recap first, so the amount is never shown before surface 07 (FR-11, AD-17)
**And** engine tests can fix the amount by pre-filling the draw store (AD-6)

### Story 2.4: Pick my avatar

**Tier:** Extension (FR-10). If left out, the start goes straight from the goal to the pengegave

**Slice:** `life`

As a new player,
I want to pick how I look,
So that the mirror shows me (FR-10).

**Acceptance Criteria:**

**Given** I have just picked a goal
**When** the view's `pending` is `setup_avatar`
**Then** I see six preset looks (surface 06) that recolour the mirror figure from Story 2.3 through `--sc-hoodie` and `--sc-hoodie-shade` from DESIGN's `scene-look-1-*` to `scene-look-6-*`, and nothing is typed (UX-DR37)
**And** from this story a confirmed goal leads to `setup_avatar` first; confirming a look saves it with the pipeline and the next step is `setup_gift`

**Given** I stop playing before I have picked a look
**When** I log in again
**Then** the game resumes at the look step with no recap first, and the goal isn't asked again (FR-11, AD-17)
**And** while no look is picked, or if this Extension story is cut, the scene and the ending use the default look `look-1`

### Story 2.5: Make a choice in an event and see what happened

**Tier:** Core

**Slice:** `shared` (cause links, results, result list) + `life`
**Extension points:** effect handlers (the kernel sends each option effect to the slice that owns its kind; `life` registers the events' own effects)

As a player,
I want to read an event, pick one of its options and see the result,
So that my choices change my money and my life (FR-13, FR-45, FR-36).

**Acceptance Criteria:**

**Given** an active month with an event (the first one after the pengegave is April; tests here use a prepared state until Story 2.6 opens months)
**When** `pending` is `event`
**Then** the event screen (surface 12) shows the dimmed mirror, the event facts (current account, savings, debt, fixed costs) from the engine, and options as buttons with their signed kroner, and the wellbeing effect of each option is stored but not in the view until picked (FR-13)
**And** month 1's choice is not shown here: it is the pengegave on surface 07 (FR-46a, Story 2.3)

**Given** an option I can't afford from my current account
**When** the event shows
**Then** the option shows the missing amount and is locked, and sending it anyway is refused with the NFR-7 code and nothing saved (FR-45)

**Given** I pick an option
**When** the pipeline applies it
**Then** the ledger moves the money with the option as the cause, the stored wellbeing effect is saved in the state, and the result is appended to the open month's results as ids, integers and cause links
**And** every cause link points to a choice that exists in the playthrough, or to a rule, tested in the engine for every effect, now and in later stories (F10, FR-36)
**And** the response's `result.result_id` raises the same result gate as in Story 2.3 (surface 13), with money and wellbeing chips, the outcome list in the engine's order, and one «Fortsett» that closes it (UX-DR20); the wellbeing chip and the score are added in Story 2.7

**Given** I tap an option twice
**When** both requests arrive
**Then** the choice is applied once and the second gets `already_chosen` or a replay (FR-13)
**And** every amount in the view is a formatted string beside its raw integer, with U+00A0, U+2212 and «kr» (AD-13), and the frontend never formats or computes a figure

**Given** an option with several typed effects, possibly from several slices
**When** it is chosen
**Then** it is possible only if every effect's `possible(state, effect, ctx)` is true on the state before the option, its effects apply in content order under one choice sequence number, and the loader rejects an effect whose parameters don't match its kind's `ParamModel` (AD-21)
**And** startup and the content check fail on an effect kind with no registered handler, or with a handler from another slice than the one `lists.yaml` names

### Story 2.6: Continue to the next month

**Tier:** Core

**Slice:** `shared` (month loop with its slots, kernel actions, selection step, facts) + `life`
**Extension points:** selection proposers (`life` registers the drawn-event proposer); continue guards (`life`: the real choice not yet made)

As a player,
I want to finish a month and move on to the next one,
So that my life moves forward month by month (FR-49, FR-12, FR-14, FR-46b).

**Acceptance Criteria:**

**Given** the month's real choice is made
**When** I press the CTA on the hub (surface 08)
**Then** one continue action closes month M and opens month M+1 in the same transaction, with the rule 1 steps that exist so far, and the hub shows the new month (AD-4)
**And** continuing before the real choice is made is refused with `cannot_continue`, and a request naming the wrong month gets `wrong_month`, both with the current view

**Given** month M+1 is an active month (January, April, July or October by default)
**When** it opens
**Then** one selection step draws its event uniformly from the eligible ones (age in range, required flags set, no blocking flags, not seen this playthrough) and stores it; with none eligible the month is quiet (FR-46b, AD-8)
**And** proposing candidates and the eligibility check are separate functions in the selection step, and the stored event carries `source: library` with its id and version (AD-8)
**And** the selection step never draws the gift event (`type: gift`, the pengegave of Story 2.3): it proposes regular events only (added 2026-12-03, spec 2.3)

**Given** the facts declared in `shared/engine/facts.py`, each with a name, a type and a default (AD-16)
**When** the kernel merges the registered fact providers
**Then** a declared fact with no provider, because its slice isn't built yet or is cut, takes its default (`owns_moped` and `experience_bought` false, `steady_monthly_wage` none)
**And** `build_kernel()` fails on two providers for one fact or on a provider for an undeclared fact, a test asserts every default, and tests replace a provider with a stub through a test kernel

**Given** the slices' registrations
**When** `registry.build_kernel()` calls each slice's `contrib.py`
**Then** it fails on a duplicate `order`, a duplicate key across slices or a slot the kernel doesn't define, and a test compares the built kernel with `backend/tests/kernel_order.txt`, which lists every slot with its kernel steps and each registration's `order` and owner (AD-21)
**And** a kernel test runs every registered handler through the worked examples and fails if it changed a section other than its own and the kernel's

**Given** a quiet month
**When** it opens
**Then** the hub shows a short summary and one tap continues (FR-14)
**And** the timeline shows «<month> · <age> år · <year>» from the view's calendar fields, with 12 segments for past, current and future months (UX-DR6), the stickers on the mirror, for the areas that are built, are real links with their count or state in text (UX-DR9), and the hub keeps the timeline, the mirror, «Denne måneden» with its chips, and the CTA at 320 px (UX-DR38) (2026-12-06, spec 2.6: until wage and spending exist, Epics 3 and 6, «Denne måneden» shows one sentence from texts instead of chips, and in month 60 the sentence says continuing ends this life.)

**Given** the first screen (surface 01)
**When** it shows
**Then** it has the mirror-selfie scene, built with Story 2.3's `Scene` primitive, and the hub's stickers, as the 2026-11-11 mockup draws it (moved from Epic 8; decided 2026-12-03, spec 2.3) (2026-12-06, spec 2.6 part 2, SE: «the hub's stickers» means the hub's sticker look, the same sticker component. On 01 they are the mockup's three teasers «Første jobb», «Konsert lørdag?» and «Kredittkort fra 18», with the job, message and card icons, as plain text, not links, since a logged-out player has no areas to open; 01's scene has no marker.)

**Given** the same start state, draws and choices
**When** a playthrough is replayed from its `action_log`
**Then** every month gives the same result, tested by a replay test on every PR (FR-12)
**And** after month 60's continue, once the after-month-60 slot has run, the kernel sets the playthrough's status to `completed` (the ending comes in Story 4.4) and further game actions get `game_ended`

**Given** the kernel state
**When** a plan action or a continue arrives
**Then** `plan_version` is a kernel field that every plan action bumps, continue carries it, and a stale one gets `409 plan_changed` with the current view (AD-4)
**And** every plan action (place, remove, «same as last month») carries `plan_version` too, checked like continue's, and remove names the item by its slot and content id, so a device showing an older plan gets `409 plan_changed` and reloads instead of changing an evening it hasn't seen, with a test (FR-49, #123) (2026-12-06, spec 2.6: no plan action exists yet; the plan actions carry and check `plan_version` in Story 6.1, which builds them.)
**And** every action member declares whether its effect starts next month; in month 60 the view marks those actions as having no effect and hides their previews (FR-49), so spending levels, jobs, hours and a December BSU deposit follow this without their own code
**And** CI times month process and save over a seeded run and fails when the p90 is above the bound in config, which sits below NFR-9's 300 ms

### Story 2.7: See how I'm doing

**Tier:** Core

**Slice:** `shared` (wellbeing: the one writer and rule 12) + `life`
**Extension points:** facts (reads `life_goal`)

As a player,
I want to see my wellbeing and what it's made of,
So that I understand how my choices affect my life, not only my money (FR-33).

**Acceptance Criteria:**

**Given** a month is open
**When** the hub loads
**Then** the wellbeing tile (surface 18) shows the score out of 100 with its status pill and the three parts (stress, free time, social life), each with a bar, a dot and a word (UX-DR13)
**And** each `{value, band}` comes from the engine: `bad` below the threshold, `warn` from the threshold to +9, `good` from +10, with stress mirrored as 100 − stress (AD-13)

**Given** the month closes
**When** wellbeing is calculated under rule 12
**Then** the score is the parts weighted by the life goal, each part and the score stay within 0-100, and weights, start values, monthly changes and the threshold come from config
**And** an option's result shows its wellbeing chip from here on (Story 2.5): one chip per part that isn't 0, and none when both are 0
**And** once month 19 is closed the view carries the average so far (months 19 to the last closed month), rounded under rule 2, and null before that, so it first shows on month 20's hub (FR-33, AD-13; reworded in Story 2.7, decided 2026-12-07)

### Story 2.8: Keep playing on a bad connection and on another device

**Tier:** Core

**Slice:** `shared`

As a player,
I want my choices saved safely when the connection drops and when I switch devices,
So that I never lose a choice or make one twice (FR-6, FR-7, FR-8).

**Acceptance Criteria:**

**Given** I pick an option and the response is lost
**When** the game client retries
**Then** it resends with the same `request_id` 2, 5 and 10 s after each failure and then every 30 s while the page is visible, shows «Prøver fortsatt …» with «Prøv igjen» after `saving_notice_s`, and retries at once on `online` (AD-18)
**And** the choice is applied once, and after a reconnect the game shows that choice's result, or the same event if the server never got it

**Given** the device goes offline
**When** I look at the game
**Then** the offline bar shows, the screen stays readable, options and continue are locked with `aria-disabled`, nothing is queued, and the change is announced once (UX-DR22)

**Given** I played on another device
**When** I come back to this tab, or make my next input after `idle_refetch_s`
**Then** the client fetches `GET /api/game` first, and if (`playthrough_id`, `state_version`) changed it drops my input and shows «Spillet ble oppdatert på en annen enhet.»
**And** a turn refusal (`wrong_month`, `already_chosen`, `wrong_step` from Story 2.4, and `plan_changed` once Story 6.1 adds the plan) shows the same notice with the current view, and an older response never replaces a newer one (client sequence numbers)

**Given** the game client
**When** its unit tests and a two-browser Playwright test run
**Then** they cover the same `request_id` on retry, the retry schedule, the error classes, the fetch triggers, single flight, stale responses and the other-device case
**And** a request whose response was lost is retried with the same `request_id` (AD-18) before any «oppdatert på en annen enhet» notice, so its replay shows my own result

### Story 2.9: Log in as a seeded test player

**Tier:** Core

**Slice:** `shared`

As an examiner,
I want ready-made test players at useful points in a life,
So that I can see the game mid-life without playing from the start (NFR-6, AD-14, AD-20).

**Acceptance Criteria:**

**Given** the local stack starts on an empty database
**When** the entrypoint runs `cli seed --if-empty`
**Then** each seeded user is made by scripted play from month 1 through the pipeline with a fixed seed, never by writing state, in two sets: CI's users play `config/test-v1` and the test library `content/library/test-v1/` (Epic 2's starter set, which content PRs never touch; it stays unfrozen so engine stories can add the text keys the engine requires, Story 2.9 spec 2026-12-07) by stored choices, and the examiner's users play the newest library by rule-based scripts, such as taking the first free option
**And** seeding is refused outside `local` and `ci`, and the README lists each seeded user, its state and its password

**Given** CI
**When** the seed script runs
**Then** it asserts the exact target state of CI's users and the target ranges of the examiner's users (an age, a wage, a debt band), and a content-only pull request never needs a seed edited; later stories add their own seeded users the same way (just before 18 with a steady wage in 7.1, in debt with a crisis due in 7.7, month 59 close to each ending in 10.5)

**Given** the seeded states
**When** `cli dump-view-fixtures` runs
**Then** it writes CI's users' player views to `frontend/src/shared/test/fixtures/views/`, CI fails if they are stale, and Vitest uses them (AD-20); the examiner's users' views are never dumped, since they move with every content PR

### Story 2.10: See only my own game

**Tier:** Core

**Slice:** `shared`

As a player,
I want only me to reach my game,
So that no one else can see it or play it (FR-2, NFR-3).

**Acceptance Criteria:**

**Given** two players with a game each
**When** one of them calls any game, quote or account endpoint
**Then** the server takes the player only from the session, never from anything the device sends, and answers only with that player's own game and data
**And** a request with no session, or an ended one, gets `401 not_logged_in` with no game data

**Given** I send the other player's `playthrough_id`
**When** the server handles the request
**Then** it is refused with `409 game_changed` and my own current view, and nothing changes in either game (AD-4, NFR-7)

**Given** a shared PC where one player logs out and another logs in
**When** the second player's game loads
**Then** nothing from the first player's game shows, and no late response from it enters the store (`reset()`, AD-18)
**And** tests with two players cover each of these, and every endpoint a later story adds is included in them

## Epic 3: Pengene i hverdagen

A player moves money between the current account, savings and BSU, earns interest, pays fixed and everyday costs, picks a spending level, meets unexpected expenses, and sees progress towards the life goal.

### Story 3.1: Move money to savings and earn interest

**Tier:** Core

**Slice:** `money`
**Extension points:** month-step slot (savings interest); view parts (the interest chip in Hjem's «Denne måneden» rows)

As a player,
I want to move money between my current account and my savings account and see the interest it earns,
So that I learn how saving grows over time (FR-22, FR-45).

**Acceptance Criteria:**

**Given** I open `/penger`
**When** the bank screen (surface 17) loads
**Then** it shows my accounts as account rows with engine-formatted amounts, the transactions of the open month, and a transfer action between the current account and savings (UX-DR23)
**And** a transfer is a money action: it is allowed any time before continue, uses no real choice, moves money through the ledger, and an amount above what the account holds, zero or below, or not in whole kroner is refused with the NFR-7 code (FR-45)
**And** the transfer uses the shared amount-entry pattern, with `min`, `max` and `step` from the view and a state for each NFR-7 amount refusal, reused by every later money action that takes an amount (UX-DR44)

**Given** money in savings
**When** a month is processed
**Then** savings interest at 2.87 % a year (config) is added at the rule 1 step under rule 2's rounding, and NOK 10,000 kept for 12 months gives NOK 10,289 (worked example 2, F2)
**And** small interest is shown as it is, and the interest chip opens the interest sheet with the four-line calculation from the engine (UX-DR10, UX-DR16)

**Built (2026-12-07, spec 3.1):** a new `money` slice. The tab bar and rail show only Hjem and Penger, and only when no full-screen gate (start, setup) is up, so the bank is reachable under the result and event gates. A transfer carries the system cause `transfer` and keeps the source's cause parts (`carry_parts`). The interest runs at the `savings_interest` slot when a month opens, so the first interest chip shows in February. «Denne måneden» keeps its sentence above the chips until wage and spending exist (Epic 6). The hub's accounts tile and the bank in the ≥1100 px pane are deferred (`deferred-work.md`).

### Story 3.2: Save in a BSU

**Tier:** Core

**Slice:** `money`
**Extension points:** facts (provides `has_bsu`, `bsu_closed`, `bsu_deposited_this_year`); month-step slots (savings interest; December BSU, which records the deductions received in `money`'s section)

As a player,
I want to open and save in a BSU,
So that I can learn how tax-favoured saving works (FR-22).

**Acceptance Criteria:**

**Given** I have money in my current account
**When** I deposit into the BSU
**Then** it earns 5.61 % a year (config) under rule 2, deposits are capped at NOK 27,500 per calendar year, and a larger deposit is cut to fit with the remaining cap shown (an NFR-7 non-refusal case with its own test)
**And** a deposit when the cap is used up or after the BSU has closed is refused with the NFR-7 code

**Given** a BSU
**When** an option, activity or payment needs money
**Then** the BSU never pays for it, and nothing draws on it to cover a payment

**Given** I make a full withdrawal
**When** I confirm it
**Then** the money moves to the current account, the BSU closes for the rest of the playthrough, and the deductions recorded in `money`'s section are clawed back from the payout at once (NOK 0 until Story 6.5 brings tax)
**And** the December BSU step pays and records the rule 9 deduction from the `tax_this_year` fact, whose default is 0 until Story 6.5 provides it, so with no tax the expected deduction is plainly NOK 0 and the BSU still pays through interest (worked example 6)
**And** a deposit larger than the current account, or from a current account at or below NOK 0, is refused (NFR-7)

**Given** the December BSU step
**When** the deduction is worked out
**Then** it is 10 % of the year's deposits (capped at NOK 27,500) rounded once under rule 2, then limited to the year's tax: NOK 1,235 deposited gives 123.5, so NOK 124, with a test (rule 9, AD-6, #123)
**And** a BSU closed by a withdrawal earlier in the same calendar year gets no deduction that December, and the year end shows no expected deduction for it, with a test (rule 9, FR-22)

**Built (2026-12-08, spec 3.2):** the first deposit opens the BSU (no open action). The deposit is a third toggle «Til BSU» in the bank's transfer, cut to the year's cap with a note. A withdrawal is a new `ledger.withdraw_all()`, not `receive()`: it takes the deductions received back out of the BSU, moves the rest to the current account and closes the BSU, after a confirm sheet. BSU interest runs at the `savings_interest` slot and gets no hub chip. The December step and the year end's line share `expected_deduction`; `tax_this_year` has no provider until Story 6.5, so the deduction is 0 until then and the line says there is no tax to reduce. The year-end line uses a new `year_end.money` row slot, which 6.5's tax line will share. New refusal codes `bsu_cap_used`, `bsu_closed` and `no_bsu`. FR-40's BSU disclosure cards (D22, D24) wait for the disclosure story.

### Story 3.3: Pay my costs and choose how much I spend

**Tier:** Core

**Slice:** `money`
**Extension points:** month-step slots (fixed costs, everyday costs and spending, each with its `order`); facts (provides `spending_level`; reads the month's wage after tax from `work` once Epic 6 provides it, and `owns_moped`, false until Story 8.3, so transport is charged only without a moped); effect handlers for options that change spending; the month's debt interest is read from the ledger (AD-9); feeds the spending level's social-life effect to rule 12's spending row through `wellbeing.month_inputs` (changed 2026-12-10, spec 3.3: it was «calls `wellbeing.add()`», but a spending level is not a choice, AD-9)

As a player,
I want my fixed costs paid each month and to choose how much I spend,
So that I learn what everyday life costs (FR-23).

**Acceptance Criteria:**

**Given** I turn 18
**When** a month is processed
**Then** mobile and transport are charged as fixed costs at the rule 1 step, always charged even below NOK 0, each with its system cause

**Given** the month I turn 18
**When** I open the month summary
**Then** it says that I now pay my own bills, which my parents paid before (FR-23)

**Given** a new life
**When** the spending level is first used
**Then** it is Vanlig, until I change it (FR-23)

**Given** I have a wage after tax
**When** I choose «Hvor mye bruker du i måneden?» Lite, Vanlig or Mye (60 %, 75 % or 95 % of the wage after tax, config)
**Then** the change applies from the next month, spending comes on top of costs, never takes the current account below 0 and never draws on savings, and with no wage nothing is spent
**And** Lite gives −2 and Mye +2 social life in a month with spending, and Mye gives nothing in a month with debt interest (engine tests with a prepared state, since wages come in Epic 6)

**Given** an event option starts, changes or stops an everyday cost
**When** the cost runs
**Then** it is first charged in the month after the choice, links to that choice as its cause, and can be stopped from the bank only when it has no binding period left

**Given** a player with no job who keeps NOK 10,000 in savings
**When** the months up to 18 are processed
**Then** the current account never goes below 0 (worked example 15)
**And** the month summary shows total spending with pre-written example purchases that have no amounts of their own and never name an activity kind (UX-DR29)

**Built (2026-12-10, spec 3.3):** `ledger.pay()` gets the FR-45 row `always`, which lets fixed and everyday costs take the current account below 0 (a negative balance has no cause parts, and the next income fills the deficit first); spending stays on `current`, capped at what the current account holds. Bills start in month 37 (`own_bills_age: 18`). Everyday costs are named by the choice that started them and stopped from the bank with `stop_cost`; a stop applies from the next month. Two deviations: options that *change* or *stop* a cost, and options that change spending, are not built (no v1 event uses one, `deferred-work.md`), so no effect handler is registered for them; and the spending level's social effect goes through rule 12's existing spending row (`wellbeing.month_inputs`), not `wellbeing.add()`, since a spending level is not a choice (AD-9). `wage_after_tax` has no provider until Epic 6, so nothing is spent until then. Hjem gets «Hva gikk pengene til?» (a new `hub_summary` row slot), shown only when it has rows. New refusal codes `cost_not_running` and `cost_bound`. Until Story 3.4's savings cover, costs can leave the current account below 0 while savings hold money (closed by Story 3.4, 2026-12-10).

### Story 3.4: Let savings cover what the current account can't

**Tier:** Core

**Slice:** `shared` (`ledger.pay()` with the FR-45 payment order and savings cover) + `money`

As a player,
I want savings to cover a payment my current account can't,
So that I can afford a choice with the money I actually have (FR-45).

**Acceptance Criteria:**

**Given** an option costs more than my current account holds
**When** current account plus savings cover it
**Then** the option is pickable, and when it is paid, savings cover the rest with an automatic transfer that shows in the month summary («Flyttet fra sparekontoen …»)
**And** if the two together can't cover it, the option shows the missing amount and stays locked

**Given** the month's payments
**When** they are processed
**Then** each payment kind is paid as the FR-45 payment-order table says: tax, fixed and everyday costs and unexpected expenses are always charged, even below NOK 0, and spending never takes the account below 0 or draws on savings
**And** a negative current account earns no interest, can't pay for choices, and is paid first by the next income

**Given** my current account is below NOK 0
**When** an option, activity or open option shows its price
**Then** the money it can use is the current account plus savings, never counted below NOK 0 (plus the card where FR-45 allows it), and the missing amount is the price minus that money, from one engine function that both the view and the refusal use (FR-45, #123)
**And** an engine test asserts after every payment in the worked examples and seeded runs that the current account is below NOK 0 only when savings are NOK 0, since savings cover every payment that would take it below 0

**Given** the month summary on Hjem
**When** I open «Hva gikk pengene til?»
**Then** it lists the month's transactions, fixed costs and every automatic transfer from savings, all from the engine (UX-DR29)

**Built (2026-12-10, spec 3.4):** `ledger.pay()` gets FR-45's payment order: `PayRow` is `current` (spending: current account only, never below 0), `choice` (event options and the gift's purchase: covered from savings, then paid; a bug to call it above current account + savings) and `always` (fixed and everyday costs: covered from savings as far as they reach, then charged even below 0). The cover is one automatic transfer under the new system cause `savings_cover`, booked right before the payment it covers, so the bank lists it as its own move («Flyttet fra sparekontoen») and «Hvorfor?» names its rule. `ledger.money_for_choices` and `ledger.missing_for_choice` are the one function pair (#123) that the option lock, «Mangler … kr» and the `invalid_option` refusal read. `pay()` raises if a covered payment leaves the current account below 0 while savings hold money, and a pure replay of every seed scenario checks the invariant after every action. One deviation in the summary: the month's automatic transfers are one row with their sum («Flyttet fra sparekontoen», «Brukskontoen hadde ikke nok.»), not a row per transfer, as the costs row sums its costs; the row is marked as a move (`MonthSummaryRow.key`). Explain texts T-202 and T-203 now say savings cover what the current account lacks. Activities and open options (Epic 6), the card and its bill row (Epic 7) join the rows with their stories. The CI life's savings now pay its bills until they run out, so `ci-siste` and `ci-ferdig` end at −55 668 kr with savings at 0, and the April repair of `ci-hendelse` is pickable from savings.

### Story 3.5: Meet unexpected expenses

**Tier:** Core

**Slice:** `money`
**Extension points:** month-step slot (unexpected expense); facts (reads `owns_moped` and the other ownership facts)

As a player,
I want unexpected expenses to happen now and then,
So that I learn why a buffer matters (FR-24).

**Acceptance Criteria:**

**Given** an in-game year
**When** its months are opened
**Then** one unexpected expense (config) comes in a drawn month, of a kind that fits the player's state, drawn once and stored (AD-6)
**And** an expense tied to something the player owns is drawn only while they own it

**Given** in-game year 1
**When** its expense month is drawn
**Then** it is drawn from months 2-12, never month 1, so the start's setup steps and the pengegave always come before any expense and the account can't go below 0 before the first choice, with a test over a range of seeds (FR-24, FR-11, #123)

**Given** an unexpected expense
**When** its month is processed
**Then** it is deducted at its rule 1 step with a system cause, even below NOK 0, uses no active month, and shows in the month summary
**And** a current account pushed below 0 by it can start a crisis under rule 8 once crises exist (Epic 7)
**And** the expense kind is checked again when its month comes, so an expense tied to something I no longer own, such as a moped sold since the draw, becomes a general one

**Built (2026-12-10, spec 3.5):** expenses are a content kind, `content/library/vN/expenses/U-NNN.yaml` (PRD addendum «Unexpected expense schema»), with `expense_kinds` in `lists.yaml`; each names an `int` config figure as its amount, so a cited amount isn't supported. Library v1 has U-001 «Mobilskjermen knuste» (general: no flags, every age), U-002 «Mopedservice», U-003 «Nytt dekk på mopeden», U-004 «Nye bremseklosser» and U-005 «Ny drivreim» (from 16, `requires_flags: [owns_moped]`), with the moped prices in config and `unexpected_expenses_per_year: 1`. The `money` step in the `unexpected_expense` slot plans each game year the first time it runs in it: the month (never game month 1, so year 1 draws 2-12) and the expense, each drawn once and stored, the expense in `money.unexpected`. In the planned month it checks the expense again, draws a general one if the player no longer owns what it needs, and charges it by `pay(row="always")` under `system:unexpected_expense`, savings first, then even below 0. Hjem's «Hva gikk pengene til?» gets a row with the expense's name and amount, and the bank names the transaction by it. Two deviations: (1) library `test-v1` has no expenses, so the CI users keep the worked examples' figures (Rule Set example 20 charges none «unless stated»), while the examiner users, who play v1, meet one a year; (2) a plan made after its month (a document from before 3.5, opened mid-year) is never charged, as missed costs are never charged back (#338). The kind is drawn with the flags set when the year is planned, so a moped bought during a year can give a moped expense from the next year on; only a moped lost before the planned month is checked again in that month, as the story asks. `owns_moped` has no provider until 8.3, so only U-001 is drawn until then. Rule 8's crisis is Epic 7's.

### Story 3.6: See how close I am to my life goal

**Tier:** Core

**Slice:** `shared` (`goals.py`, rule 13) + `money`
**Extension points:** facts (`goals.py` reads `life_goal` from `life` and `experience_bought` from `phone`); view parts (the progress bar is `money`'s, and calls `goals.progress`)

As a player,
I want to see my progress towards my life goal,
So that I know whether my choices are taking me there (FR-9c).

**Acceptance Criteria:**

**Given** I have a life goal
**When** I open the bank
**Then** the life-goal progress bar shows the engine's progress from `goals.py`, the same function the check after month 60 runs, with the percentage beside the heading (UX-DR23)
**And** for the debt-free goal it includes the lowest available money at a month's end from month 49
**And** `goals.py` has `available_money`, `net_savings` and `debt`, which read ledger balances only, never the month totals, and which any engine code may call (debt is the card, consumer loans, payment plans and family loans; BSU counts in net savings but not in available money; belongings don't count), and `progress` and `check`, which also read facts and are called by the kernel and view parts
**And** after each month close from month 49 the kernel's `goals.record_month_end` keeps `lowest_available_from_49` (`None` before month 49 closes), and a document upgraded to this schema after its month 49 records from the next close and is marked as a partial window, which `check` judges on the months recorded

**Given** the progress bar
**When** `goals.progress` works it out
**Then** it is clamped to 0-100 %: goal 1 is net savings against the target; goal 2 is available money against the buffer, from month 49 the lower of `lowest_available_from_49` and this month's available money after the plan, with debt shown beside it; goal 3 is available money against the experience price until it is bought, then whether available money is at least NOK 0
**And** until Story 5.4, `experience_bought` takes its default (false), and goal 3 after a purchase is tested with a stub provider (Story 2.6)

**Given** I have planned payments this month (added in Story 6.1, which builds planning)
**When** I look at the progress before continuing
**Then** it is shown after those payments and marked «Etter planlagte aktiviteter», with the figure before them beside it

**Given** month 60 is continued and the life completes (#299, added 2026-12-10)
**When** the playtest record is updated
**Then** the playthrough's entry gets `net_savings_at_20` from `goals.net_savings`, set by the action that completes it and kept after, and entries stored before stay valid with it null

**Built (2026-12-10, spec 3.6):** rule 13 lives in `shared/engine/goals.py` with a new kernel section `goals` (`lowest_available_from_49`, `partial_window`, `goal_result`; every field defaulted, so no schema bump) and two kernel steps: `record_month_end` after `close_month` and `goal_check` after month 60, before the `ending` slot. A document stored before 3.6 is detected as a partial window when a close after month 49 finds no recorded value, so no upgrade function is needed. `debt` is 0 until Epic 7. Progress is floored (100 % only at the target), and `progress` and `check` share one measure per goal. The bank shows the life-goal card after the accounts, with a progress bar (`role="progressbar"`). Planning (6.1) is not built, so the after-the-plan figure is worked out on one named after-state in `build_bank` that is the state itself until 6.1 runs `apply_plan` on a copy there; the marking «Etter planlagte aktiviteter» with «Før planen: N %.» is built and tested with a lower after-state. Goal 3 after a purchase is tested with a stub `experience_bought` until 5.4. The playtest record now keeps net savings at 20.

## Epic 4: Året, slutten og et nytt liv

A player gets the year end each December and a recap on return, reaches one of four endings at 20 with the three choices that mattered and what would have happened otherwise, and can start a new life.

### Story 4.1: Close the year in December

**Tier:** Core

**Slice:** `shared` (the age unlock table, `unlocks.py`) + `year`
**Extension points:** view parts (the year end's named row slots; `phone` and `work` add their rows in Epics 5 and 6); the teaser, a single-winner field in the kernel's precedence table (`phone` adds the boomerang hint in Story 5.5)

As a player,
I want a summary of the year when December comes,
So that I see what the year gave me and what comes next, and can stop for now (FR-15).

**Acceptance Criteria:**

**Given** December is open and its event or crisis, if any, is done
**When** the view's `year_end` is true
**Then** the year end (surface 23) shows as a Hjem gate after any December event or crisis step: the year's money, the year's tax (or «0 kr» with why), the expected BSU deduction when there is a BSU, what changed, and the year's average wellbeing against the trivselsmål (UX-DR35)
**And** a teaser names the next age unlock with its price, or hints at an open boomerang pair when there is none, and from month 55 points to the ending at 20; the hint at a boomerang pair is added in Story 5.5 and the year's tax and BSU deduction in Story 6.5
**And** the teaser reads the FR-18 unlock table (ages and prices), which this story adds to config; Story 4.2 (Extension) shows it on `/aaret` and Story 5.3 makes the options open from it

**Given** the year end shows
**When** I press «Fortsett» or «Ferdig for nå»
**Then** it closes into the page-session record for (`playthrough_id`, month), nothing locks me out, and «Ferdig for nå» returns to the hub with a line that everything is saved (AD-17)
**And** a reload may show it once more, and it closes for good when December is continued

**As built (2026-12-08):** the year end shows the heading («<year> er over»), the glad mirror, the year's money as chips (in, out, and the interest earned when it is above 0, summed by the ledger's `year_totals`), «Hva endret seg i år» from the kernel's `year_end.changed` row slot (in 4.1 only the year's average wellbeing for January-November against the trivselsmål, banded by the engine) and the teaser. The teaser's age and price are view fields beside its sentence («Pris: 12 000 kr»), never placeholders. Left for later stories: the year's tax (or «0 kr» with why) and the expected BSU deduction (Story 6.5), notes for dropped planned activities (Story 6.2), the boomerang hint in the teaser (Story 5.5), and the rows other slices add to `year_end.changed` (Epics 5, 6 and 8). The FR-18 table is config `unlock_table`, with `price_moped_licence` and `price_car_licence`; the experience row reads `experience_price`.

### Story 4.2: See my year

**Tier:** Extension. No FR requires this screen (UX surface 19), so the group set the tier (#133). If it isn't built, the year end in 4.1 still shows the year's money, «Året ›» isn't shown, and the timeline doesn't link to `/aaret` (the rule on links above)

**Slice:** `year`

As a player,
I want to see how my money went month by month this year,
So that I can spot where it comes from and where it goes (UX surface 19).

**Acceptance Criteria:**

**Given** I open `/aaret` from «Året ›» or the timeline
**When** the page loads
**Then** it shows the life bar and the year chart: a diverging bar per month (income up, spending down), interest as its own small strip, each month a button with ‹ › arrow buttons as the equivalent control, a three-figure detail and a table view of the same data (UX-DR30)
**And** every figure comes from the view's money per month: twelve entries for the current calendar year, closed months from the ledger's totals, the open month marked `open: true`, later months null and inert, and the year so far summed by the engine (AD-13)

**Given** the year chart's detail changes
**When** I pick another month
**Then** the change goes through the one live region (`announce()`), not a second `role="status"` region (AD-19)
**And** the page shows what unlocks at which age, with the age and price, from the FR-18 unlock table that Story 4.1 adds to config

**Given** a state document upgraded to the month-totals schema in the middle of a year, so months closed before the upgrade have no totals entry (AD-9)
**When** the view builds money per month
**Then** each such month is marked `unknown` (null still means a later month), the chart shows it as «Ingen tall» and inert, and the year so far sums only the months with totals and says which month it counts from («Året så langt, fra mars»), with a test (AD-13, #123)

**As built (2026-12-08):** the `year` part's `months`, `so_far`, `life` and `unlocks` are built for every life with a month open, from the ledger's `year_months` and `year_totals`; after month 60 they show game year 5. Each month and the year so far have in, out, tax, interest earned and interest charged as raw ints and signed texts; the parts are left out until a screen needs them. `/aaret` shows the life bar, the chart (in, out and interest earned), the ‹ › arrows, the three-figure detail read through `announce()`, the year so far, the table and the unlock post-its; «Året ›» and the timeline's month bar on the hub, a result and the year end link to it. A month's button is named by visually hidden text, not `aria-label`, since its visible «jan» is no word of «Januar: inn …» (axe `label-content-name-mismatch`). The chrome copy is a draft for the group (#291).

### Story 4.3: Get a recap when I come back

**Tier:** Extension (FR-16)

**Slice:** `year`
**Extension points:** view parts (the recap's named row slots)

As a returning player,
I want a short recap of where I am,
So that I can pick up the game after a break (FR-16).

**Acceptance Criteria:**

**Given** I log in, complete a reset, or open the game (a page load, a back-forward cache restore, or a return to the tab) at least `recap_threshold` (1 h, settings) after my last action
**When** the first envelope arrives
**Then** the page-session record's `recapDue` is set and the recap (surface 24) shows as a full-screen gate: «Hei igjen, <nickname>. Alt er som da du gikk.», where I am, the current account, how many messages arrived this month, what is planned, and a teaser by the FR-15 rule (UX-DR35); the message count is added in Story 5.2 and what is planned in Story 6.1
**And** the gap is `server_time − last_action_at` from the envelope, never the device clock, and idle, `online` and other fetches never raise it
**And** the first envelope after a login or a page load doesn't count as a changed playthrough, so it never clears `recapDue` (AD-18)
**And** during setup no recap shows: the game goes on at the first step not done, so the pengegave isn't revealed early (FR-11, AD-17)

**Given** an open tab I come back to after at least `recap_threshold`
**When** I press anything
**Then** the recap shows first, and what I pressed is not sent and changes nothing (AD-18)

**Given** the recap shows
**When** I press its one button
**Then** `recapDue` clears and I continue to the gate or area the game needs next

**Given** a break of any length
**When** I come back
**Then** the game is exactly as I left it: no interest, events or messages ran during the break, and planned activities stay planned

**As built (2026-12-09):** the view carries `last_action_at` (the row's `last_played_at`; null with no row), and the `year` part's `recap` is non-null for an active life whose `pending` isn't a setup step. It holds the heading, the lead, the selfie mirror with the nickname as its marker, the facts from the kernel's new `recap.facts` row slot (`FactRow`; `year` adds «Du er her» at order 10 and «Brukskonto» at 20, Stories 5.2 and 6.1 take 30 and 40), the FR-15 teaser, what the player has (current + savings) when the teaser has a price, and «Fortsett i <month>». The texts are the library's `recap` kind (T-140–T-145). The client raises `recapDue` in `acceptEnvelope`: a login or a completed reset (`reset({ recap: true })`) always, the first envelope into an empty store or a bfcache `pageshow` fetch by the gap rule, and the check before an input after a tab return by the gap rule, which then drops the input silently. `recapClosedFor` keeps one break from raising it twice, and a view whose life is no longer active clears it, like a setup step. «Du er her» shows the calendar's heading («November · 16 år · 2027») instead of the mockup's «November 2027, 16 år», as «Året ›» does. A completed life gets no recap until Story 4.4's ending.

### Story 4.4: Reach one of four endings at 20

**Tier:** Core; the avatar on the ending is Extension (FR-10)

**Slice:** `shared` (`triggers.py` for the triggers that exist; the rule 13 step after month 60) + `year`
**Extension points:** month-step slot after month 60 (the ending handler, after the kernel's rule 13 check); reads `state.goal_result` (`GoalResult`, Story 3.6)

As a player,
I want my life to end at 20 with an ending that reflects my money and my wellbeing,
So that I see what my choices added up to (FR-41, FR-9a).

**Acceptance Criteria:**

**Given** month 60 is continued
**When** the engine checks the endings
**Then** it checks in order: loss (a rule 8 trigger true at the end of month 59 is still true at the end of month 60), real win (goal reached under rule 13 and ending wellbeing at or above the threshold), hollow win (goal reached, below the threshold), goal not reached; the kernel's rule 13 check (`goals.check`, Story 3.6) runs first and stores `state.goal_result`, and the ending handler registered in the after-month-60 slot reads it and stores the ending in `year`'s section, and the kernel's continue action sets `completed` (Story 2.6)
**And** ending wellbeing is the average of months 19-60 under rule 2, a value exactly at the threshold or a goal measure exactly at its target counts as reached (worked example 18), and every end state gives exactly one ending (F9, one test per end state, plus both boundaries)

**Given** the three goals
**When** the goal is checked under rule 13
**Then** savings ≥ NOK 100,000, the debt-free buffer (available money ≥ NOK 30,000 at the end of each of months 49-60 and no debt at 20, family loans and payment plans included, BSU not counted) and the experience (bought by the end of month 56 and available money ≥ 0 at 20) are checked from measurable state with targets from config; the experience is tested with a prepared state until Story 5.4

**Given** a trigger first true at the end of month 60
**When** the ending is chosen
**Then** it isn't a loss and the summary names it, and a minimum missed in months 58 and 59 and paid in month 60 is not a loss (worked example 11); these loss-rule tests use prepared states until crises exist (Epic 7)

**Given** a trigger true at the end of month 59, month 60's crisis skipped because the check when it opened found no trigger true, and the same trigger true again at the end of month 60
**When** the ending is chosen
**Then** it is a loss: only the two month-ends count, and the opening check decides only whether month 60 is a crisis month (rule 8, FR-41, #123)
**And** a trigger that is true at the end of month 60 but wasn't at the end of month 59 doesn't give a loss on its own, even when another trigger was true at the end of month 59, with a test for each case

**Given** a `completed` view
**When** the ending (surface 25) shows as a full-screen gate
**Then** it shows the player's avatar with its chosen look in the mirror, as in the mockup (`#slutt`, FR-10), the ending's heading and sentence, three facts (saved against the livsmål, average wellbeing against the trivselsmål with a status in past tense, debt; saved and debt from `state.goal_result`), and one «Spill på nytt» (UX-DR34); «goal not reached» gives general advice and is never framed as failure (NFR-8)
**And** the menu stays reachable over the ending; the seeded users at month 59 close to each ending come last, in Story 10.5, since they need wages, open options and crises

**Given** month 60 is continued and the life completes (#299, added 2026-12-10)
**When** the playtest record is updated
**Then** the playthrough's entry gets `ending` from the fact `ending` (the stored ending's kind), set by the action that completes it and kept after, and entries stored before stay valid with it null

**Built (2026-12-10, spec 4.4):** rule 8 lives in `shared/engine/triggers.py`: `below_zero` is the one trigger that can be true until Epic 7 adds the card and the loans, and a kernel step `triggers` between `december_bsu` and `close_month` keeps the last two month-end records in a new kernel section `triggers` (defaulted, no schema bump). `year` gets the state section `year`, whose `ending` slot handler stores an `EndingRecord` (kind, ending wellbeing, threshold, reached, the loss triggers and the ones new at 60), and the fact `ending`. A life completed before 4.4 (or before 3.6, with no `goal_result`) gets its ending worked out on read in the view. The view's `year.ending` carries the heading, the lead (a loss's by whether ending wellbeing reached the threshold), the mirror (glad for a real win and a goal not reached, the selfie otherwise) with «20 år», the facts (the goal's measure labelled as the bank's card, wellbeing with a past-tense status and band, debt) and a note for a trigger first true at 60. The texts are T-360–T-379, kind `ending`. In the client the ending is a full-screen gate right after the start screens, so `/penger`, `/aaret` and `/mobil` send a completed life to `/hjem`. «Spill på nytt» is a locked button until Story 4.6 builds play-again, since the server refuses a start while the completed row exists (Story 4.6 made it live, 2026-12-10). The three choices are Story 4.5's.

### Story 4.5: See the three choices that mattered most

**Tier:** Core; grouped activities can be cut

**Slice:** `year`

As a player,
I want to see which of my choices mattered most and what another choice would have given,
So that I learn from my life (FR-42, FR-39).

**Acceptance Criteria:**

**Given** a completed playthrough
**When** the ending summary is built
**Then** choices are ranked by their kroner effect (the sum of money effects linked to them through FR-36; own-account transfers, taking a loan and paying down debt count as zero, but the interest they lead to counts), ties go to the earliest by month and then confirmation order, and fewer than three show when fewer have an effect
**And** applied activities of the same kind rank as one group by their summed effect, counted from the first one, and one activity alone is never ranked; activity groups are tested with prepared states until Story 6.2

**Given** a hollow win
**When** the summary is built
**Then** one of the three is the choice that lowered wellbeing most (an activity group by its summed effect), taking third place if it isn't there already, or the largest system cause when no choice lowered wellbeing

**Given** a choice row on the ending
**When** I open it
**Then** it shows the FR-39 line from the engine: the interest linked to a card or loan choice (prepared states until Epic 7); otherwise the difference to the option with the most different direct kroner effect, grown with savings interest to the 20th birthday (NOK 15,000 of the pengegave spent in month 1 instead of saved gives «… 17 270 kr mer …»); otherwise a pre-written text plus the stored wellbeing difference
**And** an activity group's line shows its cost grown with interest plus linked card interest and its summed wellbeing effect (worked example 28), with a pre-written tip or explanation; no line re-runs months, and only shown choices open

**Given** a "money kept" line
**When** the compared option's direct kroner effect is better or worse than the chosen one's
**Then** the line follows the sign: «… kr mer …» when the other option would have left more money, and «… kr mindre …» when it would have left less (NOK 15,000 saved instead of spent gives «Hadde du valgt å bruke alt, ville du hatt 17 270 kr mindre da du fylte 20.»), always with the amount as a positive figure, and a difference of 0 gives the pre-written text instead, with a test for each sign (FR-39, #123)

**Built (2026-12-10, spec 4.5):** `year/engine/choices.py` builds `year.ending.choices` (with `choices_heading`) from the stored state, the pinned library and config, so no line re-runs months. The kroner effect is the ledger's `choice_money`; event and open-option records with an effect other than 0 rank by its size, ties to the earliest (month, sequence number). Applied activities are a new choice kind `activity` with `activity_kind` (prepared states until Story 6.2), grouped two or more by kind and named from the new `lists.activity_kinds` (Story 6.1 fills it). In a hollow win the choice or group that lowered wellbeing most (stress and social totals weighted by the goal's rule 12 weights), or else the largest of three rule 12 rows (`free_time`, `spending`, `social_low`, from the new `wellbeing.rule_totals`), takes third place. The FR-39 line is the debt cost (the new `ledger.choice_interest`), else the money kept against the option whose direct kroner effect differs most, grown with savings interest to month 60 (17 270 kr for the pengegave example, 2 460 kr for worked example 28), else «Valgene kostet det samme der og da.» with the wellbeing difference. After the review of #388 (2026-12-11) a monthly cost counts over the months it ran (from the fact `everyday_costs`), so a canteen or gym choice gets a money line (31 649 kr and 13 866 kr in ci-ferdig); the hollow win's added entry with a kroner effect also says the wellbeing it lowered; an open option or a group that paid reads «… mindre»; «Hvorfor?» names an `activity` record by the activity; and rule rows are measured after clamping. Texts T-450–T-452 added. Tips are an option's `ending_text`, else one text per mechanism and sign (20), an open option's own tip, or the shared ones. Texts T-410–T-449, kind `ending`. On `EndingScreen` the choices are native `<details>` rows under «Valgene som betydde mest», left out with none.

### Story 4.6: Start a new life

**Tier:** Core

**Slice:** `shared` (the end-early and play-again kernel actions) + `year`

As a player,
I want to start a new life from 15, after my ending or before it,
So that I can try other choices (FR-43).

**Acceptance Criteria:**

**Given** my life is `completed`
**When** I press «Spill på nytt»
**Then** `playAgain` is set and the start screens show from the `completed` view's start texts and versions, and only confirming a life goal sends the start (AD-17)
**And** the start creates a new playthrough with a new pengegave; in one transaction the on-action hooks run with the old state (Story 10.1's record), the finished playthrough is deleted and the new one is created, and a failure rolls back all three, with a test; and nothing from it carries over (FR-43). Seen disclosures belong to the account, not the playthrough, so deleting a life never touches them; Story 9.3 adds them and tests that they survive a new life

**Given** a life in progress
**When** I choose «Start et nytt liv» in the menu and confirm
**Then** the end-early action ends the life (`ended`), it can't be resumed, and the start screens follow; on a `completed` or `ended` life the menu only sets `playAgain`
**And** an account never has more than one playthrough in progress, and a start while one is active is refused (NFR-7)

**Given** my life is `completed`
**When** I log in or come back
**Then** I see the ending summary with «Spill på nytt» instead of a recap, and the finished life stays read-only until a new life starts or the account is deleted

**Given** I ended my life early (`ended`)
**When** I log in or come back
**Then** the start screens show (AD-17), with no ending summary, since an ended life has no ending
**And** «Start et nytt liv» is hidden during the setup steps, and an end-early sent then is refused (NFR-7), so starting over can't redraw the pengegave

**Built (2026-12-10, spec 4.6):** play again has no action member of its own: it is the `start`, sent from the life-goal screen with the shown view's `playthrough_id`. The shell accepts it on a `completed` or `ended` row it names; an active row, a row not named or a stale library stays `409 game_changed`, then `wrong_month`. In one transaction it builds the new life, runs the on-action hooks with the old state as `before`, deletes the old row (its `action_log` cascades) and inserts the new one, so a failing hook rolls all three back; a repeated start replays from the new row's log. End early is the kernel member `end_early` (no fields): `wrong_step` during the setup steps, `game_ended` on a life that isn't active, otherwise the life turns `ended` and keeps its month. The playtest record's start kind is `play_again` after a `completed` life and `start_over` after an `ended` one. In the client, «Spill på nytt» is a live button that sets the page session's `playAgain`, and `gateFor` gives the start screens over a `completed` life while it is set. The menu's row reads «Start et nytt liv» (the mockup's wording), after «Dette lagrer vi»: on an active life past setup it asks in the sheet «Starte et nytt liv?» and sends `end_early`, on a `completed` or `ended` one it only sets `playAgain`; it is hidden with no life and during setup, and locked offline on an active life (a finished life's row sends nothing) and while a request is out. After the review of 2026-12-10 (post-merge): a dropped `end_early` keeps the sheet open with the client's chrome line like a refusal, and a sheet closed because the life changed stays closed, its failed line shown under the rows. No game texts were needed (T-380–T-389 stay unused).

## Epic 5: Mobilen og valgene som står åpne

A player gets messages, invitations and offers on the phone, sees options unlock with age and stay open until taken, and meets follow-ups to earlier events.

### Story 5.1: Read my messages on the phone

**Tier:** Core

**Slice:** `phone`

As a player,
I want an inbox on my phone with messages from friends, family, my employer and the bank,
So that the game world talks to me like real life does (FR-54).

**Acceptance Criteria:**

**Given** I open `/mobil` (or the right pane from 1100 px)
**When** the inbox (surface 10) loads
**Then** messages are split into «Nye i <måned>» and «Tidligere», with sender initials in sender colours, and a thread opens at `/mobil/[id]` (surface 11) (UX-DR17)
**And** every message is pre-written Norwegian with the nickname filled in by the server and figures from the engine, and the highlight event's copy is in the phone when it has a sender, needs no answer and isn't counted
**And** this story is tested with a few prepared messages until Story 5.2 chooses each month's messages

**Given** a game text that uses the nickname placeholder
**When** the content check runs
**Then** it fails a template where the placeholder is directly followed by «s», «'» or «’», so no text puts the nickname in the genitive («Markus'», «Maks») and every text reads correctly with any nickname FR-1 allows; texts address the player by name or say «du»/«din» instead (FR-1, #123)

**Given** a message is new this month
**When** I haven't opened it in this page
**Then** it shows a coral dot and a bold row, the Mobil tab shows «Mobil, 2 nye» to screen readers, and the sticker shows «2 nye» (UX-DR40)
**And** opening it clears the mark in this page only: reading is never stored, a reload shows it again, and there is no unread badge across months (#112)

**Given** the month opens with a new message below 1100 px
**When** the hub shows
**Then** a toast (surface 09) shows first in reading order with the sender and one line, opens the thread, closes with × or Esc with focus to «Denne måneden», never closes by itself, never takes focus, and is announced once (UX-DR18)
**And** when several messages are new, the toast shows the first in fill order (Story 5.2) and how many more there are

### Story 5.2: Get the right messages each month

**Tier:** Core; invitations and info messages can be cut to their minimum

**Slice:** `phone`
**Extension points:** selection proposers (drawn and triggered messages); facts (reads `life_goal`); view parts (the recap's message-count row)

As a player,
I want messages that fit my age and my situation,
So that the phone feels alive without flooding me (FR-55).

**Acceptance Criteria:**

**Given** a month opens
**When** the selection step runs with the event (AD-8)
**Then** drawn messages (info, drawn offers) are chosen by age range and flags and stored, triggered messages (bank messages, other offers) are added, and one-off messages never repeat
**And** the messages that belong to later stories are added by them: invitations in 6.2, the employer's extra shifts and hours answers in 6.6, the gift moped in 8.4, and the savings target's thresholds in 9.5; goal 1's thresholds work from here

**Given** savings reach 25, 50, 75 or 100 % of the savings target or goal 1
**When** the month opens
**Then** a bank message for that threshold arrives once per target, only the highest one per month, and one savings-interest message arrives the first month interest passes NOK 50
**And** a threshold counts as passed when progress reaches it or goes above it, compared on the exact amounts (`amount × 100 ≥ threshold × price`), never on a rounded percentage: NOK 75,000 of goal 1's NOK 100,000 sends the 75 % message, NOK 74,999 doesn't, and reaching the price sends the 100 % one, with a test at each boundary (FR-55, #123)

**Given** more messages are due than fit
**When** the month's messages are chosen
**Then** at most 3 new messages arrive (config), offers and the event copy always arrive and don't count, the fill order is bank, invitations, info, and a bank message that doesn't fit comes next month
**And** each message's arrival month and `new` flag are in the view (AD-13), and the recap from Story 4.3 says how many messages arrived this month (FR-16)
**And** when savings pass several thresholds in one month, all of them count as passed and only the highest sends a message, and a bank message moved to next month is dropped if a higher one replaces it

**As built (2026-12-09):** the messages that arrive live in the kernel section `messages` (`arrived`, append-only, and `carried` for bank messages that didn't fit), written only by the selection step; `phone` has no section of its own. At most `info_messages_per_month` (1) info messages arrive a month, in the slots the bank messages and invitations left free. The recap's «Nye meldinger» counts the stored messages that arrived this month and leaves out the event copy. (#299, 2026-12-12) This story adds nothing to the playtest record (FR-50): the invitations received and applied are counted by Story 6.2, since invitations come with it.

### Story 5.3: Unlock options as I grow up

**Tier:** Core

**Slice:** `phone`
**Extension points:** selection proposers (offer messages that open from the kernel's unlock table); facts (reads `life_goal`)

As a player,
I want new options to open as I get older,
So that the game grows with me from 15 to 20 (FR-18).

**Acceptance Criteria:**

**Given** the FR-18 unlock table in config (added in Story 4.1, the year end)
**When** a month opens
**Then** each option opens in its month (savings and BSU from month 1, part-time job month 3, moped licence month 13, part-time up to 40 h from 19, summer jobs offered 18/30/42 and paid 19/31/43, car licence draw and paid licence 37, credit card 37 offered 39, consumer loan 37 offered 49, the experience 44-56 and only for players with life goal 3, full-time job offered 54 and starting 55), and only age unlocks
**And** an option that a later story builds (jobs in 6.3 and 6.4, the card in 7.1, the loan in 7.3, licences and moped in 8.2-8.5) is only a row in the table until that story adds the option and its offer message
**And** an option before its month is refused by the engine (NFR-7), and the view may show its unlock age and price as a locked post-it (UX-DR31)

**Given** an offer's month comes
**When** the month opens
**Then** its offer message always arrives in that month, unless it is already taken, closed or blocked by the one-at-a-time table (FR-55)
**And** teasers and recaps (FR-15, FR-16) name the next unlock from the same table

**As built (2026-12-10):** each row of config `unlock_table` gains its offer months (`offers`: part-time job 3, moped licence 13, summer job 18/30/42, car licence 37, credit card 39, consumer loan 49, experience 44, full-time job 54) and its last month (`closes`: only the experience, 56). The kernel's `unlocks.py` says when an option is open: from the earlier of its month and its first offer month to its `closes`, for its row's goal only, so the full-time job's offer can be taken in 54. `require_open` refuses an option that isn't open with the existing `invalid_option` (422); the take action that calls it comes in 5.4. A message may be kind `offer` with arrival `{type: offer, option, blocks_flags}`; `phone` proposes the offer messages due this month (message proposer order 30), and the selection step lets them through before the capped messages, never counted or carried, unless a blocking flag is set. The teaser, the recap and `/aaret`'s post-its read the same opening month, so in month 54 the full-time job's post-it is open and the recap has no unlock teaser (the ending teaser starts in 55). No option and no offer message is built: v1 has none, so none arrives, and the content check's offer gate («every offer row has its message») warns until each option's story adds its message, and fails once the library is frozen. The summer job's per-July closing and pay months are left to Story 6.4.

### Story 5.4: Take options that stay open, including the big experience

**Tier:** Core

**Slice:** `phone`
**Extension points:** effect handlers (an option takes effect through the handler of the slice that owns its kind); selection proposers (offer messages); message actions (taking an offer); facts (reads `owns_moped`, the licences, `has_job`, `has_card`, `has_consumer_loan`, `has_family_loan`, `has_payment_plan` and `life_goal`; provides `experience_bought`; debt and available money come from `goals.py`, never from a fact); view parts (the option rows on `/penger` and `/jobb`)

As a player,
I want offers like the big experience to stay open until I can take them,
So that I can save up instead of being rushed (FR-48, FR-9a).

**Acceptance Criteria:**

**Given** an open option
**When** I see it in its offer message, the bank or the job view
**Then** it is the same option with the same terms everywhere, and taking it from any of them is one action with a cause link that isn't the month's real choice
**And** when I can't pay yet, it shows the missing amount and stays open; when it is blocked for another reason, it shows what's missing and taking it is refused (NFR-7)

**Given** a dated offer
**When** its last day passes
**Then** it shows as expired and taking it is refused

**Given** the one-at-a-time table (#83)
**When** an option's rule doesn't allow another
**Then** it isn't offered again until the rule allows it: licences and the experience once per playthrough, one moped at a time, one credit card per playthrough, one consumer loan at a time, one job at a time, one family loan and one payment plan at a time
**And** here the rules are built and tested with the experience and prepared options; the job view comes in 6.3, and each other option comes with its own story in Epics 6-8

**Given** I chose life goal 3 and the experience (NOK 60,000, config) is offered in month 44
**When** I buy it by the end of month 56
**Then** it is paid from the current account and savings, never on credit, and buying it with less available money after debt than its price is refused, with `goals.available_money(state)` (FR-9a, rule 13)
**And** a player with life goal 1 or 2 never gets the offer, and taking it anyway is refused (FR-18, FR-48, NFR-7)

**As built (2026-12-10, spec 5.4):** a new content kind `options/`, one item per open option named by its FR-18 option (`experience.yaml`), with `rule` (FR-48's table, checked), `held_flag`, `requires` (`{flag, missing}`), `name`, `description`, `action`, `tip` and `effects`. Months and price stay in the config's `unlock_table` (one source); blocked reasons are inline content rather than system texts (the PRD addendum records both). `phone` registers `take_option{option}`: it refuses with `wrong_step` while the setup is open and with `invalid_option` for every other case (no item, not open, another goal, after it closes, taken or held, a missing condition, can't pay, an effect that isn't possible), records a choice of kind `option` (`ChoiceRecord.kind`, so the month's event choice and «Hvorfor?» tell them apart), pays the row's price as a purchase under the choice's cause (`ledger.pay`, row `choice`, savings cover, never card), and applies its effects. The experience's missing amount reads `goals.available_money` (after debt); the others read the money for choices. One `OptionView` (status `locked`, `available`, `missing_money`, `blocked`, `taken`, `expired`) shows in the bank's «Kan kjøpes eller selges» (`phone.options`, not taken or expired) and in the offer's thread (`MessageRowView.option`), so they agree. `phone` provides `experience_bought` (fact order 60), and an offer isn't proposed for an option already taken or held. `/aaret` drops a row past its `closes`. v1 gets the experience's item, its offer M-040 from the bank in month 44, and T-340 to T-342 (also in test-v1). The other options' items and the job view come with their own stories.

### Story 5.5: Meet follow-ups to my earlier choices

**Tier:** Core

**Slice:** `phone`
**Extension points:** selection proposers (follow-ups, in the kernel's merge order); the teaser (the boomerang hint through the kernel's precedence table)

As a player,
I want earlier choices to come back as follow-up events,
So that I see that choices have consequences later (FR-46c).

**Acceptance Criteria:**

**Given** a boomerang opener is chosen
**When** its flag is set
**Then** the follow-up is due after a delay drawn from its pair's range and stored, and takes the first active month at or after that
**And** an opener is drawable only if its longest delay lands by the last active month, and a follow-up whose flag was cleared is dropped

**Given** several events are due in one active month
**When** the month opens
**Then** the order is crisis, card warning, follow-ups in due order, drawn event; a pushed-out follow-up takes the next active month or makes month 59 or 60 active, and if none is left it is dropped and reported (FR-58); the card warning and the crisis join the order in 7.6 and 7.7
**And** with nothing left to unlock, the teasers in the year end and the recap hint at an open boomerang pair (FR-15, Stories 4.1 and 4.3)
**And** a follow-up whose age range or flags no longer fit in its due month is dropped and reported by the content check, never shown out of range

**As built (2026-12-10, spec 5.5):** `phone` registers the selection proposer kind `follow_up` (order 10): one candidate per opener chosen with an option that sets a flag its follow-up requires (E-006's «Si nei» opens nothing). The kernel's selection step schedules it at the next month's opening, drawing the delay under `follow_up:delay:<id>` at the opener's month, and keeps the schedule in the new kernel section `follow_ups` (defaulted, no `STATE_SCHEMA` step). It picks the month's event in `EVENT_ORDER` (`follow_up`, then the drawn `event`; 7.6/7.7 add theirs first): in an active month or in 59/60, the due follow-ups go in due order; a cleared flag drops one (`flag_cleared`), an age or blocking flag that doesn't fit drops it (`no_fit`, never shown), the first that fits is the month's event and the month gets no drawn event, and the rest wait; in month 60 what still waits is dropped (`no_month`). Dropped items stay in the section with their reason, the engine's report that Story 8.11's seeded runs read. The drawn pool never holds a follow-up, nor an opener whose `month + delay.max` is past the last active month (config `active_months`; 58 by default). The teaser gets the `boomerang` row between the unlock and the ending: one generic sentence (T-390 `teaser:boomerang`, both libraries), no name, age or price, so no yellow post-it; the year end and the recap pass the state to `teaser_for`. With v1's FR-18 table the hint can show only in the recap (months 54-59): every December before 60 still has an unlock ahead, and month 60's opening drops what still waits, so the year end's path is wired but not met in play. A follow-up only checked when it may take a month: one waiting behind the month's follow-up stays unchecked until its own month. A dropped follow-up is never scheduled again. Deviation from the last AC: «dropped and reported by the content check» is split: the engine drops and stores (FR-58's seeded-run report reads it in 8.11), and the content check fails a follow-up whose age range misses a month its opener can bring it in on the regular schedule, fails an opener that is never drawable, and notes the months a pushed-out follow-up would be dropped in and the LK20 aims the events cover (#179). No new content: v1's E-006/E-007 pass the new check as tuned. (2026-12-12, #378) A cleared flag is one the opener's chosen option set; a required flag the opener never set drops the follow-up as `no_fit`. The boomerang hint is not shown for a follow-up whose opener's flag is cleared.

## Epic 6: Jobb, fritid og månedsplan

A player takes a part-time, summer or full-time job, asks for more or fewer hours, takes extra and one-off shifts, earns wages and pays tax, and plans activities in the free evenings.

### Story 6.1: Plan my free evenings

**Tier:** Core

**Slice:** `work`
**Extension points:** actions (the month-plan actions; `plan_version` is kernel state); view parts (the recap's planned row)

As a player,
I want to place activities on my free evenings,
So that I choose how to spend my free time (FR-52, FR-53).

**Acceptance Criteria:**

**Given** a month opens
**When** the plan is built
**Then** the number of free evenings is the month's free time ÷ 20, rounded down, between 1 and 4 (config), fixed for the month, and school (and work, once I have a job) shows as one locked line

**Given** I open `/plan`
**When** the plan (surface 15) loads
**Then** each evening is a slot row («Kveld 1», title, cost · effect), empty ones show «Tom», and below 1100 px «+ Legg til» opens the add list in a sheet while from 1100 px the list is always visible and + places on the first free evening (the place action without `slot`) (UX-DR14)
**And** each activity in the add list shows its cost and effect, placed ones show a check, and with no free evening the add buttons lock with «Alle de frie kveldene er fylt opp. Fjern en aktivitet først.»

**Given** an activity I can afford
**When** I place or remove it
**Then** planning moves no money, removal is free while the month is open, an activity is placed at most once a month, an unaffordable one shows the missing amount and can't be placed, and «Samme kvelder som i <måned>» re-places last month's activities with the same checks
**And** empty evenings never block continue, the plan's total is the engine's activity cost only, continue carries `plan_version` (that planning works in crisis months is tested in Story 7.7); the library has at least 5 basic activities, 2 of them free for ages 15-20, and the activity catalogue with sourced prices (#57) is in place first
**And** the recap from Story 4.3 says what is planned (FR-16), and the life-goal progress in the bank is shown after the planned payments (Story 3.6, FR-9c)
**And** an activity fits only if its price plus the activities already placed this month can be paid (FR-45)

**Given** two devices show the same month plan
**When** one places or removes an activity and the other then sends a place or remove from its older plan
**Then** the place, remove and «Samme kvelder som i <måned>» actions carry `plan_version` like continue (Story 2.6), and the stale one gets `409 plan_changed`, changes nothing, and the device reloads the plan, with a test for each action (FR-49, NFR-7, #123)

**Given** last month had more placed activities than this month has free evenings
**When** I choose «Samme kvelder som i <måned>»
**Then** last month's activities are placed in last month's evening order until this month's evenings run out, each checked like any placement, and the ones that don't fit or fail a check are listed as not placed with the reason, with a test (FR-52, #123)
**And** while free evenings are left this month, the Plan tab shows a bare coral dot with «, noe nytt» for screen readers (UX-DR40), checked with axe and the keyboard

**Given** `PLAYTEST_RECORDS` is on and I change this month's plan (#299, added 2026-12-12)
**When** I continue
**Then** the playthrough's entry in the playtest record counts the month as planned (`months_planned`) and adds the seconds from the first change to the plan to the continue (`plan_seconds`), counting the gaps between actions of at most 10 minutes, as session length does (FR-50, PRD §7.1 «Planning time», CM-4); every plan action is a change, placing a one-off shift (Story 6.7) too, since it takes an evening of the plan
**And** the start of the plan time is the kernel's `plan_version` rising above 0, so the hook reads no `work` section, and entries stored before stay valid with both null

**As built (2026-12-10):** the 7 basic activities of catalogue #57 are a new library kind `activities/` (A-001–A-007 in `v1` and `test-v1`: three free, four with a config price: `price_swimming_pool` 40, `price_cafe` 129, `price_gym_month` 349, `price_football_training` 142), with `Activity{availability: basic, kind, mechanism, age, requires_flags, blocks_flags, price, card_payable, stress, social, name, description}`, `lists.activity_kinds`, and the library rule (at least 5 basic and 2 free general basic activities). The month's free evenings are rule 12's `evenings(free_time(school_hours(M), weekly paid hours of M's wage record))`, worked out on read. `work` has three actions, each with effect now and no money moved: `place_activity{activity, slot?, plan_version}` (without `slot` the first free evening), `remove_activity{slot, plan_version}` and `repeat_plan{plan_version}`; they are registered with `plan_action=True`, so the pipeline refuses a stale one with `409 plan_changed` after `game_ended` and raises `plan_version` after the handler. Every other case is `wrong_step` during the setup or `422 invalid_option` (unknown or ineligible, already placed, slot taken or out of range, no free evening, can't be paid; nothing to repeat), no new code. The paying check pays the placed activities in evening order from `ledger.money_for_choices` and then the new one. A repeat places last month's activities in last month's order and lists the rest as `not_placed` (`not_available`, `no_evening`, `missing` with the amount). State is `work.plans` (`MonthPlan{month, placed, not_placed}`), defaulted. The fact `planned_costs` lets the bank's goal card pay the plan on a copy, so «Etter planlagte aktiviteter» shows; the recap gets «Planlagt» («0 av 4 frie kvelder», T-300). `/plan` (surface 15) and the Plan tab with its dot are built as EXPERIENCE describes. Every matrix row is a test in `features/work/tests/test_plan.py`; the stale `plan_changed` for each action runs over HTTP in `tests/test_game_api.py`. The activity texts are drafts for the group. Left for later: applying the plan at continue, the wellbeing effect, «Vanligvis n», dropped-activity notes and invitations (6.2); one-off shifts in the Jobb filter (6.7); card payment (Epic 7); D26, the hub sticker «Planlegg n kvelder» and the playtest's CM-4 counts (the plan time done 2026-12-12, #299; see the AC above). Deviations: FR-53's «at most once a month» is a fixed rule, not configuration (the PRD says so too), and the AC's «checked with axe and the keyboard» for the Plan tab's dot runs in jsdom component tests only; a browser test (`frontend/e2e/plan.spec.ts`) is deferred in `deferred-work.md`.

### Story 6.2: Live my planned activities when the month ends

**Tier:** Core; invitation activities can be cut to their minimum

**Slice:** `work`
**Extension points:** month-step slot (planned activities); calls `wellbeing.add()` (a kernel call, not an extension point); the kernel's wellbeing keeps the usual and this month's values, and `life`'s wellbeing tile shows «Vanligvis n»; selection proposers (invitations, 0-2 a month); message actions («Legg i planen»); view parts (the month summary's «Kveldene i <måned>» rows and Hjem's «Ble ikke noe av» note)

As a player,
I want my planned activities to happen when I continue,
So that they change my wellbeing and my money (FR-53, FR-55).

**Acceptance Criteria:**

**Given** activities are planned
**When** I continue
**Then** they apply in slot order at the end of the choice step, each rechecked for eligibility and payment under FR-45, and one that fails is dropped with a «Ble ikke noe av» note in the next month's opening (worked example 25, UX-DR15)
**And** each is paid like an event option, on top of spending (the card half of worked example 27 comes in Story 7.2), and links to the activity as its cause

**Given** an applied activity
**When** wellbeing is calculated
**Then** its stress and social effects count for that month's score only, within ±15 per part per month (config), and it is a choice with a cause link but not the month's real choice
**And** the wellbeing tile shows stress and social life both as the usual value and as this month's value with activities («Vanligvis n»), so I see what the activities added (FR-33, UX-DR13)

**Given** an invitation message
**When** it arrives (0-2 a month, each at most once per in-game year, FR-55)
**Then** its activity is available in the plan that month only, and «Legg i planen» places it while «Nei takk» only closes the message (UX-DR17)
**And** the month summary lists last month's evenings and their cost (UX-DR29)
**And** activities dropped at month 60's continue are listed on the ending summary, since there is no next month to show «Ble ikke noe av»

**Given** `PLAYTEST_RECORDS` is on (#299, added 2026-12-12)
**When** a month ends at continue
**Then** the playthrough's entry in the playtest record has the lived months with at least one applied activity (`months_with_activities`), the lived months whose set of applied activities differs from the month before's (`months_activities_changed`, month 0 being empty), the invitations that arrived in the lived months (`invitations_received`) and how many had their activity applied (`invitations_applied`) (FR-50, CM-4)
**And** the hook reads the activity counts from the kernel's `choices` section and the invitation counts from `work`'s facts `invitations_received` and `invitations_applied`, which sum what the `planned_activities` step stores per lived month with an invitation; the record holds counts only, no activity or message id (NFR-3), and entries stored before stay valid with the fields null

**As built (2026-12-10, spec 6.2):** `work` registers the `planned_activities` month step (order 10, before the kernel's `wellbeing` step). At continue each placed activity is rechecked in evening order: still in the pinned library at its version and available in the month (age, flags, and for an invitation activity an invitation that arrived that month), else dropped `not_available`; then paid from the current account and savings (`ledger.missing_for_choice`), else dropped `missing` with the kroner. An applied one is a `ChoiceRecord` of kind `activity` (the activity's id and version, the evening, its stress and social) and, above 0 kr, `out/activities` on the `choice` row under `choice:<seq>`, so «Hvorfor?» reads «I mars valgte du «Kafé med en venn».». `MonthPlan` keeps `applied` and `dropped` (defaulted, no schema bump). A drop never refuses continue (NFR-7). Rule 12 counts the `activity` records as `MonthInputs.activities` for that month only (config `wellbeing_activity_limits`, ±10 each, ±15 a month), never in the usual values, and `wellbeing.add` keeps no `scope` (the record's kind carries it). The kernel's `pipeline.apply_plan` (the continue phase up to the wellbeing step; no December step, no rule 8) runs on a copy in `view()` as `ViewContext.after_plan`: the goal card reads it (6.1's `money.after_plan` and the fact `planned_costs` are gone), the wellbeing tile shows the copy's month with «Vanligvis n» under stress and social when they differ, and the plan's «Aktivitetene koster» and each evening's warning («Blir ikke noe av: mangler 78 kr.») come from it. Invitations: message kind `invitation` names its activity (`availability: invitation`), is drawn (`once: false`) at most once a game year, after the bank's and before info, with the month's count drawn from 0 up to `invitations_per_month` (2) (review of #389, 2026-12-11: filling the cap every month used up a year's invitations in its first half); the content check ties each to its activity (age range inside, flags included, every invitation activity invited). v1 gets catalogue #57's 15 invitation activities A-008–A-022 with M-030–M-039 and M-050–M-054 from the four friends (six new config prices); `test-v1` gets none, so the CI seeds keep their messages. The thread shows the activity with «Legg i planen» (`place_activity` on the first free evening) and «Nei takk» (back to the inbox, nothing sent), «Lagt i planen.» once placed and «Invitasjonen gjaldt bare i <måned>.» after its month. Hjem's «Hva gikk pengene til?» gets «Kveldene i <måned>» (`work.evenings`, order 40) with the total and each activity in the meta line, Hjem shows a «Ble ikke noe av» note card per drop of last month, and the ending lists month 60's. The new texts are engine chrome like 6.1's (T-320–T-339 stay reserved). Left for later: card payment (7.2), one-off shifts (6.7), FR-58's invitations-per-year report and the playtest's CM-4 counts (done 2026-12-12, #299; see the AC above); the year end shows no December drops of its own (Hjem shows them after it). (2026-12-11, after Story 4.5 merged) Each lived activity's `activity` record carries `activity_kind` (the activity's kind), so the ending groups two or more of one kind (FR-42); there is one `ChoiceKind` «activity», and «Hvorfor?» uses 4.5's activity name.

### Story 6.3: Get a job and earn a wage

**Tier:** Core

**Slice:** `work`
**Extension points:** selection proposers (job offers); message actions (taking a job); month-step slot (income); facts (provides `has_job`, `steady_monthly_wage`, `average_wage_3m` and the month's wage after tax; reads `spending_level` for the previews)

As a player,
I want to take a part-time job and later a full-time job,
So that I earn my own money (FR-20, FR-47, FR-56).

**Acceptance Criteria:**

**Given** a job offer has arrived (part-time from month 3, full-time offered in month 54 and starting in month 55, FR-18)
**When** I take it from the offer message or the job view
**Then** I get the offer's weekly hours from the next month, I have at most one part- or full-time job, and taking it is a choice with a cause link
**And** I can quit in any month; quitting takes effect from the next month and also ends any extra shifts

**Given** I have a job
**When** the income step runs
**Then** monthly pay is weekly hours × 52 / 12 × the Virke/HK hourly rate for my age, in whole kroner, at most 173 h a month (rule 10), with `Decimal` arithmetic; a full-time week of 37.5 h at 18+ pays NOK 31,694 and 40 h pays NOK 33,742
**And** the weekly limit is 12 h in months 1-18 and 40 h from month 19, checked against the month a change applies from, and a full-time job is 37.5 h, raisable to 40 by an hours offer

**Given** I open `/jobb` (or the right pane from 1100 px)
**When** the job view (surface 16) loads
**Then** it shows workplace and role, the hourly rate for my age, weekly hours and this month's hours, the rule 10 limit, expected monthly pay and current offers, and with no job the open job offers or when the next one unlocks (UX-DR19); hours offers and extra shifts are added in Story 6.6 and one-off shifts in Story 6.7
**And** each job action previews the kroner left after spending each month and next month's free evenings, with a warning when free time would fall below 50
**And** taking the full-time job offered in month 54 while I have a part-time job replaces it from the next month, never both

**Given** hours and pay are worked out
**When** a figure uses × 52 / 12
**Then** the engine multiplies first and divides by 12 last, once, in `Decimal`, and rounds only through the rule 2 function: 10 h at 18 pays round(10 × 52 × 195.04 / 12) = round(8,451.73) = NOK 8,452
**And** every hour check compares exact values in twelfths (weekly hours × 52 plus 12 × the other hours against 12 × the cap), never rounded hours, with tests at 10, 12, 37.5 and 40 h (rule 10, AD-6, #123)

**Given** a month M after its income step
**When** the steady wage or the 3-month average is read (the card, the loan cap and rule 8)
**Then** they read the wage income paid at the income steps of months M, M−1 and M−2, one-off shift pay included in the month it's paid, and months before the start count as 0, so all three use the same months (rule 8, FR-25, FR-26, #123)

**Given** I quit, or the full-time job replaces my part-time job
**When** this month still has one-off shifts placed, a pending hours request or an open hours offer
**Then** the job lasts to the end of the month, the placed shifts stay and are paid at the next income step as stored, the hours request is cancelled so no answer arrives, and an open hours offer lapses at once (FR-47, #123); Stories 6.6 and 6.7 add the tests when they build hours offers and one-off shifts

**As built (2026-12-10):** a new `work` slice holds the jobs (`Job{option, weekly_hours, start_month, end_month, choice_seq, replaces}`) and the wages paid (`WageRecord{month, amount, paid_twelfths}`). `take_job{option}` and `quit_job{}` both take effect next month: taking checks the setup (`wrong_step`), that the option is open (`unlocks.require_open`) and fits the weekly limit of its start month (`invalid_option`), then `job_held` (409); it records a choice of kind `option` naming the job (Story 5.4's `ChoiceRecord.kind`, merged 2026-12-10; no event, no wellbeing effect), and the full-time job ends a part-time job at the month it is taken in (or removes one that hasn't started). Quitting sets the last month to this month (`no_job` with no job or one already quit). A job quit or replaced before it starts is removed with its choice record, and quitting the full-time job in the month it replaced a running part-time job gives the part-time job back (`replaces`; review after merge, 2026-12-10). The `income` step (order 10) pays rule 10's wage under `system:wage`: weekly hours × 52 against 12 × the month's cap in twelfths (52 h in grunnskole, 173 h after), multiplied first and divided by 12 last in `Decimal`, at the rate for the age (136.41 / 139.40 / 195.04). The facts `has_job`, `wage_after_tax` (the wage until Story 6.5 adds tax), `weekly_work_hours` (read by rule 12 through `month_inputs`), `average_wage_3m` and `steady_monthly_wage` come from `work`, and `money` adds `next_spending_level` for the previews. `/jobb` shows the job, the open offers with their previews and «Ta jobben», or when the next job opens; the Jobb tab, the hub sticker «Jobb 10 t i uka» and the offer's thread in /mobil link to it. Hjem shows the wage and spending chips and no sentence beside them (#276); a month with neither (none, or only interest) says «Ingen lønn denne måneden.». Deviation from the hours AC: taking a job compares its weekly hours with the weekly limit of its start month, exactly in `Decimal`, not in twelfths against the cap, since a legal 40 h week is 2 080 twelfths, over 12 × 173 = 2 076 (rule 10 pays it for the cap); the twelfths check is the pay's cap here and the hours check of Stories 6.6 and 6.7 (`hours.within_cap`). The config check refuses job hours over the limit of the first month a job can start in (the month after its row opens, an earlier offer month included). v1 gets the part-time and full-time offer messages (M-020, M-021) and, with Story 5.4 merged in, their `options/` items (`part_time_job`, `full_time_job`: the thread's texts and the `held` line, held by `has_job` and `has_full_time_job`; the terms stay config, and the jobs are taken with `take_job`, not `take_option`). The offer gate read 3 of 8 at the merge (4 of 8 after Story 6.4's M-022). Left for later stories: tax (6.5), summer jobs (6.4), hours offers, extra shifts and one-off shifts (6.6, 6.7); the examiner users take no job (#368).

### Story 6.4: Work a summer job

**Tier:** Core

**Slice:** `work`
**Extension points:** selection proposers (summer-job offers); message actions (taking the summer job); month-step slot (income)

As a player,
I want to take a summer job in July,
So that I can earn extra money in the holidays (FR-20, FR-47).

**Acceptance Criteria:**

**Given** a summer job is offered (months 18, 30 and 42, paid in months 19, 31 and 43)
**When** I take it
**Then** it pays its hours at my age's rate at July's income step, and a summer job at 16 of 120 h at NOK 139.40 pays NOK 16,728 (worked example 1, F7); that no tax is due is checked in Story 6.5

**Given** a summer job and part-time hours in the same July
**When** July's income step runs
**Then** they share one cap of 173 h, and the summer job is cut to fit using that month's hours with extra shifts (30 h a week of part-time cuts 120 h to 43 h), an NFR-7 non-refusal case with its own test; until Story 6.6, raised hours and extra shifts are tested with prepared states
**And** if the cut leaves 0 h, the summer job is cancelled with a note (non-refusal case with its own test)

**Given** my hours leave 0 h when the offer is made
**When** the offer message arrives
**Then** it shows that the monthly cap is full and why, and the summer job can't be taken

**Given** the summer job was blocked by the cap when it was offered
**When** I quit or end extra shifts in June, so July's hours leave room, and try to take it before July's income step
**Then** the cap is checked again with July's hours as they stand, the offer shows as open in the message and the job view, and taking it works; the message keeps the text it arrived with, with a test (rule 10, FR-47, #123)

**As built (2026-12-10):** the summer job is taken with `work`'s `take_job{option: "summer_job"}` (not `take_option`, which refuses it like the jobs; `WorkOption` is the jobs and `summer_job`), only in an offer month of its FR-18 row (`unlocks.offered_now`: 18, 30, 42), for the July after. It refuses `wrong_step`, then `invalid_option` (not an offer month), `job_held` (409, one already taken for that July), then `invalid_option` when July's job hours as they stand fill the cap; no new code. It records a choice of kind `option` and is kept as `SummerJob{month, hours, choice_seq, paid_twelfths, amount}` in `work.summer_jobs`, with config's `summer_job_hours` (120). July's income step pays it beside the running job: the job's paid twelfths `j`, the summer job's `s = max(min(120 × 12, 12 × 173 − j), 0)`, not rounded, each pay rounded on its own and added in one `receive` and one `WageRecord` (so tax, spending, rule 8 and rule 12 see both); `s = 0` cancels it. The derived flag `has_summer_job` (taken, July not yet paid) holds its item, so it isn't offered or takeable twice and comes again the next year. `/jobb` lists the summer offer under «Ledige jobber» in its offer month («120 t i juli · 139,40 kr i timen · 16 728 kr», a July preview, the cut on the warn tint when July's job hours cut it, locked with `summer.cap_full` when they fill the cap) and shows the summer job taken as its own card until its July («Starter i juli», «Betalt i juli.», or the cut or cancel note). In a July that cut or cancelled it, «Hva gikk pengene til?» has a line `work.summer` with the note. v1 gets M-022 (from `boss`, no blocking flag, so it arrives with a full cap) and the item `options/summer_job.yaml`; its thread shows the job view's offer, live, under the unchanged message text, «Du har tatt sommerjobben.» once taken, or «Tilbudet er ikke åpent nå.» for an earlier year's message. Texts T-290–T-294 in both libraries, the placeholder `hours`; the offer gate reads 4 of 8. Worked example 1 (16 728 kr, no tax), the 30 h cut (43 h, 5 994 kr), the cancel, the full cap, the June quit (also on the whole kernel, with M-022's text unchanged), twice, months outside the offer, age 18 (23 405 kr) and the next year are tests. After the review of 2026-12-10 (post-merge): in June the quit and job previews count the summer job taken for July (its pay and hours, cut as July's income step cuts them), and the config check holds `summer_job_hours` within the monthly cap of each July it can be taken for. Left for later: the warning before an hours change or extra shifts would cut a taken summer job, and extra shifts in the cut (6.6); one-off shifts (6.7).

### Story 6.5: Pay tax on my wages

**Tier:** Core

**Slice:** `work`
**Extension points:** month-step slot (tax); facts (provides `tax_this_year`, which `money`'s December BSU step reads); view parts (the year end's and the month summary's tax rows)

As a player,
I want tax worked out from my year's wages,
So that I learn how tax and trygdeavgift work (FR-21).

**Acceptance Criteria:**

**Given** wage income in a calendar year
**When** tax is calculated under rule 3 at 2026 rates
**Then** each in-game year is one tax year, trygdeavgift is 5.1 % in in-game years 1-2 and 7.6 % from year 3, and an 18-year-old earning NOK 110,000 pays NOK 2,588, all of it trygdeavgift (worked example 5, F8)
**And** the summer job in worked example 1 has no tax (F7)
**And** tax is charged at its rule 1 step with a system cause and shows in the month summary

**Given** December
**When** the year end shows
**Then** it carries the year's tax and the expected BSU deduction under rule 9, and the deduction is paid when December is continued
**And** with tax, Story 3.2's December step pays a real deduction and a full withdrawal claws it back, tested here with real tax; `work` only provides the fact

**As built (2026-12-10):** `work` gets rule 3 in `engine/tax.py`: the year's income is the wages paid in the game year up to and including the month (`ledger.year_of`); trygdeavgift is 0 at or under 99 650 kr, else the lower of the age's rate (5.1 % at 15-16, 7.6 % from 17, config `trygdeavgift_rates`) of the whole income and 25 % of the income above the limit; income tax is 22 % of the income less the minstefradrag (46 %, at most 95 700 kr) above the 114 540 kr personfradrag; trinnskatt is 1.7 % above 226 100 kr; the sum is rounded once. The `tax` step (order 10, right after the income step) charges the rise in the year's tax under `system:tax` (`pay(row="always")`, flow class `tax`: savings cover, then below 0) and keeps a `TaxRecord{month, amount}` in `work.taxes`. `work` provides `tax_this_year` (this game year's tax records) and `wage_after_tax` is the wage less the month's tax, so spending is a share of the wage after tax; rule 8's facts stay gross. «Hva gikk pengene til?» gets «Skatt» first (`work.tax`, order 5), and the year end gets the tax line before the BSU line (`work.tax`, order 5): the year's tax and wages, no tax with the wages at or under the limit, or no wages. The BSU line gets `deduction.limited` (cut to the year's tax, which it names) and `deduction.rounded` (1-4 kr deposited, 0 kr), from a new `bsu.full_deduction` beside `expected_deduction` (#306). Config gets the nine 2026 tax figures (Rule Set «Tax 2026»), both libraries T-280–T-288. Worked examples 1, 5 and 20b and the UJ-4 trace are tests; the BSU with real tax runs on the whole kernel in `tests/test_bsu.py`. After the review of 2026-12-10 (post-merge): the year end's «kr ut» chip and /aaret's «Ut» count the tax with the money out (flow classes `out` and `tax`), as the month summary's «Skatt» does, since «kr inn» is the gross wage. Left for later: tax in the job view's previews (6.6's offer card), the frikort withholding (not modelled), the D1 disclosure card (FR-40's story).

### Story 6.6: Ask for more or fewer hours and take extra shifts

**Tier:** Core

**Slice:** `work`
**Extension points:** selection proposers (the answer to an hours request and the employer's extra-shift messages); effect handlers (extra-shift offers from events); facts (reads `spending_level`)

As a player,
I want to ask my employer for more or fewer hours and take extra shifts,
So that I can balance money and free time (FR-47).

**Acceptance Criteria:**

**Given** I have a job and no request pending
**When** I press «Spør om flere timer» or «Spør om færre timer»
**Then** the employer answers with a message next month: an offer of 2 h a week more or fewer (config), within rule 10 for the month it applies from and never below 4 h (config), or a no with the reason when I am at the limit or the floor
**And** a second request while one is pending or an offer is open is refused, and the buttons show «Svar på tilbudet først.» (UX-DR19)

**Given** 2 h would take my weekly hours past rule 10's limit or below the floor
**When** the employer answers
**Then** the offer stops at the limit or the floor: full-time 37.5 h is offered 39.5 h and then 40 h, and 5 h is offered 4 h; the answer is no only when I'm already at it, and the offer shows the hours it actually adds or removes, with a test at each edge (FR-47, #123)

**Given** an hours offer
**When** I answer «Ja takk» or «Nei takk» in its month
**Then** a yes changes weekly hours from the next month and leaves running extra shifts as they are; an offer not answered by the month's end lapses, and an answer to an offer that isn't open is refused
**And** the offer shows the kroner left after spending each month and next month's free evenings, and warns below 50 free time (worked example 25)

**Given** extra shifts are offered (by an event option or an employer message) to a player with a job, below the limit, with none running and a later income step left
**When** I take them
**Then** they add +4 h a week (config) for 3 months (config) from the next month, capped at the weekly limit, and can be ended from the job view from the next month («Avsluttet», «Slutter etter <måned>»)
**And** weekly hours and extra shifts never take an evening in the plan
**And** if an hours change or extra shifts would cut a summer job I have taken, the game warns before I confirm
**And** while an hours answer or an extra-shift offer is unanswered, the Jobb tab shows a bare coral dot with «, noe nytt» for screen readers (UX-DR40)

**As built (2026-12-11):** `work` registers `ask_hours{direction}`, `answer_work_offer{offer, answer}` and `end_extra_shifts{}` (all from next month, none a choice record), the step `employer_offers` (order 20 in the `income` slot: after the income step, 10, and before the selection step), the `message` proposers 31 (the hours answer) and 32 (extra shifts), and the effect handler `extra_shifts` (owner `work` in `lists.yaml`; no event uses it yet). A request is a `HoursRequest{month, direction}` in `work.requests`; next month the step answers it as a `WorkOffer{month, kind, direction, weekly_hours, extra_hours, outcome}` in `work.offers`: config's `hours_offer_step` (2 h) more or fewer, stopped at rule 10's limit for the month it applies from or `hours_floor` (4 h), or `at_limit` / `at_floor` when the job is already there. Extra shifts are offered by the step when a held job has room next month, none run or wait and a later income step is left, with config's `extra_shift_chance` (0.5, a tuning value) drawn once a year through the draw store (`extra_shifts:chance`, `extra_shifts:month`; *changed 2026-12-13, #416 point 2:* the month is drawn only among the months where the offer can come, as `extra_shifts:pick` at each such month among the months left of the year, so the real chance is the configured one whenever the offer can come in the year's last month); they add `min(extra_shift_hours, room)` (4 h) for `min(extra_shift_months, months left)` (3) as `ExtraShifts{start_month, end_month, hours, offered_month, ended}`. A yes to an hours offer adds a `HoursChange{from_month, weekly_hours}` to the job; the income step and the summer cut read `hours.weekly_in` (the setting plus running extra shifts, capped at the limit). An offer not answered lapses at the month's end; quitting (or the full-time job replacing the part-time one) ends extra shifts and cancels a request. The messages M-060–M-064 (`kind: offer`, sender `boss`, `arrival: {type: employer, answer}`) are in both libraries, with the placeholders `weekly`, `start` and `months`. Refusals: `no_job` and `request_pending` for `ask_hours`, `offer_not_open`, `no_extra_shifts` (409); `invalid_option` (422) for an ask in month 59-60 and for a yes to extra shifts with no room left (the hours stored are cut to the room left). `/jobb` shows «Spør om flere timer» / «Spør om færre timer» (locked with «Svar på tilbudet først.» while an hours offer is open, the turn lock, or in month 59; an open extra-shift offer doesn't block asking, and `ask_hours` in month 59-60 is `invalid_option`), the pending line, the extra shifts with «Avslutt ekstravaktene» (then «Avsluttet», locked) and what next month is like without them, and the employer's offers under «Fra sjefen» with «Ja takk» / «Nei takk»; the message thread shows the same card (found by `message_key`), and the Jobb tab has the engine's `job.dot`. The previews (job offers, quit, the employer offers, ending extra shifts) now take rule 3's tax off before the spending share, and the warning before a yes that would cut a summer job taken uses the summer job's `cut` / `cap_full` texts. The matrix rows (37.5 → 39.5 → 40 h, 5 → 4 h, the no at each edge, worked example 25's 8 457 kr, the extra shifts capped at 38 h + 2 h) are tests in `work/tests/test_offers.py`. Left for later (`deferred-work.md`): a choice record or own cause for the hours and extra shifts, extra shifts offered by an event (Epic 8), and one-off shifts (6.7).

### Story 6.7: Take one-off shifts

**Tier:** Core

**Slice:** `work`
**Extension points:** selection proposers (the month's one-off shifts)

As a player with a job,
I want to take a single shift on a free evening,
So that I can earn a bit more when I choose to (FR-47).

**Acceptance Criteria:**

**Given** I have a job
**When** I open the job view, or the plan's add list with its Fritid | Jobb toggle (`aria-pressed`)
**Then** I see this month's one-off shifts with name, hours and signed pay with its month («558 kr lønn i desember»), and none are offered in month 60

**Given** I place a one-off shift
**When** it is placed
**Then** it takes an evening, its pay is its hours × my age's rate in the month worked, rounded once when placed, paid and taxed with next month's wage at its income step (#114), and linked to the shift as its cause (*changed 2026-12-13, #415:* the cause is the system cause `one_off_shift` for the playtest, see the note below)
**And** it can be placed only within rule 10 (the weekly limit × 52 / 12) and the 173 h cap, has no wellbeing effect of its own, and shows «I planen» once placed

**Given** shifts are placed this month
**When** free time and the evenings are worked out
**Then** one-off shift hours don't count in rule 12's free time, and the month keeps the evenings it opened with: two 4 h shifts in a school month at 10 h a week leave free time at 80 and 4 evenings, 2 of them taken by the shifts (rule 12, worked example 29d, #123)

**Given** a shift worked in December
**When** it is paid at January's income step
**Then** it keeps December's rate and counts as January's wage income, so it is taxed in the new year: worked example 29a-b, where a 6.5 h shift at 17 pays NOK 906 in month 37 and raises year 4's tax from NOK 6,295 to NOK 6,521, runs as an engine test (rule 3, FR-47, #123)
**And** the worked example 29c-e cases (two 4 h shifts fit at 15 and a third is refused; one 6.5 h shift fits at 37.5 h full-time and a second is refused; a month-59 shift is paid in month 60; none in month 60) run as engine tests

**Given** I quit with shifts placed this month
**When** the next income step runs
**Then** the placed shifts are paid as stored, since the job lasts to the end of the month (FR-47, Story 6.3), with a test (#123)

**As built (2026-12-11, spec 6.7):** the extension point is a month step, not a selection proposer: `work`'s income-slot step `one_off_shifts` (order 30) draws the month's shifts through the draw store (`one_off_shift:<slot>`, AD-6) and stores them in `work.shift_offers`, as Story 6.6 draws the extra-shift chance, so the kernel's selection step stays as it is (one-off shifts have no FR-55 cap or carry). The shifts are the config's `one_off_shifts` (`stocktaking` 6.5 t, `evening_shift` 4 t, `restocking` 4 t, `campaign_shift` 5 t from 16; two a month), named by `work` texts `shift.<id>` (T-482-T-485), not a `library/shifts/` folder, since the content loader is shared. `place_shift{shift, slot?, plan_version}` places one (refused `invalid_option` when it isn't offered, the evenings are full or its hours pass the cap), `remove_activity` removes it, and the next income step pays it under the system cause `one_off_shift` (T-480, T-481) with the month's wage. The signed pay shows as «+906 kr lønn i januar». A placed shift writes no choice record, so «linked to the shift as its cause» is the system cause for now (`deferred-work.md`). *Decided by the group 2026-12-13 (#415):* that is the rule for the playtest. A placed shift, like an accepted hours offer or extra shifts (Story 6.6), is booked under its system cause and is not a choice the ending can name (FR-42, AD-9); a choice record of its own comes after the playtest. /jobb's «Til planen» opens /plan#jobb with the Jobb filter pressed; the e2e is `frontend/e2e/one-off-shifts.spec.ts`.

**Changed (2026-12-14, Fiks F6, #529):** `/jobb`'s shift rows lock «Til planen» with the plan's own reason when the plan can't take the shift (the turn lock or the monthly cap), shown under the row's meta line; full evenings keep the link, since the plan is where an activity is removed (`spec-fiks-f6-vakt-laast-grunn.md`).

## Epic 7: Kort, lån og kriser

A player can take a credit card and a consumer loan, borrow from family, gets the card warning, and handles crisis months with up to three steps and a payment plan.

### Story 7.1: Get a credit card and choose how to pay the bill

**Tier:** Core; the tip is Extension (FR-19); the cost in kroner stays

**Slice:** `credit`
**Extension points:** the card offer (M-070) through `phone`'s offer proposer, which proposes every offer message of a due FR-18 row, so `credit` has no proposer of its own (changed in Story 7.1: the shared proposer already covers it); message actions (taking the card); month-step slot (card bill and debt interest); facts (reads `steady_monthly_wage`; provides `has_card`, `card_minimum_missed_months`); seeds (the «just before 18 with a steady wage» user); the card panel is `credit`'s component, composed into `/penger` by the route in `src/app/`

As a player from 18,
I want to get a credit card and decide how the bill is paid,
So that I learn what a card really costs (FR-26, FR-19).

**Acceptance Criteria:**

**Given** I am 18 or older with a steady wage, and the card offer has arrived (month 39, open from month 37)
**When** I take the card
**Then** it has the limit fixed for the playthrough (config, default NOK 10,000), I choose to pay the whole balance, the minimum, or a fixed amount of at least the minimum in NOK 100 steps, and it stays open if my wage stops later
**And** the offer message carries the engine's cost in kroner, plus its tip and teaching point unless FR-19 is cut (FR-19), and taking a card under 18, without a steady wage, or a second card in the playthrough is refused (NFR-7)

**Given** a card balance
**When** the debt step runs
**Then** the bill is paid by the chosen mode and never takes the current account below 0, paying less than the minimum counts as a missed minimum and leaves an overdue amount that later payments cover first (rule 5), and a mode change applies from the next bill
**And** a NOK 3,200 balance with only the minimum paid is paid off after 13 months, NOK 3,606 in total (worked example 4, F3)

**Given** the bill is set to a fixed amount
**When** a month's minimum plus any overdue amount is higher than it, or the balance is at or below it
**Then** the engine pays the larger of the fixed amount and the minimum plus the overdue amount, so the setting alone never makes a missed minimum, and a fixed amount at or above the balance pays the whole balance with no interest; the accounts still limit what is paid (rule 5, FR-26, #123)
**And** with a NOK 500 fixed amount, a NOK 20,000 balance (minimum NOK 700) pays NOK 700, and a NOK 400 balance is paid in full with no interest, with a test for each

**Given** an extra card payment
**When** the amount is above the card balance, overdue amount included
**Then** it is refused with the NFR-7 code and nothing saved, and the amount control's range is NOK 1 to the lower of the balance and what the current account and savings hold (rule 5, FR-45, #123)

**Given** I set or change the bill to a fixed amount
**When** the amount is below the current minimum, or isn't in steps of NOK 100
**Then** it is refused with the NFR-7 code and nothing saved, with a test for each case, and the amount control's `min` is the current month's minimum under rule 5 rounded up to the next NOK 100, its `step` is NOK 100 and its `max` is the card limit, since a fixed amount at or above the balance pays it in full (FR-26, NFR-7, AD-13, #163)
**And** with a NOK 10,943 balance (minimum NOK 383), NOK 300 and NOK 450 are refused and NOK 400 is accepted

**Given** the card panel on the bank screen
**When** it shows
**Then** it has used of limit, the yearly rate, this month's interest and the minimum-only total cost in kroner from the engine, «Ikke betalt» with «Betal … nå» when overdue, and «Slik betaler du kortregningen» as three option radio cards with a stepper for the fixed amount (UX-DR24)
**And** an extra payment lowers the balance at once without undoing this month's interest, and the seeded user «just before 18 with a steady wage» is added and asserted in CI (NFR-6)

### Story 7.2: Use the card for purchases

**Tier:** Core

**Slice:** `shared` (the card as a payment source in `ledger.pay()`) + `credit`
**Extension points:** facts (provides `card_use_on` and `card_limit`, read by `ledger.pay()`; as built 2026-12-11, `card_limit` replaces `card_room_left`, since a step's facts are merged once and a room fact would be stale after the step's first card payment, so `pay()` works the room out live), view rows (`hub_summary`: «Kortet ble avvist»)

As a player with a card,
I want to choose whether purchases go on the card,
So that I control when I borrow (FR-26).

**Acceptance Criteria:**

**Given** card use is on («Bruk kortet», a switch saying where purchases go)
**When** I buy something or a card-payable monthly cost is due
**Then** it goes on the card if it fits under the limit; an event purchase that doesn't fit is paid whole from the current account, then savings, and the game says the card was declined (an NFR-7 non-refusal case with its own test)
**And** an activity is never split between the card and the accounts (worked example 27)

**Given** interest takes the balance above the limit
**When** I try to buy on the card
**Then** the card takes no purchases until the balance is below the limit again

**Given** card use is on
**When** I turn it off
**Then** it is off at once, and purchases are paid from the accounts
**And** a card-payable monthly cost that doesn't fit under the card limit is paid from the accounts in the FR-45 order and noted, like an event purchase

**Given** card use is on and my current account and savings are short
**When** I place a card-payable activity in the plan
**Then** the check pays the planned activities and then the new one in evening order, the way continuing would: on the card when it fits whole under what's left of the limit, otherwise from the accounts; the activity can be placed when one of these works, and «Mangler … kr» shows only when neither does (FR-53, FR-45, #123)
**And** one engine function answers this for the view and the place action, so the plan never shows «Mangler» for an activity the engine would accept, with a test for a fits-on-card case and a fits-nowhere case

*As built (2026-12-13, #411 point 1):* a planned activity the card declined is paid from the accounts as its month closes, so its ledger entry is gone when the summary shows it. `work` stores `card_declined` on the `AppliedActivity` and provides the fact `activity_card_declined` (the lived month had one), and `credit`'s month-summary row «Kortet ble avvist» shows for it too, with the same texts as for an everyday cost. What the summary says about activities on the card and the savings goal's «Etter planlagte aktiviteter» with card debt (#411 points 2 and 3) wait until after the playtest (`deferred-work.md`).

### Story 7.3: Take a consumer loan

**Tier:** Extension (FR-25)

**Slice:** `credit`
**Extension points:** facts (reads `steady_monthly_wage` for eligibility and `average_wage_3m` for the cap; provides `has_consumer_loan`); month-step slot (instalments); the quote route in `features/credit/api.py`

*As built (2026-12-11, spec-7-3, PR #429):* under 18 the bank has no loan part at all, not a locked offer: the FR-18 row opens in month 37 (FR-48 lists only open options), and before that the age is shown where locked options are shown, on the unlock teaser and `/aaret` («fra 18 år», FR-15). `take_loan` and `GET /api/game/quote` still refuse with the same code (`422 invalid_option`), so the two never disagree. The other cases (no steady wage, months 59-60, a loan running, a cap below NOK 5,000) show the locked offer with its reason. Deferred, an issue follows: the consumer loan's month-49 offer message (M-130, FR-18/FR-55/FR-19) and the disclosures D5 and D21. The offer message needs the `phone` slice's own-action options and `PhoneStatus.tsx`, and the disclosures need triggers in the `explain` slice; both are outside `credit`, and other stories were changing those slices at the same time, so this story stayed in its own. The rule 8 debt trigger's consumer-loan share is Story 7.5's. The running loan's next instalment is an upcoming cost (Story 9.4). *As built (2026-12-12, #431, #467, superseding «Deferred» above for the offer message; D5 and D21 are still deferred):* the month-49 offer message M-130 is built, a plain bank message with no open-option item (blocked by `has_consumer_loan`); it points to Penger, where the loan offer shows the cost, the tip and why it can't be taken, and the thread shows the bubble only. «Avdrag igjen» counts no instalment after month 60, with the payment plan's counter (rule 13). *As built (2026-12-12, #426, superseding «D5 and D21 are still deferred»):* D21 and D5 are on the bank from the month the loan's FR-18 row opens (month 37), after D11 and D4, in `explain`'s trigger table; see Story 9.3. *Changed 2026-12-13 (#497):* D21 and D5 wait for M-130's month (49), or a running consumer loan, so month 37 doesn't bring four notes in a row.

As a player from 18,
I want to see what a loan costs before I take it,
So that I understand borrowing before I do it (FR-25).

**Acceptance Criteria:**

**Given** I am 18 or older with a steady wage, not in months 59-60, with no loan running
**When** I open «Se hva et lån koster»
**Then** the loan sheet shows what I can borrow (NOK 5,000 up to 3× the average monthly wage of the last three months minus other debt except family loans, rounded down to NOK 1,000) and the engine's quote for each term (12, 24, 36 months, config): amount, rate, monthly payment, last payment, total and cost (UX-DR25)
**And** another amount in NOK 1,000 steps gets its quote from `GET /api/game/quote`, kept in the sheet and never in the store (AD-13, AD-18)

**Given** I take a loan
**When** it is paid out
**Then** it is an annuity at 15 % a year (rule 4), and NOK 20,000 over 12 months gives NOK 1,805 a month, a final NOK 1,808 and NOK 21,663 in total (worked example 3, F1); instalments are always charged, even below NOK 0
**And** a term outside the config list, an amount outside the range or not in NOK 1,000 steps, a second loan, or a loan in months 59-60 is refused (NFR-7); early payoff is free, and a loan running past 20 counts as debt at the ending
**And** paying a loan off early with less money in the accounts than the amount left is refused (NFR-7), as for a family loan (Story 7.4)

**Given** I take a loan in month M, after that month's debt step
**When** the months run
**Then** the payout lands at once, and the first interest and instalment come at month M+1's debt step, never in month M: NOK 50,000 taken in month 58 over 12 months pays NOK 4,513 in months 59 and 60 and leaves NOK 42,175 (rule 4, worked example 18g, #123)

**Given** no loan can be taken (under 18, no steady wage, months 59-60, a loan running, or a cap below NOK 5,000)
**When** the view is built or `GET /api/game/quote` is called
**Then** the view carries no quotes and says what's missing (FR-48); under 18 the loan's row isn't open yet, so the bank shows no loan part and the age is shown on the unlock teaser and `/aaret` instead (FR-15, as built 2026-12-11); and the quote endpoint answers with the same refusal code and status that the take-loan action would get, from the same eligibility function, so the two never disagree; a bad parameter on an eligible player stays `422 invalid_input` (AD-13, FR-25, #123)

### Story 7.4: Ask my family for help

**Tier:** Core

**Slice:** `credit`
**Extension points:** effect handlers (family help from events and messages); month-step slot (instalments); facts (provides `has_family_loan`); calls `wellbeing.add()` (a kernel call, not an extension point) for the stress of a postponed instalment

*As built (2026-12-11):* the stress of a postponed instalment goes through rule 12's existing `postponed_instalment` row, fed by `credit`'s fact `family_instalment_postponed`, not a `wellbeing.add()` call (the row was already in the kernel). The family option of an event is answered by `credit`'s own action `ask_family`, not `event_choice`. The card warning (Story 7.6) gets «Spør mamma om hjelp». Messages carry no options with effects yet, so only events and the card warning ask (spec-7-4). *(2026-12-13, #418)* An answer with money no longer answers the event: it moves the money under `system:family`, as the card warning does, and the event stays open (spec-gh-418-393-familiepenger-og-om-tallene).

As a player in trouble,
I want to ask my family for help,
So that I learn what family can and can't do (FR-27).

**Acceptance Criteria:**

**Given** an event offers asking family (crisis months are added in Story 7.7, with the same rules)
**When** I ask
**Then** whether they can help, and how much, was drawn once for that event or month and stored, and asking again shows the same answer («Hun har allerede lånt deg 500 kr»), moves no money and uses no crisis step
**And** asking never guarantees a loan: family may lend all or part of what I need, give money, only give advice, or say they can't help (FR-27)

**Given** family lends me money
**When** the loan is set up
**Then** it is 0 % with equal instalments and the last one making the total exact (NOK 5,000 over 6 months is 833 × 5 + 835, worked example 8), one family loan at a time, from 15
**And** an instalment the accounts can't cover moves to the end and raises stress (up to 50), never takes the account below 0, what's left at 20 is debt, and family loans don't count in the debt trigger
**And** I can pay off the rest early from the bank with no fee, paid from the current account and then savings, and an amount above what they hold is refused (FR-45, NFR-7)
**And** while a family loan runs, family can still give advice or a gift but lends nothing more
**And** asking family in a regular event when they can't help is not the month's real choice, and the event stays open for another option
**And** *(changed 2026-12-13, #418, the group's decision)* a loan or a gift isn't the month's real choice either: the money lands on the current account at once under `system:family`, the event stays open with the answer under the option, and the option picked next (the repair) can spend it
**And** *(changed 2026-12-13, #541, the group's decision so the player doesn't owe twice)* with card use on, that option's cost is paid from the current account first, up to what family gave, and only the rest goes on the card (FR-45); a free or cheaper option leaves what's over on the current account

**Given** a family loan taken in month M
**When** the instalments run
**Then** the first one comes at month M+1's debt step, never in month M (rule 4, #123)
**And** an instalment the current account and savings can cover only part of isn't paid at all that month: the whole instalment moves to the end and stress rises by 5 once (up to 50), so NOK 800 in the accounts against an NOK 833 instalment pays nothing and leaves the NOK 800 where it is, with a test (rule 4, worked example 8, #123)

### Story 7.5: Know before I continue whether a crisis is coming

**Tier:** Core

**Slice:** `shared` (card and loan triggers in `triggers.py`) + `credit`
**Extension points:** facts (provides `card_minimum_missed_months` and `net_debt_excl_family`; reads `average_wage_3m`; `triggers.py` reads them); after-action hooks (the crisis recheck and rule 8's money-in order); continue guards; view parts (the bank's crisis band; `continue_warning` through the kernel's precedence table)

As a player,
I want to see whether continuing would start a crisis,
So that I can fix it first (FR-32a, FR-49).

**Acceptance Criteria:**

**Given** the end of every month
**When** rule 8 is checked
**Then** the triggers are: current account below 0; card minimum missed two months in a row; net debt (excluding family loans, minus savings and a positive current account) above the larger of 3× the 3-month average wage and NOK 5,000, with one test per trigger (F4)
**And** a true trigger with no cooldown makes the next month a crisis month (its event and steps come in Story 7.7; until then it opens as an ordinary month); the cooldown is two months (config) except in month 60, and triggers during a cooldown are still shown

**Given** the bank before continuing
**When** it shows
**Then** the crisis check band says «Ingen krise på vei» or «Krise i <måned> hvis du fortsetter nå» from the engine's trigger status after the planned payments, and when a trigger is true the hub's continue opens a confirm sheet with «Til banken» first and «Fortsett likevel» second (UX-DR26)
**And** the view's `continue_warning` carries the month 59 text (a crisis in month 60 is the last chance) and the month 60 text (a trigger still true gives the loss ending), and in month 60 actions that only work next month are hidden or marked as having no effect

**Given** a crisis month opens
**When** the triggers are rechecked and none is true
**Then** the crisis is skipped with no stress and no cooldown, a `crisis_skipped` note shows in «Denne måneden», and the month's event is chosen again (worked example 10)
**And** when the skipped crisis month is a quiet month, no event is chosen for it after the skip

**Given** a trigger is true while a cooldown runs, and the next month can't be a crisis month
**When** the bank and the hub show the crisis check
**Then** the band names the first month a crisis can start («Krise i <måned> hvis det fortsatt gjelder da», where the month is the first one after the cooldown), and continuing doesn't open the confirm sheet; in the last cooldown month, and in month 59, whose next month is a crisis month even in a cooldown, the band and the confirm sheet work as above (rule 8, FR-32a, worked example 10, #123)
**And** with worked example 10's cadence, the band in month 42 names month 44, and month 43's continue asks to confirm, with a test

**Given** month 60's crisis was skipped at its opening check, and the trigger that was true at the end of month 59 is true again before I continue
**When** the view builds `continue_warning`
**Then** it carries the month 60 text (a trigger still true gives the loss ending), since only the two month-ends count (rule 8, Story 4.4, #123)

(Changed 2026-12-11, spec 7.5: the after-action hooks (the recheck after money actions and rule 8's money-in order) and the continue guard move to Story 7.7, since they only matter inside a crisis month's steps; this story registers the opening recheck in the month-step slot `crisis_recheck` instead. The `crisis_skipped` note is a field of the `crisis` view part, `crisis.skipped`, not a results entry, because the results render library events. The texts are a `crisis` kind of their own, T-720-T-736.)

### Story 7.6: Get a card warning

**Tier:** Core

**Slice:** `credit`
**Extension points:** selection proposers (the card warning, which makes a quiet month active)
**As built (2026-12-11):** the kind `card_warning` is first in `EVENT_ORDER` and its action is `answer_card_warning`. The warning has no event item: its words are `credit` texts (see the PRD addendum's card-warning schema). The options built are paying the whole balance, turning card use off and doing nothing; asking family, extra shifts and selling join with Stories 7.4, 6.6 and 8.3.

As a player who didn't pay the whole card bill,
I want a clear warning about what it costs,
So that I understand card interest before it grows (FR-31).

**Acceptance Criteria:**

**Given** a bill not paid in full after a month with a bill paid in full or no balance
**When** that month runs
**Then** a card warning event comes that month, before the next interest charge, and makes a quiet month active (FR-46a)
**And** it shows this month's interest, the balance, the minimum-only time and total cost with an (i), and whether I couldn't pay or chose to pay less, with no scolding (UX-DR27)

**Given** I chose to pay less
**When** the warning shows
**Then** one option switches to paying the whole balance, and other options only when they are possible
**And** a NOK 6,000 bill with NOK 4,000 available gives NOK 113 interest (worked example 7), and the warning doesn't start a crisis

### Story 7.7: Get through a crisis month

**Tier:** Core

**Slice:** `credit`
**Extension points:** crisis options (`money`: lower spending, BSU withdrawal; `work`: extra shifts, a job; `credit`: card off); selection proposers (crisis events); continue guards (crisis unfinished); seeds (the «in debt with a crisis due» user)
**Touches:** `money`, `work` (their crisis-option providers, each registered in its own slice)

As a player in a crisis,
I want up to three chances to fix it, with a way out every time,
So that I learn to handle a money crisis (FR-32b, FR-32c).

**Acceptance Criteria:**

**Given** a crisis month
**When** it opens
**Then** its crisis event is drawn among those that fit the most urgent trigger (below zero, missed minimum, debt) and my age, preferring the one seen longest ago, stored, and it names all true triggers; this story writes one starter crisis event per trigger, and the library's about 10 crisis events covering every trigger possible at each age are written in 8.6-8.10 with the NFR-8 tone review
**And** when a card warning is due in the same month, the crisis shows its figures first and the warning counts as shown (FR-31)

**Given** a crisis step
**When** it shows (the Hjem gate, with «Valg n av maks 3» and three step pills)
**Then** it offers only options possible now, each saying when it lands, always including asking family (Story 7.4) and doing nothing, with the payment plan added in Story 7.8, and hides options landing after month 60 (UX-DR27)
**And** money actions, open options and the plan stay available, use no step, and the triggers are rechecked after them; money arriving goes first to a negative current account and then to overdue minimums

**Given** a step is taken
**When** the triggers are rechecked
**Then** the crisis ends when none is true, when I ignore it, or after the third step; until it ends, continue is refused (`cannot_continue`); the end screen lists what changed, and a crisis never ends the game before 20
**And** ignored debt keeps growing and starts new crises after each cooldown, the loss ending's tests (Story 4.4) now run on played states, and the seeded user «in debt with a crisis due» is added and asserted in CI (NFR-6)
**And** when no crisis event fits the most urgent trigger and my age, an event for the next most urgent trigger is used, then a general crisis event, and the content check reports the gap

(Changed 2026-12-11, spec 8.3: this story also adds the crisis option «sell the moped» (FR-32b), moved here from Story 8.3: `belongings` registers its crisis-option provider in its own slice, at the moped's resale value (rule 14), reusing 8.3's sale; Touches gains `belongings`.)

(Changed 2026-12-11, spec 7.5: Extension points gain the after-action hooks moved from Story 7.5, the trigger recheck after money actions and rule 8's money-in order. The crisis month is `triggers.crisis_in(state, month)` (a `CrisisMonth` with the triggers true at its opening recheck), which Story 7.5 keeps in the kernel section `triggers`.)

**As built (2026-12-11, spec 7.7):** the kernel gains two registration points, crisis options (`add_crisis_options(order, provide)`, `provide(state, ctx) → [CrisisOption]`: `belongings` 10 «Selg mopeden», `work` 20 extra shifts and a job, `money` 30 lower spending and the BSU withdrawal) and after-action hooks (`add_after_action(order, hook)`, run by `pipeline.apply()` after every slice action that succeeded, never after `start`, `continue`, `end_early` or a refusal, each checked against its owner's section; `credit`'s at 10). The selection step gains the proposer kind `crisis`, first in `EVENT_ORDER`: a crisis month's event is stored in `selection.crisis`, never as the month's event, so `event_choice`, `answer_card_warning` and `ask_family` keep their refusals in it, and a card warning due that month is absorbed (the step shows its figures first). The event is the age-fitting crisis event of the most urgent true trigger, else the next true one, else a `general` one (a new trigger value for the fallback), never-seen first, else the one seen longest ago, ties drawn under `selection_key("crisis")` and stored. With no event at all the month opens as an ordinary one (the cooldown still started at the opening recheck). `credit` keeps each crisis in `crises` (`CrisisRun`: the money at the opening, the steps, the ending); the fact `crisis_open` (121) puts `pending` at `crisis_step`, and `crisis_choice{option}` takes a step. Continue is refused `409 cannot_continue` with the reason `crisis_step` by `life`'s `choice_guard` (order 20), so `credit` registers no continue guard of its own. The hook pays the card's overdue minimums from what the current account holds above 0 (the ledger already fills a negative current account first), then rechecks: no trigger ends the crisis `solved`, the third step ends it `used_up`, and `ignore` ends it `ignored`; asking family again shows the stored answer and uses no step. A crisis step makes no choice record (the sale and the job make their own). «Owed» rounds the debt line down, not up, so a fractional line can't show 0 owed while the debt trigger is true. The step shows «Valg n av maks 3» and three step pills. The view part `crisis` gains `step` and `ended`; the Hjem gates `crisis` (before the event) and `crisisEnd` (after the event, before the year end) show them. The starter events are E-130 below zero (15y0m-19y11m), E-131 missed minimum and E-132 debt (18y0m-19y11m) and E-133 general (15y0m-19y11m), in v1 and test-v1, with texts T-740–T-752; the seed user «i-gjeld» (Jonas) stops one continue before a crisis month. The seeded runs answer a crisis carefully (the careless runs ignore it) and report the crisis events per trigger and age. Not built: the payment plan (7.8), the per-trigger crisis gate (#406: the gate list is in `check_runner`, which this story doesn't touch; the content check reports the coverage instead), and extra authored options on a crisis event. Asking family is offered in month 60 too (FR-32b: always offered), unlike in the card warning, and the hook leaves an ended crisis alone: an ignored crisis never pays the card afterwards. «Owed» is what the current account is below 0 plus the larger of the overdue and the debt above the line, since money above 0 lowers both.

### Story 7.8: Split my card debt into a payment plan

**Tier:** Core

**Slice:** `credit`
**Extension points:** crisis options (`credit`'s payment plan); month-step slot (instalments); facts (provides `has_payment_plan`)

As a player in a crisis with card debt,
I want to split the whole card balance into monthly payments,
So that I can get out of card debt step by step (FR-32b, rule 15).

**Acceptance Criteria:**

**Given** a crisis step with card debt
**When** I choose «Del opp hele kortgjelden»
**Then** the card balance becomes a 12-month annuity at the card's rate, the card is blocked until the plan is paid, card use turns off, and the instalment shows against what's left each month (worked example 12)
**And** turning card use on while the plan runs is refused (NFR-7), only one payment plan runs at a time, instalments are always charged even below NOK 0, and the plan can be paid off early
**And** paying a payment plan off early with less money in the accounts than the amount left is refused (NFR-7)

## Epic 8: Moped, lappene, rommet og hele innholdet

A player takes the moped licence, buys and sells a moped, gets or pays for the car licence and borrows the parents' car, sees belongings in the mirror's room, and plays the full event library with tips.

### Story 8.1: See my belongings in the room

**Tier:** Core; with 3 layers; more can be cut

**Slice:** `belongings`
**Extension points:** view parts (room-layer state ids and the belongings' part of the scene's text alternative; the route in `src/app/` fills the shared scene's room-layer slots); facts (reads `owns_moped` and the licences)

As a player,
I want the room in the mirror to show what I own,
So that my choices are visible in my world (FR-34).

**Note (Story 8.1, 2026-12-06, updated 2026-12-07):** The room layers show on every scene with the mirror: the look (06), the pengegave (07), the hub (08, since Story 2.6 was merged), the event (12, dimmed) and the result (13). The room line for each result («Rommet er som før.», or what changed) moved from the kernel's result renderer into the `room` part. Known limit: a result counts a layer as changed when one of its effects names a flag of that layer, without comparing the state before and after; if one layer changes twice in a month, both results show the latest state (see Story 8.6).

**Acceptance Criteria:**

**Given** the mirror scene on the hub
**When** the view loads
**Then** one named SVG group per belonging (`-lag-moped`, `-lag-hjelm`, `-lag-lapp`, `-lag-sprekk`) is switched only by the view's room-layer state ids, at most 6 layers, with three in the MVP: moped (none or owned), licence (none, moped or car) and phone (whole, cracked or used) (UX-DR8, AD-19)
**And** the layers follow the playthrough's flags (derived flags for typed facts, AD-16), so the room looks the same after a reload and on every device
**And** the moped and licence layers are tested with prepared flags until Stories 8.2-8.5 set them, and the phone layer until events in 8.6-8.10 change the phone

**Given** a choice that changes a belonging
**When** its result shows
**Then** the layer changes in the same view, the change is announced and listed in the outcome list, and several changes in one month all show
**And** the scene's text alternative and marker text come from the view, name every belonging, and say what just changed (NFR-2, UX-DR7)

### Story 8.2: Take the moped licence

**Tier:** Core

**Slice:** `belongings`
**Extension points:** effect handlers (licences bought through open options); facts (provides `has_moped_licence`)

As a player from 16,
I want to pay for the moped licence,
So that I can own a moped (FR-28).

**Note (Story 8.1 code review, 2026-12-07):** The room (Story 8.1) sees a result's change through the effect's `changed_flag()`, but the content check (Story 2.6, AD-16) refuses an effect whose `changed_flag()` is a derived flag, and the method returns one flag. This story decides how its typed effects tell the room which derived flags they change: a separate hook the room reads, or a check that lets typed belonging effects name their derived flag.

**Note (Story 8.2, 2026-12-11):** Decided: a separate hook. `EffectParams.derived_flags_changed() → frozenset[str]` names the derived flags an effect's handler changes; the room reads it next to `changed_flag()`, which stays the content flag's hook (the check still refuses a derived flag there), and the content check wants each name to be a derived flag in `lists.yaml` (AD-16). The licence lives in `belongings`' own section (`moped_licence_month`), which provides `has_moped_licence`; the item `moped_licence` (`{kind: licence, licence: moped}`) is taken with `phone`'s `take_option`, and M-080 from Mamma offers it in month 13. The price stays the FR-18 row's `price_moped_licence` (NOK 12,000), and config has its three parts (lessons 5,400, mandatory course 5,400, licence, fees and equipment 1,200), which must add up to it.

**Acceptance Criteria:**

**Given** month 13 or later
**When** the moped licence is offered as an open option (FR-48)
**Then** it costs the real price of the lessons, the mandatory course and the licence, each with a source and a date in config, and I have the licence once it's paid (payment only; the driving game is V2)
**And** it can be taken once per playthrough, the recap's teaser names its cost, and the licence layer shows it in the room

### Story 8.3: Buy, own and sell a moped

**Tier:** Core; the parents' share of the insurance can be cut

**Slice:** `belongings`
**Extension points:** crisis options (selling the moped); month-step slot (fixed costs, with its own `order` after `money`'s); facts (provides `owns_moped`, which `money`'s transport cost reads from Story 3.3)

As a player with the moped licence,
I want to buy a moped, pay what it costs to run, and sell it when I want,
So that I learn what owning something costs over time (FR-29, FR-23).

**Acceptance Criteria:**

**Given** I have the moped licence and own no moped
**When** I buy one
**Then** it is paid like an open option, I own one moped at a time, and buying one without the licence or while owning one is refused (NFR-7)
**And** whether the parents pay part of the insurance is drawn once per playthrough, the first time I get a moped, stored, and used for any later moped, so buying again can't redraw it

**Given** I own a moped
**When** a month is processed
**Then** insurance (a flat NOK 3,000 a year in the MVP, charged monthly) and fuel are charged instead of the transport ticket, never both, moped repairs (a new tyre, brake pads or a drive belt) and «Mopedservice», with amounts from config (Rule Set v1; FR-24), and moped events can be drawn, and none of these happen in months I don't own it
**And** the resale value starts at the price paid, drops by 15 % of it a year, a little each month, never below 20 % (rule 14), and a used moped sold after two years fetches NOK 8,152 (worked example 19)

**Given** I own a moped
**When** I sell it in any month
**Then** I get its current resale value, selling it is also a crisis option (FR-32b), public transport comes back from the next month, the moped leaves the room, and the sale counts as a money effect when it happens (FR-42)

(Changed 2026-12-11, spec 8.3: selling the moped as a crisis option moves to Story 7.7, which builds the crisis month and its options in `credit`; 8.3 sells it from the bank. The moped is bought with `belongings`' own actions `buy_moped{model}` and `sell_moped`, not `take_option`, because rule 14 has two prices and an FR-18 row has one. Insurance and fuel are charged in `fixed_costs` at order 20 under the buying choice's cause, so no new system cause is needed; the bank's own labels for them («Mopedforsikring», «Bensin») are deferred until `ledger.py` can take new system causes (`deferred-work.md`). The moped repairs U-002–U-005 already require `owns_moped`; v1 has no other moped event yet.)

### Story 8.4: Get a moped as a gift

**Tier:** Can be cut (gift mopeds, FR-29)

**Slice:** `belongings`
**Extension points:** effect handlers (a moped given in a message); selection proposers (the gift offer) (2026-12-11, spec 8.4: neither is used; the gift offer is the selection step's drawn offer through `phone`'s drawn proposer, and taking it is the action `take_gift_moped`)

As a player with the moped licence,
I want the chance of getting a used moped from my family,
So that luck is part of life, stated as a fact (FR-29, FR-55).

**Acceptance Criteria:**

**Given** I have the moped licence and own no moped
**When** a month opens
**Then** a family message may offer a used moped as a drawn offer, with its chance per in-game year from config, at most once per playthrough, and takeable only that month

**Given** I take the gift
**When** it applies
**Then** I own a used moped with its resale value starting at the used price, and every rule in Story 8.3 applies to it

(Changed 2026-12-11, spec 8.4: the gift is not an effect handler and `belongings` registers no proposer. The offer M-081 is a generic drawn offer in the kernel's selection step (arrival `drawn_offer`, chance `gift_moped_chance` per in-game year, one stored draw per year), which `phone`'s drawn proposer proposes, because AD-8 lets only the step decide what arrives. Taking it is `belongings`' own action `take_gift_moped`, as 8.3 buys with its own action: a choice record of kind `option` on `moped` with option 2 and no money, so the ending and «Hvorfor?» name it «Egen moped» and count its running costs. It is taken in the thread, not on a result screen, so it needs no `result_line()`.)

### Story 8.5: Get the car licence and borrow the car

**Tier:** Can be cut (FR-30, with car fuel in FR-23)

**Slice:** `belongings`
**Extension points:** selection proposers (the licence-draw family message); effect handlers (the car licence); month-step slot (fixed costs: fuel in borrowed months, with its own `order`); facts (provides `has_car_licence`, `borrows_car`); the borrow control is `belongings`' component, composed into `/penger` by the route in `src/app/` (2026-12-11, spec 8.5: the draw itself is a month step too, `fixed_costs` order 21, since proposers never draw and the gift is a state change; the fuel is order 25)

As a player turning 18,
I want to get the car licence, as a gift or by paying, and borrow my parents' car,
So that I meet the costs and choices that come with driving (FR-30, FR-23).

**Acceptance Criteria:**

**Given** month 37
**When** it opens
**Then** the engine draws once whether the parents give the car licence (frequency in config), stores it, and one family message tells the result
**And** the gift applies at once and costs nothing, and a player with the gift is never offered the paid licence

**Given** no gift
**When** I pay for the car licence
**Then** it costs a real, sourced and dated price, is a payment only, and can be taken once per playthrough; buying it before the draw or after a gift is refused (NFR-7)

**Given** I have a car licence
**When** I start or stop borrowing the parents' car from the bank
**Then** fuel is a flat amount from config (NOK 658 a month) charged as a transport cost in every month I borrow the car, on top of the transport ticket, with starting and stopping taking effect from the next month; it goes on the card first when card use is on, and borrowing opens car events and the activity «Biltur med venner», which needs `borrows_car`
**And** the licence layer shows the car licence in the room
**And** in a month I borrow the car while owning a moped, the car's fuel is charged on top of the moped's costs

(Changed 2026-12-11, spec 8.5: the gift draw runs in `belongings`' month step (`fixed_costs` 21) in the first month the car licence's FR-18 row is open with no stored result, so a document from before the story is drawn at its next month; the proposer only reads the stored result. The gift's message M-181 is a new triggered offer arrival `family_gift` (outside the cap, no answer); without the gift M-180, the paid licence's FR-18 offer, comes from `phone`'s offer proposer. The paid licence is the open option `car_licence` (`take_option`, effect `{kind: licence, licence: car}`), which requires the derived flag `car_licence_gift_missed` (a stored miss), so it is refused before the draw and after the gift; the effect itself only needs the licence not to be held, so an event can still give it (review of PR #450). Borrowing is `belongings`' own action `borrow_car{borrow}` (from next month, undo by re-sending the state in use), not a choice record, and the fuel books under the new system cause `car_fuel`, so it isn't a choice's money on the ending. As built, the AC's «charged as a transport cost» means it is charged at the fixed-cost step with the ticket and the moped's costs, but under its own cause and its own bank row «Bensin til bilen»: borrowing has no choice cause to book it under (review of PR #450; PRD FR-23 and FR-30 say the same). No car events are written here: they are content for 8.9 and 8.10, which this story's `borrows_car` opens. As built (#458, 2026-12-12): `borrow_car` refuses `invalid_option` in month 60 either way, since the pick would only apply from month 61.)

### Story 8.6: Play the events of year 1 (age 15)

**Tier:** Core; events beyond the minimum of 40 can be cut, invitations can be cut to their minimum, and tips are Extension (FR-19)

**Slice:** `— (content)`

As a player aged 15,
I want varied events written for my age,
So that this year of my life feels different (FR-17, FR-19, NFR-8).

**Note (Story 8.1 code review, 2026-12-07):** v1's phone event E-004 sets no phone flag, so «Leve med sprekkene» shows «Sprukket» while the room still says «Mobilen er hel.»; the phone events that set `phone_cracked` and `phone_used` come here. The room's change detection doesn't compare a layer's state before and after a result: cracking a phone that is already used, or setting a flag that is already set, still shows the `changed` text, and two changes to one layer in a month both show the latest. When this story's events set the phone flags, it makes the room compare the states (each result's state before the choice). That needs each result entry to store the room's flags or layer states from before the choice: a state-schema bump with an upgrade step (AD-5) (review of PR #283, 2026-12-08).

**Acceptance Criteria:**

**Given** `content/library/v1/` and in-game year 1 (months 1-12)
**When** the content for the year is complete
**Then** at least 8 regular events that aren't follow-ups and need no flags, and at least 6 invitations, have an age range that covers the year (config)
**And** every regular event has a free option, at least half of the events before 18 have two free options, and each item carries its LK20 codes, valid from 1 August 2026

**Given** an event or offer with a tip
**When** it shows
**Then** the tip is general, pre-written, ignorable, has no game effect and is never personal advice (FR-19)
**And** all text is plain Norwegian a 15-year-old understands, options read as actions, nothing scolds, and there is no tobacco or alcohol (NFR-8); each event is approved by PR review

**As built (2026-12-11, spec 8.6):**

*Content.* Nine draft events for age 15, E-200–E-208: six regular events that need no flags (three of them boomerang openers: the cracked phone, the free trial and the old console) and their three follow-ups. Each has at least two options with no cost and a wellbeing effect on every option. E-200 and E-201 set `phone_cracked` and `phone_used`, so the room's phone now changes; the other pairs use `free_trial_running` and `console_for_sale` (`lists.yaml`, `# Story 8.6`). New figures: `price_used_console_bid` (1 000), `price_dugnad_buyout` (500, an assumption for the content lead), `price_game_currency` (100) and `pay_babysitting_evening` (300), in config v1 and, because every `ConfigFigures` field is required, in config test-v1 too (library test-v1 is untouched). The content check counts 13 events at age 15 and 4 boomerang pairs. Year 1 already has 12 invitations (minimum 6), so none were added. The two-free-options criterion is met as a library property: 12 of the 19 regular events before 18 have two options with no cost (E-001–E-010: 3 of 10; E-200–E-208: 9 of 9). The content check's 36 % is a report over the events one NOK 0 run happens to meet, never a gate. No tips were written (FR-19, Extension), so the criterion on tips holds trivially.

*E-004 (after /code-review of PR #448, #445).* E-004 (version 2) and E-200 are blocked while `phone_cracked` is set, and E-004's «Leve med sprekkene» sets it, so the room shows the crack and no phone event charges a repair for a crack the room keeps.

*Engine change.* Each result entry stores the flags from before its choice (`flags_before`, STATE_SCHEMA 3; the upgrade from 2 sets it to `null`, and `credit`'s family help records none). The room shows a layer as changed only when one of the result's own effects names its flags and its state before differs from its state after (the next recorded entry's `flags_before`, else the flags now); an entry with no `flags_before` behaves as before. The `state_schema` step makes this deploy forward-only: the spine allows a rollback only for a deploy with no `state_schema` step. The seeded runs' event policies skip an option answered by its own action (E-004's family help), which had stopped 6 of the 36 runs.

*Open points.* No crisis events yet (Story 8.10, after Story 7.7). The NOK 0 run's free-option report rises only as later stories add events with two free options at 16-17 (Stories 8.7 and 8.8).

### Story 8.7: Play the events of year 2 (age 16)

**Tier:** Core; events beyond the minimum of 40 can be cut, invitations can be cut to their minimum, and tips are Extension (FR-19)

**Slice:** `— (content)`

As a player aged 16,
I want varied events written for my age,
So that this year of my life feels different (FR-17, FR-19, NFR-8).

**Acceptance Criteria:**

**Given** `content/library/v1/` and in-game year 2 (months 13-24)
**When** the content for the year is complete
**Then** at least 8 regular events that aren't follow-ups and need no flags, and at least 6 invitations, have an age range that covers the year (config)
**And** every regular event has a free option, at least half of the events before 18 have two free options, and each item carries its LK20 codes, valid from 1 August 2026

**Given** an event or offer with a tip
**When** it shows
**Then** the tip is general, pre-written, ignorable, has no game effect and is never personal advice (FR-19)
**And** all text is plain Norwegian a 15-year-old understands, options read as actions, nothing scolds, and there is no tobacco or alcohol (NFR-8); each event is approved by PR review

**As built (2026-12-11, spec 8.7):**

*Content.* Eight draft events written for age 16, E-240–E-247: six regular events that need no flags (age 16y0m-16y11m; two of them boomerang openers: a concert ticket paid to a stranger, `ticket_scam`, and saving up for a new phone, `phone_saving`) and their two follow-ups (E-241 from 16y2m, E-243 from 16y4m, both to 17y11m, so they cover every month their opener can make them due). The other four are a friend's birthday (E-244), clothes you don't use (E-245), a discount code that runs out tonight (E-246) and a Saturday's work with or without a contract (E-247). Seven of the eight have two options with no cost (E-243, the phone follow-up, has one), and every option has a wellbeing effect. Buying a new phone (E-242, E-243) clears `phone_cracked` and `phone_used`, so the room shows a whole phone; buying the used one (E-243) sets `phone_used`. E-242 is blocked while `phone_cracked` is set (`blocks_flags`), so it never drops 8.6's E-201, the cracked phone's own follow-up, and E-243 can't either (E-200 is age 15 only). The pairs' flags are `paid_unknown_seller` and `saving_for_phone` (`lists.yaml`, `# Story 8.7`). Before 18, `tax` and `saving_and_bsu` are now covered by tag and teaching point, not by running mechanics (#249): E-247 (`wages_and_hours`, `tax`) teaches the frikort and the rights a contract gives (the cash option is shown neutrally), but the game doesn't tax its pay, since it is a one-off amount and not a wage; the phone pair (`saving_and_bsu`) teaches saving up first, but no money moves to savings, since no effect kind does that.

*Counts before → after.* Regular, flag-free, non-follow-up events covering age 16: 9 → 15. Invitations covering age 16: 13 → 13 (none added, minimum 6). Boomerang pairs (library): 4 → 6, leaving 2 of FR-17's 8 for Stories 8.8-8.10. Regular events before 18 with two free options: 12 of 19 → 19 of 27, and every regular event has a free option. The content check's NOK 0 run report: 36 % → 55 % (6 of 11 events met). Drawn events left at the last active month of game year 16 (least over the runs): 2 → 8.

*Figures.* In config v1 and, because every `ConfigFigures` field is required, config test-v1 (library test-v1 is untouched): `pay_extra_help_day` (1 045: the sourced minimum hourly wage at 16 × 7.5 hours assumed, `partly_sourced`), `price_phone_used` (3 500, finn.no ads, `partly_sourced`), `price_used_clothes_sold` (400, finn.no and tise ads, `partly_sourced`) and `price_skin_care_set` (399, an `assumption` for the content lead), each with a typed field in `ConfigFigures`.

*Choices.* Eight events, not more: year 2 already met the gate, and the new ones are written for 16. Two pairs, not three: a tax-refund pair was dropped because 16-year-olds get a frikort automatically (skatteetaten.no, read 2026-12-11), and a club-fee reminder pair because its follow-up has no honest free option. No new invitations, messages, texts or tips (FR-19, Extension, so the criterion on tips holds trivially), and no e2e: content and config only.

*Open points.* No crisis events yet (Story 8.10, after Story 7.7). The prices `price_skin_care_set` (assumption) and the three `partly_sourced` figures need the content lead. All texts are drafts for PR review (NFR-8).

### Story 8.8: Play the events of year 3 (age 17)

**Tier:** Core; events beyond the minimum of 40 can be cut, invitations can be cut to their minimum, and tips are Extension (FR-19)

**Slice:** `— (content)`

As a player aged 17,
I want varied events written for my age,
So that this year of my life feels different (FR-17, FR-19, NFR-8).

**Acceptance Criteria:**

**Given** `content/library/v1/` and in-game year 3 (months 25-36)
**When** the content for the year is complete
**Then** at least 8 regular events that aren't follow-ups and need no flags, and at least 6 invitations, have an age range that covers the year (config)
**And** every regular event has a free option, at least half of the events before 18 have two free options, and each item carries its LK20 codes, valid from 1 August 2026

**Given** an event or offer with a tip
**When** it shows
**Then** the tip is general, pre-written, ignorable, has no game effect and is never personal advice (FR-19)
**And** all text is plain Norwegian a 15-year-old understands, options read as actions, nothing scolds, and there is no tobacco or alcohol (NFR-8); each event is approved by PR review

**As built (2026-12-11, spec 8.8):** drafts for the group's approval.
- **Events:** 11 regular events, E-280-E-290. Each has at least two free options, and every option a wellbeing effect. Six are flag-free, cover the year and aren't follow-ups (E-282-E-287), so `events at age 17` goes from 9 to 15. E-289 (the tax return, `has_job`, months 28-34, MAT05-04) and E-290 (lending the moped, `owns_moped`) need a derived flag. Tips sit on four options.
- **Pairs:** `amusement_park` (E-280, 17y0m-17y3m, delay 4-6, so E-281 comes in month 31 or 34, July or October) and `chores_deal` (E-287, delay 4-5, so E-288 comes in month 31, 34, 37 or 40). Neither follow-up takes month 28; E-289 also has months 31 and 34, so no follow-up can crowd it out. Both openers set their flag from the option the seeded reference runs take, and every option of each follow-up clears it.
- **Figures** in config v1 and test-v1, with source and date (AD-7): `price_graphing_calculator` (NOK 1,500, partly sourced), `price_amusement_park_online` (409, partly sourced: the lowest of dynamic prices), `price_amusement_park_gate` (619, sourced) and `pay_chores_deal` (NOK 500, an assumption for the content lead, #249).
- **Left out:** crisis events (Story 7.7 wasn't merged; they are 8.10's), car events (the car licence comes in month 37) and new invitations (13 at 17 already).

### Story 8.9: Play the events of year 4 (age 18)

**Tier:** Core; events beyond the minimum of 40 can be cut, invitations can be cut to their minimum, and tips are Extension (FR-19)

**Slice:** `— (content)`

As a player aged 18,
I want varied events written for my age,
So that this year of my life feels different (FR-17, FR-19, NFR-8).

**Acceptance Criteria:**

**Given** `content/library/v1/` and in-game year 4 (months 37-48)
**When** the content for the year is complete
**Then** at least 8 regular events that aren't follow-ups and need no flags, and at least 6 invitations, have an age range that covers the year (config)
**And** every regular event has a free option, and each item carries its LK20 codes, valid from 1 August 2026

**Given** an event or offer with a tip
**When** it shows
**Then** the tip is general, pre-written, ignorable, has no game effect and is never personal advice (FR-19)
**And** all text is plain Norwegian a 15-year-old understands, options read as actions, nothing scolds, and there is no tobacco or alcohol (NFR-8); each event is approved by PR review

**As built (2026-12-11, spec 8.9):** 16 regular events E-320-E-335 and three info messages M-260-M-262, drafts for the group's approval. Of the 16: 8 are flag-free, cover the year and aren't follow-ups (E-322, E-324, E-328, E-329, E-330, E-332, E-334, E-335; three of them open a boomerang pair, `pay_later`, `selling_speaker` and `cabin_trip`, from the option the seeded reference runs take); 3 are those pairs' follow-ups (E-323, E-331, E-333), each with a free way out; 4 need `has_job`, `has_card` or `owns_moped` (E-320, E-321, E-325, E-327; E-321 is the first event to give Story 6.6's extra shifts); and E-326 (the russedress) is 18y8m-19y3m, ordered in Vg3 before russetiden in the spring of year 5 (Rule Set worked example 7). E-334 is blocked by `has_car_licence`. With them every mechanism has an event from 18, and the LK20 report covers all four codes (MAT05-04 for the card and loan events). New prices are dated citations in the events' `source`, not config figures (a figure needs `ConfigFigures`, shared code). No crisis events (Story 7.7 wasn't merged; they are 8.10's), no new invitation activities (15 of at most 20 already, 15 invitations at 18) and no new unexpected expenses (a new figure each).

### Story 8.10: Play the events of year 5 (age 19)

**Tier:** Core; events beyond the minimum of 40 can be cut, invitations can be cut to their minimum, and tips are Extension (FR-19)

**Slice:** `— (content)`

As a player aged 19,
I want varied events written for my age,
So that this year of my life feels different (FR-17, FR-19, NFR-8).

**Note (Story 8.9, 2026-12-11):** Story 7.7 wasn't merged when 8.9 was built, so 8.9 wrote no crisis events. This story writes the crisis events for years 4 and 5: at least one per rule 8 trigger at each age it can occur, each with an option to ask family and one to ignore the crisis (PRD addendum «Crisis event schema»).

**Done (Story 8.10, 2026-12-11):** Story 7.7 merged while 8.10 was in review, so 8.10 writes the crisis events for years 4 and 5 after all: one more per adult trigger (E-372-E-374), beside 7.7's starters E-130-E-132.

**Acceptance Criteria:**

**Given** `content/library/v1/` and in-game year 5 (months 49-60)
**When** the content for the year is complete
**Then** at least 8 regular events that aren't follow-ups and need no flags, and at least 6 invitations, have an age range that covers the year (config)
**And** every regular event has a free option, and each item carries its LK20 codes, valid from 1 August 2026

**Given** an event or offer with a tip
**When** it shows
**Then** the tip is general, pre-written, ignorable, has no game effect and is never personal advice (FR-19)
**And** all text is plain Norwegian a 15-year-old understands, options read as actions, nothing scolds, and there is no tobacco or alcohol (NFR-8); each event is approved by PR review

**Given** all five years are written
**When** the library is complete for the playtest
**Then** it has at least 40 regular events in total (target 50-60), about 55 % before 18, at least 8 boomerang pairs, 12-20 invitation activities, and every mechanism has events before and after 18 where its rules allow, with an LK20 coverage report

**Given** the game with zero AI calls
**When** a playthrough is played end to end
**Then** it works with the library alone (F6)

**As built (2026-12-11, spec 8.10):** 12 regular events E-360-E-371 for age 19 and three crisis events E-372-E-374 for ages 18-19, approved by the content lead (SE, #249). 9 regular events are flag-free, cover the year and aren't follow-ups (E-360, E-361, E-363-E-369); E-361 opens the boomerang pair `headphones_complaint` (a complaint under forbrukerkjøpsloven § 27) from the option the seeded reference runs take, and E-362 follows it with two free ways. E-370 (the tax return) is 19y3m-19y9m, as E-289 at 17, and E-371 (the pay slip) requires `has_job`. Every amount is an existing config figure, or for E-367 (a day's help at 19) the game's hourly wage from 18 times 7.5 hours, cited; `figures.yaml` is unchanged. The crisis events add one per adult trigger (below zero, missed minimum, debt) beside 7.7's starters E-130-E-132, with the same engine option texts. No new invitations (v1 has 15 at age 19). Left open: crisis events before 18 and car events (#457). With main: 66 regular events, 12 boomerang pairs, every mechanism before and after 18; events at 19 go from 7 to 16.

### Story 8.11: Check the content on every pull request

**Tier:** Core

**Slice:** `shared` (the item check in `shared/content`; the seeded runs run from `cli.py`)

As the team,
I want an automated content check that plays seeded runs on every pull request,
So that a content or config change can't silently break the rules (FR-58, FR-9b, FR-43).

**Acceptance Criteria:**

**Given** a pull request
**When** the content check runs in CI
**Then** it checks every hard gate: schemas and fixed lists, library minimums, boomerang and mechanism coverage, the open-option identity (FR-48), at most one active month per seeded run with no eligible event, at most 2 months a year with no eligible invitation, replay variety (random-choice pairs share at most two-thirds of regular events, same-seed pairs with different choices differ in a follow-up), no hollow-win run at 50 or above (FR-33), and the second reference run reaching goals 1 and 2 (FR-9b)
**And** it writes the reports (free-option share at NOK 0, LK20 coverage, drawn events left per year, dropped follow-ups, ending wellbeing at 1-4 slots, invitations per year, worked example 17b and careless run 21c)

**Given** seeded runs
**When** they play
**Then** they follow the careless and careful policies of FR-9b with unexpected expenses from the run's seed, and every careless run in worked example 21 misses all three goals while the reference run (worked example 20) reaches all three
**And** the seeded runs build the kernel with `registry.build_kernel()` and run from `cli.py`, a composition root, because they need every slice's registrations; only the item check lives in `shared/content`, which imports no slice (AD-21)

**Given** the library is not frozen
**When** a gate other than the schema gate and the open-option gate fails
**Then** it reports a warning; from the freeze before the playtest, any failing gate fails the check, except a size or variety gate listed in the frozen manifest's `waived_gates`, which still reports (AD-7, Story 10.3)

**As built (2026-12-11, spec 8.11):** `python -m app.cli content check [--root] [--no-runs]` runs the item check and the library gates on every version, then the seeded runs on each candidate library (never `test-vN`), and prints one report (`ERROR`, then a status line per gate, `NOTE`, `REPORT`) and the time it took; it exits 1 iff a gate fails. Every gate has an id and a kind (`check_runner.GATE_KINDS`): `open_options` (kind `open_option`) always fails; the playtest minimum (`offer_messages`, `goal_reachability`, `hollow_win`, `months_without_event`, kind `minimum`) and the size and variety gates warn while the library is unfrozen and fail once it is frozen, except a size or variety gate listed in the manifest's new `waived_gates` (in the fingerprint), which prints `WARN … (waived)`. The check refuses an unknown id, a waiver of the playtest minimum and any waiver in an unfrozen manifest as schema errors. A gate is at least or at most its limit, and a gate that can't be measured is `SKIP` (a warning while unfrozen, a failure once frozen). New library gates: invitation activities (at least 12, `check.INVITATION_ACTIVITIES_MIN`), invitations per in-game year (an age range that covers the year, config `check_min_invitations_per_year`, 6), and every mechanism with a regular event before 18 and one from 18 (the before side waived for `credit_card` and `consumer_loans` while their FR-18 rows open at 18). Events per in-game year count an opener only in a year it can be drawn in, and the LK20 coverage counts the gift event too (#378). A follow-up that blocks a flag set by an opener option that opens it (sets any flag it requires, as the engine opens pairs), and that no library item clears, is a `NOTE` (#386; a note, not an error, since the PR #407 review: a static rule could fail valid content and every PR before the freeze). The item check names the missing `lists.yaml` kind for an open option's unknown effect (#378). The seeded runs live in `backend/app/seeded_runs.py`, which imports `shared` and no slice (its own import-linter contract) and gets the kernel from `cli.py`'s `build_kernel()` (AD-21): each run plays a life purely and in memory with `pipeline.apply` and `view`, a policy reading only the view. The catalogue: the reference run (worked example 20: the pengegave of `pengegave_min` saved, the summer jobs in months 18, 30 and 42, part-time taken in 19, full-time in 54, normal spending, the surplus to savings each month, the experience in 56 for goal 3; each run's seed is searched from its name for the first whose pengegave is NOK 10,000, see the 2026-12-12 note below), the second reference run (plus the free basic activities and the cheapest paid basic one once a month), the careless runs a, a3, a4, a5, b, d and e of example 21, 4 random-choice pairs, 3 same-seed pairs (first against last unlocked option), a NOK 0 run, runs with 1-4 free activities and run 21c. Goals 1 and 2 are read from one run with goal 1, by the engine's rule 13 check (`goals.check` with the life goal set to each in turn); goal 3 has its own run. Run gates: `goal_reachability` (the reference run reaches goals 1-3, the second reference run 1-2, each careless run none), `hollow_win`, `months_without_event` (at most 1), `months_without_invitation` (at most 2 a game year; an invitation arrived, or one is `message_eligible` and hasn't arrived that year), `follow_ups_per_run` (at least 3 on average, `check.FOLLOW_UPS_PER_RUN_MIN`), `random_pair_overlap` (3 × shared ≤ 2 × the smaller set) and `same_seed_follow_up`, and `open_options`. Reports: goal results with and without the activities, the careless runs' net savings, the free-option share before 18 from the NOK 0 run, LK20 coverage, drawn events left per game year (least over the runs), dropped follow-ups by id and reason (#386), ending wellbeing at 1-4 slots, invitations per game year (least and average), run 21c and example 17b. The unit tests play `test-v1`, never v1, and the end-to-end tests run the command on a temporary root with only test-v1's copy, so a content PR can't turn pytest red (PR #407 reviews). If a run's seed search fails, only that run stops; the other runs and the pairs still play. On today's v1 the check passes in about 11 s: the reference run reaches all three goals (NOK 106,928 with its own unexpected expenses), the second reference run reaches goals 1 and 2 (NOK 102,157), and every careless run misses all three (#48). Deviations, each because the kernel lacks the action, not invented around it: example 17b's money chaser (the hollow-win run) and its boundary runs, and careless run a2, need set weekly hours (12, 25, 26 and 40 h), which come with Story 6.6's hours offers, so they are `skipped` with the reason and the `hollow_win` gate shows `SKIP` (*resolved 2026-12-11, #406:* with Story 6.6 merged, careless a2 and the money chaser play through its hours offers, asked 2 h at a time as a player does, so they ramp towards 17b's hours; worked example 26c and the boundary runs at 25 h and 26 h are set test states (rule 12 alone on the hours set directly, the Rule Set's note of 2026-11-23); `hollow_win` takes the highest over goals 1-3 of 26c and the played money chaser, and is stopped when the played run doesn't complete or misses goal 1; the boundary runs are reported without activities, at the limits and with the best free activities); no careful crisis policy runs yet, since no crisis exists before Story 7.7 (a crisis `pending` stops a run, «the run stopped», until 7.7 adds its policy). The open-option gate probes every hub of every run: each option the view shows takeable (`phone.options`, `belongings.moped_offers`, `job.offers`, `credit.offer` with its first payment choice, `belongings.gift`) is applied on the side, the run's state unchanged, again whenever the month's takeable set changes, and the options an open option unlocks (the mopeds after the licence) from the state after it, once per game year and only with no open step there; only a refusal fails (another error stops the run), and the gate's detail names the hubs probed and the runs that stopped; and a refusal (or a policy's own take refused) is a failure, once per month and option; on v1 today it finds none (about 0.1 s more). A run that raises is caught and reported on the gates that read it; the open-option gate counts only refusals, so a stopped run never fails it. Beside the spine's list, `waived_gates` may also name the two other variety gates, `months_without_invitation` and `same_seed_follow_up`. LK20 coverage moved from a `NOTE` to a `REPORT` line. *(Updated 2026-12-12, #455, #440)* Each run has its own seed, no longer the one reference seed: the first seed, searched from a start derived from the run's name (SHA-256, `run_seed_from`), whose pengegave is `pengegave_min` (`gift_seed`), so worked example 20's NOK 10,000 gift still holds while the month draws differ from run to run. With one seed every run met the same draw index month after month (E-282 in month 28 in 23 of 42 runs), which skewed `months_without_event`, `months_without_invitation`, `follow_ups_per_run` and the free-option share. Goal 1 and goal 3 of a run share its seed, the random and same-seed pairs keep their fixed seeds, and a run whose search fails is stopped with «the seed search: …» while the others still play. Careless run 21c (worked example 21) is now also a set state, as 17b's boundary runs are (rule 12 alone, no events): example 20's hours on low spending, reported with goals 1, 2 and 3's weights without activities, at the activity limits and with the catalogue's best free activities (FR-33), 57/59/53, 68/70/63 and 62/64/57 on v1 (57 with goal 1's weights, as the example says). *(Updated 2026-12-13, retro actions J1 and F3, #48, `spec-gh-48-seeded-runs-laan-og-vakter.md`)* Four more runs: a card borrower, a card borrower who quits the job in month 40, a loan borrower and a shift taker. They are in the whole-life gates and have their own report. The careful crisis policy also takes the payment plan (right after asking family) and a job (after extra shifts; never the NOK 0 run), and the hub probe takes the consumer loan.

## Epic 9: Forstå tallene

A player can ask «Hvorfor?», sees «Tidligere valg» on effects of earlier choices, reads «Forenklet» notes and «Om tallene», pins a savings target and sees what comes next month.

### Story 9.1: Ask why something changed

**Tier:** Core (FR-38), never cut

**Slice:** `shared` (the «Hvorfor?» control in `frontend/src/shared/ui/`) + `explain`
**Extension points:** view parts (the explanation on result and money rows from every slice)

As a player,
I want to press «Hvorfor?» on a change,
So that I understand which choice or rule caused it (FR-38).

**Acceptance Criteria:**

**Given** a result or a money change with cause links
**When** I press «Hvorfor?»
**Then** it expands in place (`aria-expanded`) with the engine's explanation built from the cause links, naming the choice behind the change (UX-DR20)
**And** an effect with a system cause (wage, tax, mobile, unexpected expense, spending) is explained from the rules

**Given** an effect with shared causes, such as interest on a balance built from several choices
**When** it is explained
**Then** it lists up to the three largest whole-kroner shares and sums the rest, and the shares add up to the effect (FR-36)
**And** the BSU comparison line («I BSU ville dette vært …») is built only if the team keeps the in-play lines (they are on the cut list)

*(Decided by the group 2026-12-13, #393)* For the playtest, what is booked when a month ends (planned activities among it) never shows in «Hvorfor?» or «Tidligere valg» (`continue` books it and `ledger.open_month` empties the entries in the same action). «Om tallene» says so in a short note; keeping the previous month readable is deferred to after the playtest (`deferred-work.md`).

**As built (2026-12-09):** «Hvorfor?» shows on the result (surface 13), between the chips and the outcome list, and under every transaction row in the bank (surface 17); the hub's interest chip keeps its (i) sheet, and `/aaret` has none. The new `explain` slice's view part carries one explanation per result and per bank row of the open month, keyed by the result's id and the row's new `id` (the ledger's `entry_id`, `"<month>-<n>"`). A result names the choice («I januar valgte du «…».»), then one line per account it changed with the change beside it, and a line saying the choice set the wellbeing when it has a wellbeing chip. A bank row names its cause: a choice by month and option (with the year when the choice was in an earlier calendar year, «januar 2026»), a system cause by its `explain` text `system.<name>`, and only `system.savings_interest` may name a rate (the content check wants one for every name in `SYSTEM_CAUSES`). Interest entries now keep their per-cause shares (`LedgerEntry.shares`, defaulting to `{}`, so no state step), and the explanation lists the three largest and «Resten»; a share held by a choice names the choice, and one held by a system cause (gift money left after a purchase) gets that cause's short label `share.<name>` («Pengegaven»); an entry booked before has the rule line only. The texts are T-160-T-170 in `v1` and `test-v1`, drafts for the group; `lists.yaml` gains the placeholder `option`. The BSU comparison line is not built (`deferred-work.md`). The shared control is `frontend/src/shared/ui/Why/`, with a compact form for the bank rows, where each button is described by its row's text.

### Story 9.2: See when an earlier choice comes back

**Tier:** Extension (FR-37)

**Slice:** `shared` (the «Tidligere valg» note in `frontend/src/shared/ui/`) + `explain`
**Extension points:** view parts (the note on results, Hjem and the bank)

As a player,
I want to see when an effect comes from a choice I made earlier,
So that I notice how choices echo over time (FR-37).

**Acceptance Criteria:**

**Given** an effect with a cause link to an earlier choice
**When** it shows on a result, the hub or the bank
**Then** a «Tidligere valg» note shows a cobalt history icon and one sentence naming the month and the choice («Tidligere valg: Du sa ja til ekstravakter i september.»; as built, one generic sentence, see the note below), with the text read out by screen readers (UX-DR15)
**And** an effect with no cause link to an earlier choice never shows the note, and the note's text comes from the view (AD-13)
**And** every note names a choice that exists in the playthrough (F10)

**As built (2026-12-11, spec 9.2):** the `explain` view part gains the note `ExplainNote{label, text}` on each result (`ExplainResult.earlier`) and bank row (`ExplainEntry.earlier`), and `ExplainPart.event{event_id, earlier}` for the event gate while `pending` is `event`. An effect traces back to an earlier choice when its choice record is from a month before the open month, or, for an event choice this month that answers a boomerang follow-up that arrived this month (5.5), through the stored `follow_ups` item to the opener's record (its event and the month it was opened in); with no such record there is no note (F10 holds by construction). A bank row traces back only through its own `choice:<seq>` cause, so wage, spending, transfers and interest (whose shares «Hvorfor?» already names) get none. The note shows on the result between the chips and «Hvorfor?», on the event gate under the event's text when the month's event is an arrived follow-up, and on each bank row it applies to; the hub gets none, since its chips sum many entries and no single effect there has a cause link of its own («Hjem» in the extension points is read as the event gate on `/hjem`). The sentence is one generic text for every kind of choice record, «Du valgte «{option}» i {month}.» (T-641, label T-640 «Tidligere valg», both libraries, drafts for the group), not a hand-written one per option as in the UX example; `{month}` carries the year when the choice was in an earlier calendar year. The shared control is `frontend/src/shared/ui/PastChoiceNote/`, with a compact inline form on the bank row (our own call: the mockup has the note only on the result). No e2e: no seed reaches a follow-up, and the unit tests cover the rendering and the screen-reader text.

### Story 9.3: Read what the game simplifies

**Tier:** Extension (FR-40). A-23 and SM-2 rest on it, so the team aims to build it

**Slice:** `shared` (the `seen_disclosures` table and the «Forenklet» note in `frontend/src/shared/ui/`) + `explain`

As a player,
I want the game to tell me where it simplifies real life,
So that I know what's real and what isn't (FR-40).

**Acceptance Criteria:**

**Given** a mechanism with a disclosure (D1-D26) appears for the first time on my account
**When** its screen shows
**Then** a «Forenklet» note card with the text (at most 62ch) and a small «Skjønner» shows under the heading (UX-DR28)

**Given** I press «Skjønner»
**When** the disclosure call succeeds
**Then** the id is stored in `seen_disclosures` for my account, added to the page-session record with no refetch (AD-18), and focus moves to the (i) beside the heading where the text stays
**And** the note isn't shown again on any device or in a later playthrough, and the record survives a new life (FR-43)

**Given** I open «Om tallene» from the menu (`/om-tallene`)
**When** the page loads
**Then** it shows all 26 disclosures grouped by theme, rendered from my playthrough's pinned library, or from the start versions when no life is active (UX-DR39, AD-13)
**And** when «Skjønner» fails or the device is offline, the note stays, an error shows with «Prøv igjen», and it is never marked as seen only on the device

**As built (2026-12-11, spec 9.3):** the account's record is the table `seen_disclosures(user_id, disclosure_id, seen_at)` (migration 0007, PK on both, FK to `users` with cascade, RLS), written by `POST /api/disclosures/seen` (`{disclosure_id}` strict, `D1`-`D26`, 204, an upsert with `ON CONFLICT DO NOTHING`, so a repeat is a no-op) outside the game pipeline: no action, state field or result. Every game view reads the ids once and passes them to the engine as `ViewContext.seen_disclosure_ids`. The `explain` view part gains `disclosures: [ExplainDisclosure{id, screen, label, title, text, seen}]`, the disclosures whose mechanism is on screen now, in the trigger table's order (`features/explain/engine/disclosures.py`): hub D17 (after the pengegave), D23 (when the month summary has rows) and D16 (when stress or social changed); plan D26; bank D6 (always), D24 (the BSU has been opened: open or closed), D3 (BSU open), D22 (the BSU has money in it, or it is closed), D18 (the savings covered a payment), D19 (the balance went below 0), D25 (a wage has been paid), D1 (tax has been paid), D10 (the moped licence is offered: its FR-18 row opens in month 13, Story 8.2), D8 (a moped is owned: `owns_moped`, Story 8.3), D9 (the open month has a moped running cost: insurance or fuel under a moped buy's cause, Story 8.3) and D11 (the card opens in month 37, Story 7.1); job D12 and D2 (the part-time job has opened) and D13 (the full-time job has opened); recap D14 (always); ending D15 (a completed life). The client shows a screen's first unseen one as the note under its heading (the hub's right after the «Denne måneden» section, outside it, so the region keeps only the month's content and UX-DR38's four parts stay in view; its (i) sits by «Denne måneden», since the h1 is hidden) and the seen ones behind a 24px (i) beside the heading, which opens a sheet with their texts and the pointer to «Om tallene»; the next note shows after «Skjønner». A 204 adds the id to the page session's `seenDisclosures` with no refetch and focus moves to the (i); offline nothing is sent; a lost answer gets one `GET /api/game`, and the note goes only when that view shows it as seen. «Om tallene» is `/om-tallene`, a row in the menu before «Dette lagrer vi»; `GET /api/disclosures` returns the six groups from `lists.yaml`'s `disclosure_groups` with each text, from the pinned library on an active or completed life and from the start versions otherwise. The texts are kind `disclosure` (T-650-T-675 `d1`-`d26`, from the brief without «Forenklet: », and T-676 `label` «Forenklet»), in both libraries; the content check exempts them from the year and month rules, and wants every id in exactly one group. The recap and ending get their disclosures from /hjem as a prop, since `year` can't import `explain`. D4, D5, D7, D20 and D21 have no trigger yet; the stories that build loans, payment plans and family loans add theirs (Story 8.3 added D8 and D9, PR #400). `cli clear-game-data` also empties `seen_disclosures`, so the playtest's testers meet every note for the first time. No e2e. *As built (2026-12-12, #426, superseding «D4, D5, D7, D20 and D21 have no trigger yet» for all but D7):* the bank adds D4 (the card's or the loan's FR-18 row has opened), D21 and D5 (the loan's row has opened), after D11, all from month 37 (*changed 2026-12-13, #497:* D21 and D5 from the loan row's first offer month, M-130 in month 49, or while a consumer loan runs (`has_consumer_loan`); `unlocks.has_been_offered`). D20 is on a seventh screen, `crisis`: active while the crisis step offers the payment plan (a crisis is open, its stored event has the plan's text, the card owes something, no plan runs, the month is before 60), read from shared data only. `CrisisStep` gets the crisis disclosures from /hjem as a prop, as the recap does, with the note under the event's text and the (i) beside the h1. D7 waits for #419.

### Story 9.4: See what's coming next month

**Tier:** Core (the upcoming costs, FR-57)

**Slice:** `explain`
**Extension points:** upcoming costs (every slice that charges next month registers its provider)
**Touches:** `money`, `work`, `credit`, `belongings` (their upcoming-cost providers)

As a player,
I want to see next month's known costs before I continue,
So that I can see a cost coming before it hits and plan my money (FR-57).

**Acceptance Criteria:**

**Given** the bank
**When** I open «Hva kommer neste måned»
**Then** it lists next month's known fixed and everyday costs and the loan, payment-plan and family-loan instalments, with the card as its current balance, and is empty in month 60

**Note (Story 9.4, 2026-12-11):** built with the providers that exist (`work`'s tax, `money`'s bills and everyday costs, `belongings`' moped). `credit` (Epic 7) must register its own with `add_upcoming_costs` at orders 50-59: the card's current balance as a row with `balance=True` (left out of the total and the test), and the consumer-loan, payment-plan and family-loan instalments as charges; each instalment provider is compared with the next month's booking, in `COMPARED` in `backend/tests/test_upcoming.py` or, for a row that books `internal/transfer`, in its own slice's tests. Spending and the unexpected expense are not listed (FR-23, FR-24). *(#422, 2026-12-11)* `credit` registers the family-loan instalment (50), the consumer-loan instalment (51) and the card as its current balance (59, `balance=True`); the card bill isn't a row (FR-57: not a forecast), and none of the three is in `COMPARED`, since all book `internal/transfer`, so `credit`'s own tests compare them. *(Story 7.8, 2026-12-12; updated 2026-12-14, retro action I5)* `credit` also registers the payment-plan instalment (52, `upcoming_plan`), and `credit/tests/test_plan.py` compares it with the next month's booking.

### Story 9.5: Pin a savings target and see this year's activity spend

**Tier:** Can be cut (the savings target and activity spend, FR-57)

**Slice:** `explain`
**Extension points:** after-action hooks (reacting when an option is taken, given or closed); selection proposers (the savings target's bank messages); facts (open-option status from `phone`; activity spend by kind from `work`)

As a player,
I want to save towards something I choose and see what activities have cost this year,
So that I can follow my progress towards it (FR-57).

**Acceptance Criteria:**

**Given** an option with a price, opened or not
**When** I pin it with «Bytt sparemål»
**Then** it becomes my one savings target (an option with two prices is pinned as one of them), pinning moves no money and isn't a choice, the target can be changed any month, and an unopened one shows when it opens (FR-18)
**And** progress is the current account plus savings against the price, at most 100 %, from the engine, without BSU or the card, shown after the planned payments before continuing (UX-DR23)

**Given** my current account is below NOK 0, so the current account plus savings is negative
**When** the savings target's progress is worked out
**Then** it is clamped to 0-100 % and shows 0 %, never a negative percentage, and the bank-message thresholds (Story 5.2) are compared on the clamped progress, so climbing back from below 0 to 25 % sends the 25 % message once, with a test (FR-57, #123)

**Given** the pinned option is taken, given as a gift, or closes
**When** that happens
**Then** the target is cleared with a short note, and bank messages for the target's thresholds follow it (FR-55)

**Given** the bank
**When** I open «Aktiviteter i år»
**Then** it shows this in-game year's applied activity cost by kind (worked example 25)
**And** only options that can open in this playthrough can be pinned, so a goal-1 or goal-2 player can't pin the experience

**As built (Story 9.5, 2026-12-11):** `explain` owns a small section (the pinned target, and the note of the last one cleared), the action `pin_savings_target{target}` (`wrong_step` in the setup; `invalid_option` for a target that is unknown, taken or closed), an after-action hook (order 20), the bank-message proposer (message order 21; arrival `savings_target`, M-170–M-173) and two view fields, `explain.savings_target` and `explain.activity_spend`, shown in one panel after «Hva kommer neste måned» and before the life goal. The targets are the goal's FR-18 rows with a price; the moped gives two, `moped_used` and `moped_new`. The «open-option status from `phone`» fact became a shared function instead (`shared/engine/open_options.py`, `option_taken`), since a fact can't read the library: `phone` and `explain` both call it. `work` provides the fact `activity_spend_this_year` (order 140). The car-licence gift and a closing are no actions, so every reader derives a cleared target from the stored one too; the note stays until the player pins again. A taken target's note names the item («Du har Egen moped nå, …»), and a closed target has its own note («… kan ikke kjøpes lenger, …»). The progress bar moved to `shared/ui/Progress` (the life goal uses it too). Not built, an open point: the result's outcome line for the target («Sparemålet Billappen: 79,8 % → 72,1 %», EXPERIENCE.md) and the hub tile's after-plan mark for it; neither is in this story's criteria. *Decided by the group 2026-12-13 (#471):* both are removed from EXPERIENCE.md for the playtest and reconsidered after it (`deferred-work.md`). Decided by the user on 2026-12-12: the experience's progress counts the money after debt, the same money as the bank's «Mangler» (FR-48, rule 13; FR-57 reworded), and December's activity spend belongs to December's year (applied when January opens, so a new year starts empty; month 60 includes it once the life completes). Since December otherwise never shows, January of years 2-5 adds a line with last year's whole total, December included (T-819; `work`'s fact `activity_spend_last_year`, order 141). *As built (2026-12-12, #473):* the threshold messages are proposed with `carry=False`, so one that doesn't fit the month's cap is dropped and proposed again next month for the target pinned then, never carried with an old target's name.

## Epic 10: Playtesten

The group can run the playtest: records per tester and export by tester code, the content freeze, the manual and measured checks before the playtest, the test players close to each ending, and the clean-up afterwards. Epic 1 covers the tester-only sign-up, the playtest environment and the daily check.

**Changed 2026-12-14 (#568):** no playtest before the delivery. Stories 10.1, 10.2 and 10.5 stand as built. 10.3 is done without the freeze, 10.4 runs against the demo environment, and 10.6 takes the demo environment down. See `.docs/planning-artifacts/sprint-change-proposal-2026-12-14.md`. **Changed 2026-12-15 (#484):** 10.4 is done with part 1 only; the hand checks are dropped.

### Story 10.1: Record what testers do

**Tier:** Core

**Slice:** `playtest`
**Extension points:** shell hooks (on-action; extra locks: the playtest record after the playthrough; on-account-deleted: the record and `testers_left`); facts (`ending`, `life_goal`, `invitations_received`, `invitations_applied`, read from `facts.py` and the kernel's results, never another slice's section; the activity counts come from the kernel's `choices` section and the plan time from `plan_version`, #299)

**As built (2026-12-08):**
- The kernel has `add_on_action(order, hook)` and `add_lock(order, lock)`. The pipeline takes the locks right after the playthrough lock and runs the hooks right after the engine step, both only while `PLAYTEST_RECORDS` is on. The hook is `records.on_action(session, user, before, after, action, now, kernel)`: `user` is the account id, `created_at` and `is_test`, and `kernel` lets it read `life_goal` through `merged_facts`. A hook that raises rolls the whole action back.
- `DeletedUser.removed` is replaced by `playtest_records`, the switch, which `delete_account` takes from settings. The hook always deletes the record and decides "removed" from its own `DELETE … RETURNING`.
- `playtest_records` (one row per account, no foreign key, JSONB lists) holds `first_choice_s` (to the first action that adds a `results` entry: today the pengegave and events), the Europe/Oslo play days, and one entry per playthrough: how it started, highest month, completed, goal, ending, net savings at 20 and the seconds per in-game year (gaps of at most 10 minutes, `SESSION_GAP`, in the same playthrough and game year). `playtest_counters` has the one `testers_left` row.
- Net savings at 20 and the ending are set by the action that completes the playthrough since Stories 3.6 and 4.4 (2026-12-10, #299). Story 4.6 (2026-12-10) sets `play_again` after a completed life and `start_over` after one ended early, since its start passes the old state as `before`. Left to later stories: months with applied activities, months whose activities changed, the month-plan time and applied invitations are added to the record by the stories that add activities, the plan and invitations (6.1, 6.2, 5.2). *Done (2026-12-12, #299, `fiks/playtest-record`):* each playthrough entry has `months_with_activities`, `months_activities_changed`, `invitations_received`, `invitations_applied`, `plan_seconds` and `months_planned`, defaulted to null, so rows stored before still validate and export; the ACs are on 6.1 and 6.2, and 5.2's «As built» says it adds nothing.

As the team,
I want a small record per tester account,
So that we can measure the success metrics in §7.1 (FR-50).

**Acceptance Criteria:**

**Given** `PLAYTEST_RECORDS` is on
**When** the pipeline confirms an action
**Then** one `records.on_action(session, user, before, after, action, now, kernel)` updates the account's record in the same transaction: time to the first real choice (from sign-up), session lengths (time between confirmed actions within an in-game year, not counting gaps above 10 minutes, a constant in the playtest slice), play days in Europe/Oslo, the highest month per playthrough, completed playthroughs with ending, goal and net savings at 20, playing again, starting over, months with applied activities, months whose activities differ from the month before, plan time, and invitations whose activity was applied
**And** all times come from the server's `now`, records are never rebuilt from `action_log`, and they hold no choices, game content, email address or nickname

**Given** the metric definitions in PRD §7.1 (#82)
**When** the record's fields are fixed
**Then** each field serves a metric, and nothing else is recorded: time to the first real choice runs from `users.created_at` to the first confirmed real choice (SM-10, FR-11); play days are stored as Europe/Oslo dates, so the export shows play on a later day than the first sitting (SM-6); session lengths serve SM-11 and CM-5; the highest month and completed playthroughs with their ending serve SM-5 and tell the scorers which testers SM-3 counts; playing again and starting a second playthrough serve SM-6 and SM-8; starting over is counted apart from playing again (§7.1); the month-plan and invitation counts serve CM-4
**And** the quiz, the written explanations and the survey are never stored in the game; they are collected by tester code outside it (NFR-3)

**Given** a playthrough is deleted by a new life (FR-43)
**When** the new life starts
**Then** the record is updated before the old playthrough is deleted, and it survives

**Given** a tester deletes the account, or the inactivity job does
**When** `delete_account` runs
**Then** the record is deleted in the same transaction, and `testers_left` goes up by one only when the row was removed, the switch is on, the account isn't a test account, and its address is in `tester_codes`
**And** with the switch off, and for a test account, nothing is recorded, with a test for each

**Given** a tester who deleted the account signs up again with the same address
**When** the new account plays and the records are exported
**Then** `testers_left` is not lowered, because nothing links it to an address: it counts deletions, and a returning tester stays in it once per deletion (FR-50, AD-15, #123)
**And** the new account gets a new record, which the export (Story 10.2) joins to the same tester code, so the analysis sees the tester as the same person who came back, and reports `testers_left` as account deletions, with a test

### Story 10.2: Export the records by tester code

**Tier:** Core

**Slice:** `playtest`

**As built (2026-12-09):**
- `python -m app.cli playtest export <file|->` (`features/playtest/export.py`, called from the slice's CLI) needs `PLAYTEST_RECORDS` on. It reads one `REPEATABLE READ`, read-only snapshot: `playtest_records LEFT JOIN users LEFT JOIN tester_codes` on `users.email = tester_codes.normalized_address`, and `testers_left`.
- The output is one UTF-8 JSON document, `{"testers_left": n, "testers": [...]}`. Each entry is `code` plus the record's fields without the working fields `last_action_at` and `last_month`, sorted by code, so fields later stories add to `Record` are exported too. A test account is skipped as a test whether or not it has a code (this also covers an account marked after it was recorded); a record with no user or no code is skipped as "no code". The terminal shows counts only, and exported + skipped = rows read.
- Every row is validated and the whole document built before anything is written. The file is opened with `open(path, "x")`, so an existing file is never overwritten, and a failed write removes it. With `-`, stdout carries only the document; the counts and the log line go to stderr. Each failure is one fixed line.
- The runbook has the export («Eksport etter playtesten») and a fallback where every step is a command or a named dashboard action. The dump and restore (`pg_dump`/`pg_restore` through `docker run --rm postgres:17`, with `--clean --if-exists` because the dump creates `public`) and the row counts were rehearsed locally. The Postgres resource is the IaC SDK's `database(...)`, not `service(...)`: it owns the volume, and `postgres(...)` would pin Postgres 18. The `railway ssh` path for `-` is not checked yet, so the runbook doesn't offer it until it is.

As the team,
I want to export the records by tester code,
So that the analysis never sees an email address (FR-50, NFR-3).

**Acceptance Criteria:**

**Given** the playtest has run
**When** a team member runs the export with `railway run` from a checkout of the deployed commit
**Then** it joins each record to its tester code through the normalized address, writes codes and never email addresses or nicknames, skips accounts with no code and test accounts, and the output stays on the team member's machine (AD-14, AD-15)

**Given** the database has to move to the Railway Postgres fallback during the playtest
**When** the team switches
**Then** the backend is stopped, a `pg_dump` of Supabase is restored into Railway Postgres, the row counts of `users`, `playthroughs`, `action_log` and `playtest_records` match, and only then `DATABASE_URL` changes and the backend starts (AD-14, #125)
**And** there is no switch without a dump (a paused Supabase project is restored from its dashboard first), the dump file is deleted with the other playtest data (Story 10.6), the steps are written as a runbook in the repo before the playtest, and the switch is recorded as a deviation from the course requirement

### Story 10.3: Freeze and tune the content before the playtest

**Changed 2026-12-14 (#568):** part 2's freeze is cut, because no tester will play the game. v1 stays `frozen: false`. If there is time, the team tunes the values (#48) and records them in Rule Set v1's parameter table; if not, the table records the tuning as not done. The story is done with part 1 as built. The `seeded_runs._record_month` fix for crisis months was already made (#488); v1's `months_without_event` is 0.

**Changed 2026-12-15 (#48):** the tuning isn't done, for lack of time, and Rule Set v1's Parameters section says so. V1 is delivered with the values as they stand.

**Tier:** Core

**Slice:** `— (content)`

As the team,
I want the figures tuned and the library frozen before testers start,
So that every tester plays the same, checked game (FR-58, NFR-4, #126, #48).

**Acceptance Criteria:**

**Given** the tuning values in Rule Set v1's parameter table (OQ-8)
**When** the tuning deadline comes, 3 days before the content freeze (PRD §4.4)
**Then** the values are set with real event costs from the drafted events, and the second reference run still reaches goals 1 and 2 with a margin the team accepts (#48)
*(2026-12-14, #568)* No content freeze, so no tuning deadline. If there is time, the team tunes the values and records them in Rule Set v1's parameter table; if not, the table records the tuning as not done. #48 tracks it.

**Given** the library and config
**When** the team freezes v1 (`frozen: true`) in the pull request that opens the playtest, merged by the core checkpoint
**Then** any failing FR-58 gate fails the content check from then on, mechanics changes need a new version folder, text-only corrections are allowed, and `cli clear-game-data` runs once (AD-7)
**And** testers never play an unfrozen version; if the library is short, the freeze still merges, with the size and variety gates it misses listed in the manifest's `waived_gates`, each named in the pull request and in the playtest report (AD-7, #126)
**And** the content check refuses a waiver for the playtest minimum (schema, open options, goal reachability, hollow win, at most one active month without an event, every offer message, a crisis event for each rule 8 trigger, the basic activities), with a test that a waiver for one of them fails
*(2026-12-14, #568)* The freeze is cut: v1 isn't frozen, so the one-off clear at the freeze doesn't run; stored games that no longer fit are cleared as AD-7's #336 note says. The waiver refusal and its test are built (part 1).

**Given** a frozen version
**When** a text-only edit changes a template's placeholders
**Then** the fingerprint fails CI, because each template's set of placeholder names counts as a non-text field in it, so a stored message, result or cause line can never meet a placeholder it didn't capture; a text that needs a new figure goes in a new version folder (AD-7, AD-13, #123)
**And** a test adds a placeholder to a frozen fixture's template and asserts that the fingerprint check fails, while a wording change with the same placeholders passes
*(2026-12-14, #568)* Built and tested in part 1, on a frozen fixture.

**Split (2026-12-12):** the story is built in two pull requests. Part 1 (`spec-10-3-del-1-frys-sjekker.md`) builds every freeze check in `shared/content` and `cli.py` and freezes nothing: a frozen library needs a frozen config (NFR-4), the crisis gate (#406), the playtest minimum's eight ids, placeholder names in the fingerprint (#123), defaulted fields left out of it (#178), and `content fingerprint` printing complete versions only. Part 2 tunes the figures (#48), sets `frozen: true` and the fingerprints on config and library v1, and lists its `waived_gates`. Before part 2 can go green, the seeded runs must count a crisis month's event (`seeded_runs._record_month`, `deferred-work.md`): the non-waivable `months_without_event` gate shows 14 on v1 today, all crisis months. *Decided by the group 2026-12-13 (#495):* the end check for the examiner users (`backend/tests/test_ending_players.py`, `slutt-*` on v1) stays strict before the freeze. Part 2 re-checks it after tuning and setting `frozen: true`: each examiner user still reaches its ending on frozen v1, or its policy is re-recorded in the same PR.

**As built (2026-12-12, part 1):** `check_runner.PLAYTEST_MINIMUM` holds `schema`, `open_options`, `goal_reachability`, `hollow_win`, `months_without_event`, `offer_messages`, `crisis_events` and `basic_activities`; a waiver of any of them is a schema error «can't be waived; it is part of the playtest minimum» (`schema` and `basic_activities` always fail as schema errors, so they have no gate line). The gate `crisis_events` (kind `minimum`) counts the 9 cells of rule 8's triggers by game year (below zero 15-19, missed minimum and debt 18-19); a cell only the `general` fallback covers is missing (FR-32b); v1 and test-v1 have 9 of 9. Unfrozen, only `open_options` fails, as before, so `months_without_event` (14 on v1 today) warns until the freeze. A frozen library naming an unfrozen config is a schema error on its manifest; the config isn't hashed into the library. The fingerprint counts a text as its sorted placeholder names (nothing for a text with none) and leaves out fields at their default, so no `backfill.yaml` is built yet. Open for part 2: v1's 14 months without an event are crisis months, since `seeded_runs._record_month` reads only `selection.event`, while PRD «Highlight event» counts a crisis event; the fix is in `seeded_runs.py`. *(2026-12-12, #488, PR #503)* Fixed: `_record_month` also counts `selection.crisis`, and v1's `months_without_event` is 0 (content check 2026-12-14).

### Story 10.4: Check devices, accessibility and speed by hand before the playtest

**Changed 2026-12-14 (#568):** part 2 runs against the demo environment, with no freeze first and no invitations after it. The criterion «the aggregated playtest results added to the repo afterwards» is dropped. If Railway Free sleeps, «the server was asleep» is measured as NFR-10 writes it; otherwise a restart of `backend` stands in, as before.

**Changed 2026-12-15 (#484):** part 2 is dropped. The team doesn't have time for the hand checks before the delivery, so the story is done with part 1, and the criteria about devices, the keyboard and screen-reader runs, the session check by hand, and the NFR-9 and NFR-10 measurements are **not met**. What covers some of it: Playwright with axe in three browser engines at four widths, `login.spec.ts` for the redirects, and the p90 bound in CI. What nothing covers: real phones and tablets, a screen reader through the whole game, and the speed on a throttled phone. The form in `frontend/e2e/manual-checks.md` is kept for a later playtest, with every empty row meaning «not run».

**Tier:** Core

**Slice:** `— (manual checks)`

As the team,
I want the manual checks done and written down before each playtest,
So that what CI can't measure is still verified (NFR-1, NFR-2, NFR-9, NFR-10).

**Acceptance Criteria:**

**Given** the playtest environment
**When** the team runs the main flow from creating a user to the ending
**Then** it works on Safari on an iPhone, Chrome on an Android phone, a tablet, and Chrome or Edge on a Windows laptop (NFR-1)
**And** a keyboard-only run and a phone screen-reader run pass, including WCAG 2.5.7 dragging, 2.5.8 target size and 3.3.7 redundant entry (NFR-2)

**Given** NFR-7's list of refusals and its five cases that aren't refusals
**When** the team compares it with the automated tests
**Then** every line has a test, and a missing one is written before the playtest

**Given** the playtest environment
**When** an ended session, with its cookie still in the browser, opens `/hjem`, and a logged-in player opens `/`, `/logg-inn` and `/ny-bruker`
**Then** the first ends on `/logg-inn` with no loop, and the others end on `/hjem` (Story 1.4 tests this automatically; here it is repeated by hand)

**Given** a mid-range phone on throttled 4G
**When** the team measures against the playtest environment
**Then** the result after a choice shows within 1 s for 9 of 10 choices and within 3 s for all, the same for a quiet month and for placing or removing an activity, the first visit is usable within 3 s, and when the server was asleep, a loading message shows within 1 s and the game is usable within 10 s (NFR-10)
**And** the logged server time per month process and save has a p90 of at most 300 ms, and all results are written to `frontend/e2e/manual-checks.md`, with the aggregated playtest results added to the repo afterwards (NFR-9)

**Split in two (2026-12-12, spec 10.4).** The story is done in two parts, so the repo part can be merged before the content freeze and the hand checks run against the frozen build:

- *Part 1, the repo (built 2026-12-12).* NFR-7's list is compared with the tests in `frontend/e2e/nfr-7-coverage.md`: one row per case (76 rows: 65 refusals, split where one line of the list holds several, the five non-refusals with the drop split in two, and the five testable consequences), each naming the test that covers it. Seven rows had no test of their own and got one: an event choice and a plan change for another month, a plan change after continuing, an action on a life a new one replaced, a refused action's log lines without the email or password (`backend/tests/game_api/test_nfr7_cases.py`), an activity before its age (`test_plan.py`) and a one-off shift with no job (`test_shifts.py`). An engine test that asserts the refusal code counts as the case's own test, since the shell answers every engine refusal the same way. `frontend/e2e/manual-checks.md` gets the form for part 2: the devices, the keyboard and screen-reader runs with 2.5.7, 2.5.8 and 3.3.7, the session and redirect check, and the NFR-10 and NFR-9 measurements with how to take them.
- *Part 2, by hand (after the freeze, before the invitations).* The team runs the form against the playtest environment and fills it in. The story is done when every row has a result, a failure has an issue, and the aggregated playtest results are added after the analysis. How the form reads four criteria, since the playtest environment can't run them literally: a whole life takes about an hour and the playtest has no month-59 users, so each device creates its user, plays the first three months and plays months 59-60 and the ending, with the months between on any device (NFR-1); Serverless is off (AD-14), so «the server was asleep» is a restart of `backend` before the invitations (NFR-10); a laptop emulating a phone is only a fallback, recorded as «Partly» (NFR-10); and the server time per month is the `duration_ms` of the access lines with `action` `continue`, status 200 and `replayed` false, from any window of the log (NFR-9; #485). A failure gets an issue, and the team decides at the core checkpoint whether it holds back the invitations.

### Story 10.5: Log in as a test player close to each ending

**Tier:** Core

**Slice:** `year`
**Extension points:** seeds (the four month-59 users as JSON action lists validated by `kernel.game_request_type`, importing no other slice; seeding is gated by `APP_ENV`, never by `PLAYTEST_RECORDS`)

As an examiner,
I want ready-made test players in month 59 close to each ending,
So that I can see every ending without playing a whole life (NFR-6, FR-41).

**Acceptance Criteria:**

**Given** every other story that changes play is done (wages, open options, activities and crises included)
**When** the seed script runs
**Then** it adds users in month 59 close to each of the four endings (real win, hollow win, goal not reached, loss), each made by scripted play from month 1 through the pipeline in both of Story 2.9's sets, never by writing state
**And** CI asserts each user's target state and that the last months give its ending, and the README lists each user, its state and its password

**Given** these users and their dumped view fixtures
**When** the end-to-end run reaches the ending
**Then** Playwright and axe check each ending screen with them (AD-20)

### Story 10.6: Clean up after the playtest

**Changed 2026-12-14 (#568):** no playtest, so there are no tester codes, records, exports or form answers to delete. These criteria replace the ones about tester data. Its «I want» becomes: I want to take the demo environment down on the date the group sets (#580).

**Tier:** Core

**Slice:** `playtest`

As the team,
I want to delete everything from the playtest when the analysis is done,
So that no data outlives the project and nothing keeps costing (NFR-3, NFR-5).

**Acceptance Criteria:**

**Given** the date the group set for taking the demo environment down (#580) has come, or before it the Free plan's credit runs out (AD-14) or Story 1.9 is cut
**When** the team cleans up
**Then** `daily-check.yml` is disabled, a running Daily check run is cancelled, and the repository variables `PLAYTEST_URL` and `CADDY_URL` are removed first, so the daily check never runs against a deleted host; the daily check's secrets and the Railway token are revoked, the GitHub environment `playtest` is deleted, and an open `daily-check` issue is closed by hand; then the Railway, Vercel and Supabase projects are deleted, the local tester-code file (`koder*.csv`), the folder `~/playtest-data/` and the demo environment's entries in the team's password vault are deleted; #92 and #197, if still open, are closed with a comment that says what the spike didn't check; and the date is written in `docs/playtest/runbook.md` (NFR-3, NFR-5)
**And** the README, `PRODUCT.md`, PRD §0, FR-50, NFR-5 and NFR-11, architecture AD-14 and AD-15, the spine's technology table and SOLUTION-DESIGN's hosting table, the Epic 1 notes and Story 1.9's note say that the demo environment was taken down and on which date, in a PR merged before the delivered commit if that date comes before the delivery
