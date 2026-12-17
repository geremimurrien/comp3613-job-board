# Test & coverage evidence

Part 4 (tests & coverage), P4: Johnathan Laldeo
Sprint 3 update (test evidence after the fixes), Person C: Johnathan Laldeo

## How to reproduce

```powershell
pip install -r requirements.txt          # includes pytest-cov
pytest                                   # runs all tests + prints coverage
pytest --cov-report=html                 # browsable report in docs/coverage/html/
```

Tests run against a throwaway SQLite file in the OS temp folder (set in
`tests/conftest.py`), so they never touch the developer `database.db`.
Each API test re-seeds the database, so tests are independent of order.

## Result (measured 2026-12-02 on `main` @ `093e555`, after PRs #1–#16)

- **189 tests: 189 passed, 0 failed, 0 expected failures.** All 7 xfails from
  Sprint 2 are fixed (#9) and their markers were removed.
  Full list in [`coverage/test-results.txt`](coverage/test-results.txt).
- **Coverage (line + branch): 71%** (was 67%). Full report in
  [`coverage/coverage.txt`](coverage/coverage.txt).

| | Sprint 2 (23 Nov, after #1–#5) | Sprint 3 (2 Dec, after #1–#16) |
|---|---|---|
| Tests | 148 | 189 |
| Passed | 141 | 189 |
| Expected failures (xfail) | 7 | 0 |
| Coverage | 67% | 71% |

### Job-board modules

| Module | Starter | Sprint 2 | Now |
|---|---|---|---|
| `routers/board.py` | 60% | 96% | 94% |
| `services/applications.py` | 16% | 85% | 87% |
| `services/listings.py` | 27% | 95% | 94% |
| `services/application_states.py` | 97% | 97% | 97% |
| `services/application_history.py` | (new) | 93% | 94% |
| `models/application.py` | 100% | 91% | 91% |
| `models/status_change.py` | (new) | 100% | 100% |
| `routers/ui_graduate.py` | (new) | (new) | 100% |
| `services/graduate_views.py` | (new) | (new) | 100% |
| `dependencies/roles.py` | (new) | (new) | 100% |
| `routers/ui_employer.py` | (new) | (new) | 79% |
| `services/employer_views.py` | (new) | (new) | 62% |

`board.py` and `listings.py` are 1–2 points lower than in Sprint 2. What is
uncovered: the error responses of the reject/unpublish/notify routes and the
history-error branch of the applicants route in `board.py` (lines 116, 126,
136, 167), and the subscriber loop of `notify_subscribers` in `listings.py`
(no test calls the manual notify endpoint with a published listing). The rest of the project
total is mostly FastStart base code (server config panel, SSR auth pages).
Course tooling (`report_pdf.py`, `transcript_export.py`, `usecase_diagram.py`,
`skill_integrity.py`, `cli.py`) is excluded in `.coveragerc`.

## Test suites

| File | Owner | Level | Focus |
|---|---|---|---|
| `tests/test_acceptance.py` | P4 | HTTP API | One class per acceptance criterion AC1–AC16 |
| `tests/test_states.py` | #1 | Unit | Every legal/illegal State transition |
| `tests/test_models.py` | #2 | Unit | `Application.perform()` and `StatusChange` |
| `tests/test_apply_privacy.py` | #2 | Service | DCIT eligibility, external apply, re-apply, applicant privacy |
| `tests/test_listings.py` | #3 | Service/API | Approval workflow, `is_open`, publish-notifies |
| `tests/test_transitions.py` | #5 | API | Owner-only transitions, `StatusChange` + `Notification` persisted, history |
| `tests/test_uat.py` | #4 | HTTP API | End-to-end UAT scenarios |
| `tests/test_ui_shared.py` | #11 | SSR | Role-based navigation and route guards |
| `tests/test_ui_employer.py` | #12 | SSR | Employer listing, applicants and transition pages; closed-listing actions |
| `tests/test_ui_graduate.py` | #13 | SSR | Graduate jobs, subscribe and apply pages |
| `tests/test_ui_graduate_applications.py` | #14 | SSR | Graduate "my applications" page |
| `tests/test_ui_graduate_notifications.py` | #15 | SSR | Graduate notifications page |
| `tests/test_unit.py`, `test_integration.py`, `test_scenario.py` | Starter | Mixed | Auth, password hashing, smoke |

## Acceptance criteria → tests

| # | Criterion | `test_acceptance.py` class | Also covered by |
|---|---|---|---|
| 1 | Graduates browse, subscribe, apply | `TestAC1GraduateRole` | `test_ui_graduate.py` |
| 2 | Employers submit listings, review own applicants | `TestAC2EmployerRole` | `test_listings.py`, `test_ui_employer.py` |
| 3 | Admins review/publish, notify, export | `TestAC3AdminRole` | `test_listings.py` |
| 4 | Pending hidden until published | `TestAC4PendingNotVisible` | `test_listings.py` |
| 5 | Apply mode external-link / collect | `TestAC5ApplyMode` | |
| 6 | Hidden after deadline | `TestAC6Deadline` | `test_listings.py` (`is_open`) |
| 7 | Publishing notifies subscribers | `TestAC7PublishNotifies` | `test_listings.py`, `test_ui_graduate_notifications.py` |
| 8 | Only DCIT graduates subscribe/apply | `TestAC8Eligibility` | `test_apply_privacy.py` |
| 9 | Apply captures cover letter + resume, starts `submitted` | `TestAC9OnPlatformApply` | |
| 10 | Only legal lifecycle transitions | `TestAC10Lifecycle` | `test_states.py`, `test_models.py`, `test_transitions.py` |
| 11 | One consistent status | `TestAC11ConsistentStatus` | `test_models.py`, `test_ui_graduate_applications.py` |
| 12 | Only listing employer advances lifecycle | `TestAC12OnlyListingEmployerTransitions` | `test_transitions.py`, `test_ui_employer.py` |
| 13 | External apply not recorded in-app | `TestAC13ExternalApply` | `test_apply_privacy.py` |
| 14 | Passwords hashed; never returned | `TestAC14Passwords`, `TestUnauthorizedResponses` | `test_unit.py`, `test_integration.py` |
| 15 | Employers can't see other listings' applicants | `TestAC15EmployerDataIsolation` | `test_apply_privacy.py`, `test_transitions.py` |
| 16 | Admin export of applicant packages | `TestAC16AdminExport` | |

## Defect fixes, credited

Fixed by teammates and **verified** by the acceptance tests:

| Defect in starter | Fixed in |
|---|---|
| Lifecycle was a status string + four boolean flags | #1 (State classes), #2 (flags removed, `perform()`, `StatusChange`) |
| Graduate view read flag-derived status | #2 |
| No DCIT eligibility check on subscribe/apply | #2 |
| External-link listings created an application row | #2 |
| Any employer could read any listing's applicants (IDOR) | #2 |
| Listings published immediately, skipping admin review | #3 |
| Pending and expired listings visible to graduates | #3 (`is_open`) |
| Publishing did not notify subscribers | #3 |
| Illegal jumps, admin/any employer could transition | #5 |
| No audit trail or applicant notice on transition | #5 (`StatusChange` + `Notification`) |
| Global 401 handler served HTML with **200 OK**, so a failed API login looked successful | P4 (`app/main.py`) |

### Sprint 2 xfails: all fixed in #9

These were marked `xfail(strict=True)` in `tests/test_acceptance.py`. #9 fixed
the code and removed the markers; all 7 tests now pass.

| Defect | AC | Fix in #9 | Test(s) |
|---|---|---|---|
| `board.py` subscribe/apply raised HTTP 400 instead of the service `status_code` (non-DCIT got 400 not 403; duplicate got 400 not 409) | 1, 8, 9 | `board.py` passes the service `status_code` through | `test_non_graduates_cannot_apply_or_subscribe`, `test_non_dcit_graduate_cannot_subscribe`, `test_non_dcit_graduate_cannot_apply`, `test_duplicate_application_rejected` |
| Empty cover letter accepted | 9 | `apply()` returns 400 `"cover letter is required"` | `test_cover_letter_required` |
| Non-ISO deadline accepted; listing then never visible | 5, 6 | `submit_listing()` validates the ISO date | `test_rejects_bad_deadline` |
| `notify_subscribers` notified about pending listings | 4, 7 | returns 409 unless the listing is published | `test_cannot_notify_about_unpublished_listing` |

### Found in Sprint 3

| Defect | AC | Status |
|---|---|---|
| `allowed_actions` offered `mark_reviewed`/`shortlist` for submitted/reviewed applications on a closed listing, but the transition was then refused with 409 | 11 | Fixed in #12; the rule was duplicated in 4 places, centralised in #18 (open) |

## Open defects

None in the automated suite (0 failures, 0 xfails).

## Other notes

- `GET /api/users` (FastStart base) still lists every user's email without login.
- `my_applications` adds `display_status = "closed"` for submitted/reviewed
  applications on closed listings; shortlisted ones keep their status so a
  final hire/reject can still be made. A deliberate team choice, but it is a
  second label beside `status` (AC11); worth defending in the demo.
- UAT against the deployed app is tracked separately (pending the live URL).
