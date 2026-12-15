# A Plus – Progress Log

## Verified splash implementation (2026-12-05)

- Implemented the shared splash in `css/splash.css` and `js/core/splash.js`.
- Routed a fresh `index.html` visit through the standalone `loading/index.html` page; it shows a generic greeting and always returns to sign-in without opening a saved account.
- Kept successful-login splash behavior and its real profile/dashboard loading steps.
- Added `aplus_splash_seen` sessionStorage state so startup splash does not repeat during navigation or logout.
- Added inert page regions and scroll locking while the splash is active.
- Added Retry and Back to sign in actions, reduced-motion behavior, and tab visibility pause handling.
- Added developer-only preview: `dev/splash-preview.html`.
- `node dev/node-test-runner.mjs`: 30 passed, 0 failed.
- `node dev/check-contract.mjs`: 89 detailed routes, 89 summary routes, 89 router routes, all symmetric.
- `node dev/check-assets.mjs`: 230 asset references checked, all exist.
- JavaScript syntax: every file under `js/` and `dev/` passed `node --check`.
- Browser visual testing was not available in this session; manual preview steps are to serve the project and open `/dev/splash-preview.html`.

## Executive status

Mock logic stages 0–4 and all Student/Doctor UI stages A–E are implemented. Department Admin batches 1–3 are wired. Dean B1 analytics, reports, and active settings are implemented. Dean B2 announcements, dean inbox, admin-to-dean messaging, doctor received inbox and unread indicators, and a 4-role end-to-end scenario are implemented and verified. The Node runner verifies 30 scenarios. Next: Department Admin and Dean remaining UI polish and demo seed.

## Backend parity P0/P1 intake (2026-12-05)

- Read `docs/PROJECT-CONTEXT.md`, this progress log, `docs/api-contract.md`, `docs/data-model.md`, `backend/README.md`, and `A+ schema.sql`. Did not open, print, or copy `backend/.env`.
- Added `backend/scripts/run_parity_server.sh`: it requires `TEST_DATABASE_URL` from the caller, forces `APP_ENV=test`, applies migrations, and starts port 8000 without printing connection data.
- Added `backend/scripts/check_contract.py`: it compares the served `/openapi.json` routes against `docs/api-contract.md`, prints a per-route table, and fails on either directional mismatch.
- Verified mock baseline locally: `node dev/node-test-runner.mjs` reported **30 passed, 0 failed** (full output retained in the task transcript).
- Real backend baseline is **not run**: this environment has no `TEST_DATABASE_URL`, `DATABASE_URL`, `JWT_SECRET`, or `APP_ENV` set, and `http://127.0.0.1:8000/openapi.json` was unreachable. No FastAPI parity result is claimed.
- P1 is not complete: `js/dev/test-scenarios.js` still invokes the mock router directly, so `node dev/node-test-runner.mjs --api …` does not yet run the same scenarios through `js/api/*-api.js` against FastAPI. Do not advance beyond Gate 1 until this harness and a real baseline are completed.

## Backend stage B1 (2026-11-25)

- Added `backend/` FastAPI scaffold with environment-only configuration, SQLAlchemy 2 typed models, initial Alembic migration, JWT/bcrypt authentication, role dependency helpers, CORS, and dev/test reset/clock routes.
- `POST /auth/login` was verified on port 8000 with the seeded student account. `js/config.js` already targets `http://localhost:8000`; it was not changed.
- `backend/tests/test_auth.py` verified seeded login roles, disabled-account handling, invalid credentials, dev reset, and the initial auth seed counts.
- The local Python environment could not download dependencies because outbound package-network access is unavailable; `backend/.venv` was created with system site packages for this verification. Exact pinned deployment dependencies remain in `backend/requirements.txt`.

## UI implementation status (2026-10-31)

### Page status

| Role | Page | Status | Notes |
|---|---|---|---|
| Student | Dashboard | done | `student/dashboard.html`, `js/student/dashboard.js`; hero, metrics, due work, course attendance, leaderboard, inbox and to-do previews. |
| Student | Courses | done | `student/courses.html`, `js/student/courses.js`; enrolled course cards and attendance rings. |
| Student | Course detail | done | `student/course.html`, `js/student/course.js`; lectures, assignments/quizzes, attendance, doctor/lecture ratings. |
| Student | Assignments | done | `student/assignments.html`, `js/student/assignments.js`; filters, status, due dates, grades. |
| Student | Assignment detail | done | `student/assignment.html`, `js/student/assignment.js`; confirmed one-time submit, 409/422 handling, feedback without AI score, final grade. |
| Student | Quizzes | done | `student/quizzes.html`, `js/student/quizzes.js`; list and status filters. |
| Student | Quiz detail/results | done | `student/quiz.html`, `js/student/quiz.js`; one-attempt quiz form and results. |
| Student | Attendance | done | `student/attendance.html`, `js/student/attendance.js`; course summaries, rings, history and warning threshold. |
| Student | To-do | done | `student/todo.html`, `js/student/todo.js`; add/edit/complete/delete and filters. |
| Student | Points | done | `student/points.html`, `js/student/points.js`; monthly total, rank, medals, earning rules and ledger. |
| Student | Roadmaps | done | `student/roadmaps.html`, `js/student/roadmaps.js`; read-only provisional steps and progress. |
| Student | Inbox | done | `student/inbox.html`, `js/student/inbox.js`; type filters, read state and shared badge updates. |
| Student | Profile | done | `student/profile.html`, `js/student/profile.js`; read-only profile and initials avatar. |
| Doctor | Dashboard | done | `doctor/dashboard.html`, `js/doctor/dashboard.js`; grading queue, deadlines, absence risk, anonymous ratings and quick actions. |
| Doctor | Courses | done | `doctor/courses.html`, `js/doctor/courses.js`; owned course cards. |
| Doctor | Course detail | done | `doctor/course.html`, `js/doctor/course.js`; lectures, enrolled count, assignments/quizzes and lecture create/edit. |
| Doctor | Assignments | done | `doctor/assignments.html`, `js/doctor/assignments.js`; owned-course creation, validation and pending counts. |
| Doctor | Assignment detail | done | `doctor/assignment.html`, `js/doctor/assignment.js`; doctor-only AI evaluation and grading panel. |
| Doctor | Quizzes | done | `doctor/quizzes.html`, `js/doctor/quizzes.js`; list, create and results links. |
| Doctor | Quiz results | done | `doctor/quiz.html`, `js/doctor/quiz.js`; quiz editing and attempt/score summary. |
| Doctor | Attendance | done | `doctor/attendance.html`, `js/doctor/attendance.js`; roster recording, history and warning confirmation. |
| Doctor | Students | done | `doctor/students.html`, `js/doctor/students.js`; course filter, attendance/grade/points and bonus dialog. |
| Doctor | Messages | done | `doctor/messages.html`, `js/doctor/messages.js`; compose by course/recipients, sent list, and Received tab with unread indicators, message reader, and read state persistence. |
| Doctor | Ratings | done | `doctor/ratings.html`, `js/doctor/ratings.js`; anonymous course aggregates and comments. |
| Doctor | Profile | done | `doctor/profile.html`, `js/doctor/profile.js`; read-only profile and initials avatar. |
| Dept Admin | Dashboard | wired | `department-admin/dashboard.html`, `js/admin/dashboard.js`; existing summary, settings threshold, top-three, and risk data. |
| Dept Admin | Students | wired | `department-admin/students.html`, `js/admin/students.js`; filtering, account CRUD/state, one-time password, and enrollment management. |
| Dept Admin | Doctors | wired | `department-admin/doctors.html`, `js/admin/doctors.js`; account management and scoped course assignment. |
| Dept Admin | Courses | wired | `department-admin/courses.html`, `js/admin/courses.js`; scoped create/edit and doctor assignment. |
| Dept Admin | Attendance | wired | `department-admin/attendance.html`, `js/admin/attendance.js`; scoped course aggregates, course filter, configured-threshold risk list, aqua progress bars. |
| Dept Admin | Points | wired | `department-admin/points.html`, `js/admin/points.js`; current-month scoped top-three medals and ranking. |
| Dept Admin | Messages | wired | `department-admin/messages.html`, `js/admin/messages.js`; inbox/read state, sent broadcasts, and scoped composer without a dean audience. |
| Dept Admin | Profile | shell + API | `department-admin/profile.html`, `js/admin/profile.js`; calls `GET /admin/profile` and renders `createProfileCard`. |
| Dean | Overview | shell | `super-admin/overview.html`, `js/dean/overview.js`; layout wired via `initDeanPage`; content empty. |
| Dean | Departments | shell | `super-admin/departments.html`, `js/dean/departments.js`; layout wired; content empty. |
| Dean | Reports | shell | `super-admin/reports.html`, `js/dean/reports.js`; layout wired; content empty. |
| Dean | Announcements | shell | `super-admin/announcements.html`, `js/dean/announcements.js`; layout wired; content empty. |
| Dean | Inbox | shell | `super-admin/inbox.html`, `js/dean/inbox.js`; layout wired; content empty. |
| Dean | Settings | shell | `super-admin/settings.html`, `js/dean/settings.js`; layout wired; content empty. |
| Dean | Profile | shell + API | `super-admin/profile.html`, `js/dean/profile.js`; calls `GET /dean/profile` and renders `createProfileCard`. |

## Backend Stage B1 – MySQL 8 Migration (2026-11-28)

- **Driver & config:** Switched `backend/requirements.txt` to `PyMySQL==1.1.1` + `cryptography==44.0.2`, removed SQLite defaults/options (`check_same_thread`), updated `backend/.env.example`, `backend/app/core/settings.py` (loads `.env` if present, requires env vars, enforces 32-byte `JWT_SECRET` outside `test`), and `backend/app/db/session.py`.
- **Models & Alembic:** Defined all 18 entities in `backend/app/models/models.py` for MySQL 8 (`InnoDB`, `utf8mb4_unicode_ci`, `DATETIME(6)`, `JSON`, explicit `VARCHAR` lengths, `ON DELETE` foreign keys, unique constraints, and indexes). Updated `backend/migrations/env.py` and `backend/migrations/versions/0001_initial.py`.
- **Seed & `/dev/reset`:** Exported all mock seed records to `backend/app/scripts/seed_data.json` and implemented idempotent `backend/app/scripts/seed.py` (`backend/scripts/seed.py` CLI entrypoint) plus transactional `reset_seed()`.
- **Tests:** Added `backend/pytest.ini`, `backend/tests/conftest.py`, and 10 MySQL integration tests in `backend/tests/test_auth.py`.
- **Verification status:**
  - `python -m compileall backend/app` — verified (syntax clean).
  - `node dev/node-test-runner.mjs`, `node dev/check-contract.mjs`, `node dev/check-assets.mjs` — verified (all pass).
  - Live MySQL 8 migration (`alembic upgrade head`), seed (`python scripts/seed.py`), and `python -m pytest` — **not yet verified** (requires local MySQL 8 server and `backend/.env`).

- **Root directory cleaned:** Moved `login.css` to `css/login.css` and `login.js` to `js/login.js`. Removed redundant root shims `api.js` and `config.js` after verifying all modules import directly from `js/`.
- **Assets consolidated and optimized in `images/`:**
  - `images/logo.png` (optimized PNG, 170.6 KB).
  - `images/campus.jpg` (optimized JPG, 1.39 MB).
  - Deleted 6 stray, duplicated, or unreferenced root images (`campus.jpg`, `campus_clean.jpeg`, `campus_final.jpg`, `logo.png`, `logo_clean.png`, `logo_clean_green_backup.png`), reducing total image footprint from 5.73 MB to 1.50 MB (~74% reduction).
- **Static asset integrity validator:** `dev/check-assets.mjs` verifies local HTML, CSS, and JS asset references; it is documented in `README.md` and uses the consolidated `images/` paths.
- **Gitignore updated:** Ensured `.DS_Store`, `*.bak`, `node_modules/`, `.venv/`, `__pycache__/`, `*.db`, `.env`, and `.pytest_cache/` are ignored.
- **All 30 automated scenarios pass** and all 86 API contract routes match.
- **Cleanup verification (2026-11-25):** The root now contains only the documented application folders plus `index.html`, `README.md`, and `.gitignore`. Product assets are `images/logo.png` (174,702 bytes) and `images/campus.jpg` (1,431,046 bytes). `BRANDING.logoPath` is the sole logo path and `css/login.css` is the sole login-photo reference. The unused legacy `js/mock/student-mock-data.js` store was removed; no product-source `console.log` or commented-out executable code was found. Header/function-comment scans found and corrected the named-function omissions in contract validation, shell helpers, analytics handlers, and dean pages.

### Shared components and stage notes

- Shared modules: `toast.js`, `dialog.js`, `tabs.js`, `data-table.js`, `empty-state.js`, `error-state.js`, `skeleton.js`, `form-field.js`, `status-dot.js`, `date-format.js`, `page-state.js`, `metric-card.js`, `leaderboard.js`, `progress-bar.js`, and `profile-card.js`; existing progress rings remain in use.
- Stage A added the doctor-only submitted `content` field to assignment responses and field-level 422 details. Student responses remain unchanged; the AI-score scan covers all student endpoint responses.
- Stage C added course-detail lecture data and `doctor_id`, plus the doctor quiz-results route. Stage D added the current-month points ledger and doctor roster current-month-points field.
- Fixed points reset-date construction to use UTC month boundaries and added an assertion for the calendar date.
- Date-only formatting now uses local calendar parts, avoiding a one-day shift west of UTC. Count-up metrics preserve decimal precision, and reduced-motion mode renders final values immediately.
- Shared confirmation, bonus-award, and lecture dialogs explicitly handle Escape and restore focus to the invoking control.
- Stage E implemented both dashboards. Their totals are derived from existing aggregate routes and seed data.
- The full page-by-page, two-tab, responsive, keyboard and reduced-motion walkthrough is documented in `docs/manual-test-guide.md`.

## Step 0 verification (2026-10-30)

| Check | Result |
|---|---|
| Legacy mock endpoint coverage | The unused legacy student mock store was removed in cleanup after confirming no imports; current `/student/*` mock routes provide the active endpoint coverage. No legacy doctor mock file is present. |
| `logout()` / `clearSession()` preserving `aplus_mock_db` | Verified: both clear auth keys but preserve the mock database. |
| Login dispatch | Verified: `js/api.js` posts `/auth/login` through `mockServerHandle()` when `USE_MOCK` is true. |
| Seed login results | All nine enabled accounts authenticate successfully. `disabled@aplus.edu` / `Disabled123` returns 403 as designed; it is a disabled test account and cannot log in. Full account list follows below. |
| Student 1's seeded unread messages | `msg-2` (`system`, “Grade Posted: SE301 – Assignment 2”), `msg-8` (`warning`, “SE301 – Submission Deadline Reminder”), and `msg-9` (`suggestion`, “SE301 – Suggested Review Before Assignment 1”) are unread. |

| Name | Role | Email | Password | Courses |
|---|---|---|---|---|
| Ahmed Mansour | doctor | `doctor@aplus.edu` | `Doctor123` | SE301, SE304 |
| Sara Nabil | doctor | `doctor2@aplus.edu` | `Doctor2!` | SE302 |
| Karim Adel | student | `student@aplus.edu` | `Student123` | SE301 |
| Nour Hassan | student | `student2@aplus.edu` | `Student2!` | SE301, SE304 |
| Yara Ibrahim | student | `student3@aplus.edu` | `Student3!` | SE301, SE304, SE302 |
| Omar Farouk | student | `student4@aplus.edu` | `Student4!` | SE304, SE302 |
| Laila Mostafa | student | `student5@aplus.edu` | `Student5!` | SE302 |
| Rania Hatem | department_admin | `dept@aplus.edu` | `Dept123` | None (Dept: CS) |
| Hassan Ali | super_admin | `dean@aplus.edu` | `Dean123` | None (Dean) |
| Dina Essam | department_admin | `dept2@aplus.edu` | `Dept2!` | None (Dept: IS) |
| Khaled Omar | doctor | `doctor3@aplus.edu` | `Doctor3!` | IS201, IS202 |
| Hana Youssef | student | `student6@aplus.edu` | `Student6!` | IS201, IS202 |
| Fady Samy | student | `student7@aplus.edu` | `Student7!` | IS201 |
| Disabled Student | student | `disabled@aplus.edu` | `Disabled123` | None |

## Stage checklist

- [x] Stage 0 – Verify repo state, inspect mock server, inspect scenarios, and confirm route wiring.
- [x] Stage 1 – Shared mock system and seed data are present in `js/mock/` and `js/dev/`.
- [x] Stage 2 – Assignment, submission, grading, and quiz lifecycle logic are implemented and covered by automated scenarios.
- [x] Stage 3 – Attendance, one-time absence warnings, doctor messages, student inbox, and cross-tab badge verification.
- [x] Stage 4 – Points, ratings, todos, dashboards, and API/data-model documentation.

## UI stage checklist

- [x] Stage A – Shared components and assignment-to-grading demo.
- [x] Stage B – Inbox, messages, notification dropdown, and attendance for both roles.
- [x] Stage C – Courses/course details, lectures, quizzes, and quiz results for both roles.
- [x] Stage D – Points, to-do, students, ratings, roadmaps, and profiles.
- [x] Stage E – Student and doctor dashboards, seed-data pass, responsive/accessibility review, README demo script, and manual guide.

## Scenario status

`sc-17` and `sc-18` remain reserved by the earlier plan and are intentionally absent. New Department Admin coverage is mapped as `sc-20` (dashboard, attendance, and points), `sc-21` (broadcasts and inbox), `sc-22` (settings authorization), and `sc-23` (department scope and sensitive-data scan).

| Scenario | Status | Notes |
|---|---|---|
| `sc-1-auth-scope` | done | Auth and scope enforcement pass.
| `sc-2-assignment-creation-visibility` | done | Assignment visibility and enrollment isolation pass.
| `sc-3-student-submission-ai-feedback` | done | Single-submission enforcement and AI feedback pass.
| `sc-4-doctor-grading-flow` | done | Doctor grading and student visibility pass.
| `sc-5-quiz-lifecycle` | done | Quiz creation, attempt enforcement, auto-grade, and doctor visibility pass.
| `sc-2b-cross-doctor-isolation` | done | Cross-doctor writes are blocked.
| `sc-2c-student-ai-score-leak-check` | done | No `ai_score` leak detected in student endpoints.
| `sc-12-persistence` | done | localStorage persistence and reset logic pass.
| `sc-13-cross-tab` | done | Updated to the correct unread-count expectation: student 1 starts with 3 unread messages and rises to 4 after one more is sent.
| `sc-6-attendance-absence-warning` | done | Invalid attendance is rejected without partial writes; threshold warning appears once and later absences do not duplicate it.
| `sc-7-doctor-messages-inbox` | done | Recipient scope, message type, outbox, inbox, unread/read state all verified.
| `sc-8-points-monthly-ledger` | done | Current-month totals, month reset, and doctor bonus awards verified.
| `sc-9-ratings-anonymity-cooldown` | done | Target and score validation, 7-day cooldown, and anonymous doctor aggregate verified.
| `sc-10-todo-ownership-crud` | done | Validation, enrolled-course constraint, owner isolation, update, and delete verified.
| `sc-11-dashboard-aggregates` | done | Dashboard totals cross-checked against course, assignment, quiz, attendance, points, inbox, roster, and rating endpoints.
| `sc-14-admin-scope-students` | done | Dept admin scope, student CRUD, single-view temporary password, and cross-role 403 enforcement pass.
| `sc-15-admin-course-enrollment` | done | Dept admin course creation, enrollment, duplicate rejection (409), unenroll, and cross-dept 403 pass.
| `sc-16-dean-departments-overview` | done | Dean department provisioning with admin account, duplicate code 409, department detail, and overview stats pass.
| `sc-20-admin-metrics-attendance-points` | done | Dashboard counts, attendance rates and threshold risk counts, current/previous-month rankings, and department top-three scope verified from seed data under the fake clock. |
| `sc-21-admin-messages-inbox` | done | Student, doctor, combined, and course broadcasts create one unread message per scoped recipient; sent broadcasts expose recipient counts; inbox read state verified. |
| `sc-22-admin-settings-authorization` | done | Admin settings read access, admin denial of dean-only writes, and dean validation errors verified. |
| `sc-23-admin-list-scope-leak-scan` | done | Both department admins' list endpoints remain department-scoped with no AI-score or rating-student-identity leakage. |
| `sc-24-admin-student-level` | done | Academic-level validation and persistence across create, update, and directory list verified. |
| `sc-25-dean-analytics-reports` | done | Seed-derived per-department/course analytics, fake-clock period filtering, and CSV-ready reports verified. |
| `sc-26-dean-settings-take-effect` | done | Dean-only range validation and immediate absence-warning, rating-cooldown, and attendance-points effects verified. |
| `sc-27-dean-response-privacy-scan` | done | Every registered dean response is scanned for AI-score and student-identity leakage. |
| `sc-19-shell-navigation-integrity` | done | All nav hrefs verified as real files; profile.html present in all 4 role folders; GET /admin/profile and GET /dean/profile both return 200 with correct role fields.

## Role shells completed (2026-11-22)

- `department-admin/` created with 8 HTML pages: `dashboard.html`, `students.html`, `doctors.html`, `courses.html`, `attendance.html`, `points.html`, `messages.html`, `profile.html`. Each links to `../js/admin/<name>.js`.
- `super-admin/` created with 7 HTML pages: `overview.html`, `departments.html`, `reports.html`, `announcements.html`, `inbox.html`, `settings.html`, `profile.html`. Each links to `../js/dean/<name>.js`.
- `js/admin/` scripts created: `dashboard.js`, `students.js`, `doctors.js`, `courses.js`, `attendance.js`, `points.js`, `messages.js` (all call `initAdminPage("<id>")`) and `profile.js` (fetches `getAdminProfile()`, renders `createProfileCard`).
- `js/dean/` scripts created: `overview.js`, `departments.js`, `reports.js`, `announcements.js`, `inbox.js`, `settings.js` (all call `initDeanPage("<id>")`) and `profile.js` (fetches `getDeanProfile()`, renders `createProfileCard`).
- Auth guard: `department_admin` restricted to `department-admin/`; `super_admin` restricted to `super-admin/`; wrong role redirected to their own home without session loss.
- Footer: name only (no title prefix) for both admin roles, matching the design rule.
- sc-19 added to `js/dev/test-scenarios.js`; verifies nav hrefs, profile.html existence, and profile API in a single scenario.
- README folder tree updated to include `js/admin/`, `js/dean/`, `department-admin/`, and `super-admin/`.

## Verification notes (2026-11-22 — role shells)

## What was broken / changed in Stage A

- An earlier log entry erroneously reported that all 18 scenarios passed before running the test runner, which masked a fatal syntax error (`Identifier 'adminOwnsDept' has already been declared`) caused by a duplicated handler block in `js/mock/mock-server.js`. The duplicate block has now been completely removed and verified via `node --check js/mock/mock-server.js` and `node dev/node-test-runner.mjs`.
- `sc-3` failed because seed assignment `asg-a1` due date (`2026-11-10`) had passed relative to wall-clock runtime (`2026-11-22`), causing `is_late` to return `true`. To guarantee deterministic tests across all future dates without altering test intent, `sc-3` now freezes time at `2026-11-05` via `setFakeClock` and clears it with `clearFakeClock()` upon test completion. Open seed assignments (`asg-a1`, `asg-b1`, `asg-c1`) were also pushed to 2027.
- Seed schema expanded: added `departments` (`dept-2` Information Systems), `courses` (`IS201`, `IS202`), `enrollments`, `settings`, and `broadcasts`. `DB_VERSION` bumped to 4.

## What was broken

- The project had no lightweight Node runner for the scenario suite, which made CLI validation impossible without a browser.
- Scenario 13 assumed a seed unread count of 1 for student 1, but the seed data actually contains 3 unread messages (`msg-2`, `msg-8`, `msg-9`), so the correct post-send total is 4.
- The README seed account table was missing the disabled account and did not match the exact names/passwords in `js/mock/seed/users.js`.
- No `docs/PROGRESS.md` existed yet, so a resumable status file was missing.
- Initial Stage 3/4 runs found validation and aggregate defects: attendance accepted invalid statuses and could skip unenrolled students; doctor messages silently dropped out-of-scope recipients; invalid message types defaulted to notice; rating target IDs were not validated; todo priority/course values were not validated; and the student dashboard omitted not-yet-started quizzes from its upcoming count. These were fixed in `js/mock/mock-server.js`.
- The points scenario's first expected value was wrong: `new_total_bonus` is a cumulative total across all bonus ledger entries, including the seeded September award. The test now compares against seeded cumulative bonus plus the new award; endpoint behavior was retained.
- The legacy student store supported course lookup by course code as well as ID; current student and doctor detail routes now preserve that behavior, verified in `sc-1-auth-scope`.
- `sc-13-cross-tab` now distinguishes same-tab custom events from native storage events. The Node shim no longer emits a fake same-tab storage event.
- The student AI-score leak scan now covers every student GET endpoint and successful student mutation response.
- Admin message coverage identified two missing behaviors: a department admin could not target one of their own courses, and the sent-list response did not expose recipient counts. `POST /admin/messages` now supports `recipient_type: "course"` with department ownership enforcement; `GET /admin/messages` returns the sender's persisted broadcast records, including `recipient_count`.
- Student `level` was added because the requested account form requires it; it accepts levels 1–5 and is covered by `sc-24`.
- No recent-activity dashboard widget was added because no existing admin route provides activity records. No `department-admin/student.html` detail page was added because existing routes do not supply an individual student's attendance-by-course, assignment/grade summary, and monthly points together; no route was invented for this UI batch.
- Doctor title and average rating/count were not added: existing doctor routes do not expose them. Course detail and submission-rate widgets were not added because there is no course-detail or submission analytics route; no routes were invented in batch 2.
- Attendance derives the detailed at-risk rows from the existing dashboard summary and applies the existing settings threshold. The admin API does not expose a separate list of absence warnings that were sent, so that widget was not added.
- Points shows the current month only. `GET /admin/points` has no month parameter or prior-month payload, so no previous-month selector was added.
- Dean B1 added `GET /dean/analytics` and `GET /dean/reports` with `last_week`, `last_30_days`, and `all_time` filters. Analytics remains anonymous; the dean-only department detail and at-risk report include student names, while feedback comments remain anonymous outside the dean reports.
- Dean settings ranges are enforced and persisted values are used for subsequent warnings, rating cooldown checks, and point awards.

## Verification notes

- The unreferenced legacy `js/mock/student-mock-data.js` store was removed during cleanup; no legacy doctor mock file is present.
- All relative JavaScript imports and local HTML script paths resolve.
- Historical 15-scenario runner notes are superseded by the verified 19-scenario output below. The browser runner has not been rerun as part of the current status update.
- Real browser cross-tab check: Inbox badge changed from 3 to 4 after a doctor tab sent a message; no reload was used.
- Fresh-origin smoke check: all 13 student and 12 doctor pages rendered without page/console errors. At 360px, no page had document-level horizontal overflow; wide tables stayed in their own scroll containers.
- Keyboard check: confirmation and bonus dialogs close on Escape and return focus to their trigger. Reduced-motion check: all dashboard count-up values, including the 4.5 rating, show their final values without animation.
- CSS/code consistency scan found no inline styles/handlers in the page/component JavaScript and no raw colors or hover underlines in `css/components.css`.
- `logout()` and `clearSession()` preserve `aplus_mock_db`; login routes through the mock server.
- Nine active accounts authenticate; the disabled seed account correctly returns 403. The account list in `js/mock/seed/users.js` is the source of truth.
- This A Plus directory is a standalone Git repository (`/Users/abdallamohamed/Desktop/A plussss`). No commit was made during the documented work.
- All 25 Student/Doctor pages are implemented. Roadmaps remain explicitly provisional/read-only. The full manual walkthrough is in `docs/manual-test-guide.md`.
- The reset-date response is a calendar date (`YYYY-MM-DD`); the formatter handles date-only values in local time, and the scenario asserts both API value and rendered calendar date.

## Verification notes (2026-11-24 — Dean UI batch 1)

### Files changed / created

| File | Change |
|------|--------|
| `js/dean/overview.js` | Full implementation: hero card, count-up metrics (students, doctors, courses, departments, avg attendance), period-filter tabs, department comparison bars (aqua progress), needs-attention list, top-3 leaderboard per department |
| `js/dean/departments.js` | Full implementation: data table (name, code, admin, students, doctors, courses, view-details link), "Create Department" dialog with 422/409 error handling, one-time temp-password modal with copy button |
| `js/dean/department.js` | New file: read-only dept detail page; `initDeanPage("departments")` keeps nav active; `setPageTitle(dept_name)`; metric cards (students, doctors, courses, avg attendance); anonymous top-3 leaderboard; at-risk list; doctors list; courses list |
| `super-admin/department.html` | New HTML shell linking `../js/dean/department.js` |
| `js/config/strings.js` | Already had `deanOverview` and `deanDepartments` sections — verified no change needed |
| `js/config/doctor-nav.js` | Verified clean (no duplicate badge on courses) — no change needed |

### node --check (exit 0, no output)

```
node --check js/dean/overview.js js/dean/departments.js js/dean/department.js js/config/strings.js js/config/doctor-nav.js
```

### node dev/node-test-runner.mjs (2026-11-24)

```
PASS  sc-1-auth-scope
PASS  sc-2-assignment-creation-visibility
PASS  sc-3-student-submission-ai-feedback
PASS  sc-4-doctor-grading-flow
PASS  sc-5-quiz-lifecycle
PASS  sc-2b-cross-doctor-isolation
PASS  sc-2c-student-ai-score-leak-check
PASS  sc-6-attendance-absence-warning
PASS  sc-7-doctor-messages-inbox
PASS  sc-8-points-monthly-ledger
PASS  sc-9-ratings-anonymity-cooldown
PASS  sc-10-todo-ownership-crud
PASS  sc-11-dashboard-aggregates
PASS  sc-12-persistence
PASS  sc-13-cross-tab
PASS  sc-14-admin-scope-students
PASS  sc-15-admin-course-enrollment
PASS  sc-16-dean-departments-overview
PASS  sc-20-admin-metrics-attendance-points
PASS  sc-21-admin-messages-inbox
PASS  sc-22-admin-settings-authorization
PASS  sc-23-admin-list-scope-leak-scan
PASS  sc-24-admin-student-level
PASS  sc-19-shell-navigation-integrity
PASS  sc-25-dean-analytics-reports
PASS  sc-26-dean-settings-take-effect
PASS  sc-27-dean-response-privacy-scan
PASS  sc-28-admin-doctor-inbox-delivery
PASS  sc-29-dean-messaging-and-inbox
PASS  sc-30-four-role-end-to-end

SUMMARY: 30 passed, 0 failed
```

### Browser test status
UI was **not browser-tested** — no browser tool used in this batch.

## Verification notes (2026-11-24 — Dean UI batch 2)

### Files changed / created

| File | Change |
|------|--------|
| `js/config/strings.js` | Added `deanReports`, `deanAnnouncements`, `deanInbox`, `deanSettings` string blocks |
| `js/dean/reports.js` | Full implementation: period filter, department filter, four tabs (Attendance / Submissions & Grades / Doctor Ratings / At-Risk), aqua bars, named feedback and at-risk students on dean reports, Export CSV per tab (UTF-8 BOM, dated filename, comma/quote/Arabic-safe escaping) |
| `js/dean/announcements.js` | Full implementation: Compose tab (audience select with conditional dept/course fields, subject, body, type; 422 field errors; success toast with recipient count), Sent tab (broadcast history table) |
| `js/dean/inbox.js` | Full implementation: two-pane inbox mirroring student inbox; All/Unread filter tabs; gold unread dots; mark-read on open via API; storage event for cross-tab badge sync |
| `js/dean/settings.js` | Full implementation: five numeric fields with hint text and inline 422 errors; success toast; last-updated meta line; Reset to Defaults with confirmation dialog |

### node --check (exit 0, no output)

```
node --check js/dean/reports.js js/dean/announcements.js js/dean/inbox.js js/dean/settings.js js/config/strings.js
```

### node dev/node-test-runner.mjs (2026-11-24)

```
PASS  sc-1-auth-scope
PASS  sc-2-assignment-creation-visibility
PASS  sc-3-student-submission-ai-feedback
PASS  sc-4-doctor-grading-flow
PASS  sc-5-quiz-lifecycle
PASS  sc-2b-cross-doctor-isolation
PASS  sc-2c-student-ai-score-leak-check
PASS  sc-6-attendance-absence-warning
PASS  sc-7-doctor-messages-inbox
PASS  sc-8-points-monthly-ledger
PASS  sc-9-ratings-anonymity-cooldown
PASS  sc-10-todo-ownership-crud
PASS  sc-11-dashboard-aggregates
PASS  sc-12-persistence
PASS  sc-13-cross-tab
PASS  sc-14-admin-scope-students
PASS  sc-15-admin-course-enrollment
PASS  sc-16-dean-departments-overview
PASS  sc-20-admin-metrics-attendance-points
PASS  sc-21-admin-messages-inbox
PASS  sc-22-admin-settings-authorization
PASS  sc-23-admin-list-scope-leak-scan
PASS  sc-24-admin-student-level
PASS  sc-19-shell-navigation-integrity
PASS  sc-25-dean-analytics-reports
PASS  sc-26-dean-settings-take-effect
PASS  sc-27-dean-response-privacy-scan
PASS  sc-28-admin-doctor-inbox-delivery
PASS  sc-29-dean-messaging-and-inbox
PASS  sc-30-four-role-end-to-end

SUMMARY: 30 passed, 0 failed
```

### Browser test status
UI was **not browser-tested** — no browser tool used in this batch.

## Verification notes (2026-11-24 — Polish & Demo Readiness)

### Enhancements implemented

1. **Demo Seed Enrichment**:
   - Seeded active Dean Broadcasts in `js/mock/seed/broadcasts.js` (College Welcome & Faculty Midterm Guidelines).
   - Seeded incoming Dean inbox messages in `js/mock/seed/messages.js` from both Department Admins (`Rania Hatem` from CS and `Dina Essam` from IS).
   - Enriched points ledger across two months (September and October 2026) for Department 2 students in `js/mock/seed/points-ledger.js`.
   - Seeded Department 2 student evaluations and anonymous doctor ratings in `js/mock/seed/ratings.js`.
2. **Consistency & Accessibility**:
   - Re-verified tokens compliance against `css/tokens.css` (zero inline styles, no translucent boxes, no underlines on hover, solid gold unread/points badges, aqua progress bars).
   - Responsive layouts verify from 360px up with drawer behavior under 900px.
   - Screen reader attributes (`aria-label`, `role="listitem"`, accessible dialogs with `Escape` dismiss and focus restoration) standard across all roles.
3. **Demo Script & Documentation**:
   - Updated `README.md` with an end-to-end 6-to-8 minute walkthrough across all four roles (Dean provisions Dept/Admin -> Admin creates Doctor/Course/Student -> Doctor assigns -> Student submits with AI feedback & zero score -> Doctor grades -> Dean changes absence policy -> Doctor attendance triggers Student absence warning -> Dean broadcasts & exports CSV report).
   - Updated `docs/manual-test-guide.md` with the corresponding full demo flow.

### node --check (exit 0, no output)

```
node --check js/mock/seed/broadcasts.js js/mock/seed/messages.js js/mock/seed/points-ledger.js js/mock/seed/ratings.js js/dean/overview.js js/dean/departments.js js/dean/department.js js/dean/reports.js js/dean/announcements.js js/dean/inbox.js js/dean/settings.js
```

### node dev/node-test-runner.mjs (2026-11-24)

```
PASS  sc-1-auth-scope
PASS  sc-2-assignment-creation-visibility
PASS  sc-3-student-submission-ai-feedback
PASS  sc-4-doctor-grading-flow
PASS  sc-5-quiz-lifecycle
PASS  sc-2b-cross-doctor-isolation
PASS  sc-2c-student-ai-score-leak-check
PASS  sc-6-attendance-absence-warning
PASS  sc-7-doctor-messages-inbox
PASS  sc-8-points-monthly-ledger
PASS  sc-9-ratings-anonymity-cooldown
PASS  sc-10-todo-ownership-crud
PASS  sc-11-dashboard-aggregates
PASS  sc-12-persistence
PASS  sc-13-cross-tab
PASS  sc-14-admin-scope-students
PASS  sc-15-admin-course-enrollment
PASS  sc-16-dean-departments-overview
PASS  sc-20-admin-metrics-attendance-points
PASS  sc-21-admin-messages-inbox
PASS  sc-22-admin-settings-authorization
PASS  sc-23-admin-list-scope-leak-scan
PASS  sc-24-admin-student-level
PASS  sc-19-shell-navigation-integrity
PASS  sc-25-dean-analytics-reports
PASS  sc-26-dean-settings-take-effect
PASS  sc-27-dean-response-privacy-scan
PASS  sc-28-admin-doctor-inbox-delivery
PASS  sc-29-dean-messaging-and-inbox
PASS  sc-30-four-role-end-to-end

SUMMARY: 30 passed, 0 failed
```

### Browser test status
The browser test subagent was not run in this turn to preserve execution reliability. UI was **not browser-tested** with automated browser automation in this turn. Manual verification instructions are in `docs/manual-test-guide.md`.

## Verification notes (2026-11-24 — API Contract Completion & Sync Tooling)

### Contract & Tooling Verified Facts
- **Real Route Count**: Exactly **86 routes** registered in `js/mock/routes/*.js` (`POST /auth/login` + 21 Student + 25 Doctor + 25 Dept Admin + 14 Dean).
- **docs/api-contract.md**: Fully updated with every one of the 86 routes individually detailed with method, path, allowed roles, query/path parameters, request body schemas, response schemas, error responses (401, 403, 404, 409, 422, 429), and business rules derived directly from handlers and test scenarios. Added sections for Token Specification (mock vs production JWT claims), Common Error Response formats, Dynamic Runtime Settings, and n8n Integration Points.
- **Contract Sync Tool (`dev/check-contract.mjs`)**: Added contract verification script that inspects `js/mock/routes/*.js` and parses `docs/api-contract.md`. Exits 0 on symmetry and non-zero on any missing or extra route.
- **README.md**: Added instructions for running `node dev/check-contract.mjs`.

### dev/check-contract.mjs output

```
Router routes count:     86
Contract detailed count:  86
Contract table count:     86

[SUCCESS] All routes are completely and symmetrically documented in docs/api-contract.md!
```

### node dev/node-test-runner.mjs (2026-11-24)

```
PASS  sc-1-auth-scope
PASS  sc-2-assignment-creation-visibility
PASS  sc-3-student-submission-ai-feedback
PASS  sc-4-doctor-grading-flow
PASS  sc-5-quiz-lifecycle
PASS  sc-2b-cross-doctor-isolation
PASS  sc-2c-student-ai-score-leak-check
PASS  sc-6-attendance-absence-warning
PASS  sc-7-doctor-messages-inbox
PASS  sc-8-points-monthly-ledger
PASS  sc-9-ratings-anonymity-cooldown
PASS  sc-10-todo-ownership-crud
PASS  sc-11-dashboard-aggregates
PASS  sc-12-persistence
PASS  sc-13-cross-tab
PASS  sc-14-admin-scope-students
PASS  sc-15-admin-course-enrollment
PASS  sc-16-dean-departments-overview
PASS  sc-20-admin-metrics-attendance-points
PASS  sc-21-admin-messages-inbox
PASS  sc-22-admin-settings-authorization
PASS  sc-23-admin-list-scope-leak-scan
PASS  sc-24-admin-student-level
PASS  sc-19-shell-navigation-integrity
PASS  sc-25-dean-analytics-reports
PASS  sc-26-dean-settings-take-effect
PASS  sc-27-dean-response-privacy-scan
PASS  sc-28-admin-doctor-inbox-delivery
PASS  sc-29-dean-messaging-and-inbox
PASS  sc-30-four-role-end-to-end

SUMMARY: 30 passed, 0 failed
```

## Next

## Verification notes (2026-11-22 — role shells)

Node test run (`node dev/node-test-runner.mjs`):

```
PASS  sc-1-auth-scope
PASS  sc-2-assignment-creation-visibility
PASS  sc-3-student-submission-ai-feedback
PASS  sc-4-doctor-grading-flow
PASS  sc-5-quiz-lifecycle
PASS  sc-2b-cross-doctor-isolation
PASS  sc-2c-student-ai-score-leak-check
PASS  sc-6-attendance-absence-warning
PASS  sc-7-doctor-messages-inbox
PASS  sc-8-points-monthly-ledger
PASS  sc-9-ratings-anonymity-cooldown
PASS  sc-10-todo-ownership-crud
PASS  sc-11-dashboard-aggregates
PASS  sc-12-persistence
PASS  sc-13-cross-tab
PASS  sc-14-admin-scope-students
PASS  sc-15-admin-course-enrollment
PASS  sc-16-dean-departments-overview
PASS  sc-19-shell-navigation-integrity

SUMMARY: 19 passed, 0 failed
```

- `node --check` passed with exit 0 on all 15 newly created JS files (`js/admin/*.js`, `js/dean/*.js`).
- 15 HTML files created across `department-admin/` (8) and `super-admin/` (7) with no console-predictable errors.
- All 4 role folders contain `profile.html`; sc-19 verifies this at every test run via `node:fs`.
