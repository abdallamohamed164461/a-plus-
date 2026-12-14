<div align="center">

# A Plus (A+)

### A modern college Learning Management System

Four role-based portals, instant AI feedback on submissions, and automated attendance warnings, built around **n8n automation** with **pure HTML, CSS, and vanilla JavaScript**. Zero libraries, zero build tools.

![HTML5](https://img.shields.io/badge/HTML5-E34F26?style=flat-square&logo=html5&logoColor=white)
![CSS3](https://img.shields.io/badge/CSS3-1572B6?style=flat-square&logo=css3&logoColor=white)
![JavaScript](https://img.shields.io/badge/JavaScript_ES_Modules-F7DF1E?style=flat-square&logo=javascript&logoColor=black)
![n8n](https://img.shields.io/badge/n8n-EA4B71?style=flat-square&logo=n8n&logoColor=white)
![Dependencies](https://img.shields.io/badge/dependencies-0-2E9E5B?style=flat-square)
![Endpoints](https://img.shields.io/badge/mock_API_endpoints-86-1F4B7F?style=flat-square)

</div>

---

## 📸 Screenshots

<img width="1102" height="713" alt="7FA3891C-8904-4727-8A17-C2BFFA4DAA17_1_105_c" src="https://github.com/user-attachments/assets/a5a6b3d0-56f8-4c64-ba22-5db309a1da36" />

---

## 📖 Overview

**A Plus** is a web-based LMS designed for a college Software Engineering department. It connects four kinds of users in one platform: students, doctors (instructors), department admins, and the college dean. Each role gets its own portal, permissions, and workflow.

The platform is **built around automation**: AI feedback, absence warnings, and notifications are driven by **n8n workflows** instead of manual work.

The frontend runs on a **full in-browser mock backend** (86 endpoints, shared `localStorage` database, cross-tab sync), so the whole platform works with no server setup. A FastAPI backend with contract-parity checks is in progress for production use.

---

## ✨ Features

### 🎓 Students
- Dashboard with progress rings, points, and upcoming work
- Courses, assignments, quizzes, attendance, to-do list, and roadmaps
- Points and medals leaderboard
- Inbox with live unread badge

### 👨‍🏫 Doctors
- Course, assignment, and quiz management
- Submission grading with a **doctor-only AI opinion score**
- Attendance sheets with instant absence-warning triggers
- Student overview and ratings

### 🏢 Department Admin & 🎓 Dean
- Provision departments, doctors, courses, and students (with one-time temporary passwords)
- Student enrollment management
- College-wide announcements
- Reports with filters (attendance, grades, doctor ratings, at-risk students) and **CSV export**
- Configurable absence-warning policy

### 🤖 Automation & AI (n8n)
| Feature | How it works |
|---|---|
| **Instant AI feedback** | Students receive automated feedback on submission. The AI score is **never exposed** to students; only doctors see it |
| **Absence warnings** | When absences reach the Dean's configured threshold, a warning is sent automatically and the student's inbox badge updates in real time |
| **n8n workflows** | Automation flows handle the AI agents and notifications behind the platform, so no manual follow-up is needed |
| **Live cross-tab updates** | A shared mock database broadcasts changes across browser tabs, simulating a multi-user system |

---

## 🧱 Tech Stack

| Layer | Details |
|---|---|
| **Frontend** | HTML5, CSS3, vanilla JavaScript (ES modules), no frameworks or build step |
| **Automation** | n8n workflows and AI agents |
| **Design system** | Custom CSS tokens, motion system, reduced-motion support, accessible components |
| **Mock backend** | In-browser router with token auth, role checks, and `localStorage` persistence |
| **Backend (in progress)** | FastAPI + MySQL, verified against the same API contract |
| **Tooling** | Node-based test runner, API contract checker, static asset validator |

---

## 🏗️ Architecture

```
Browser
 ├── Pages (HTML)         student/ doctor/ department-admin/ super-admin/
 ├── Page scripts         js/<role>/*.js          (one small script per view)
 ├── Core                 js/core/                (auth guard, layout shell, http, splash)
 ├── API clients          js/api/*-api.js         (switch between mock and live)
 └── Mock backend         js/mock/                (router, handlers, seed data, storage)

Automation layer
 └── n8n workflows        AI feedback, absence warnings, notifications
```

**Key design decisions**
- **Single source of truth for design:** all colors, fonts, spacing, and motion tokens live in `css/tokens.css`.
- **Mock/live switch:** one flag in `js/config.js` (`USE_MOCK`) toggles between the in-browser backend and a real API.
- **Contract-first API:** every endpoint is documented in `docs/api-contract.md` and automatically checked against the router.
- **Security by design:** route guards check token and role before rendering, and the only file that touches Web Storage is `js/api.js`.

<details>
<summary><b>📁 Project structure</b></summary>

```
├── index.html                 # Sign-in portal
├── css/                       # tokens, base, layout, components, motion, splash
├── js/
│   ├── config.js              # API base URL, USE_MOCK, roles, routes
│   ├── api.js                 # Auth and session storage helpers
│   ├── core/                  # auth-guard, http, layout, splash, count-up
│   ├── components/            # progress-ring
│   ├── api/                   # student-api, doctor-api
│   ├── mock/                  # mock-db, mock-server, routes, handlers, seed
│   ├── student/  doctor/  admin/  dean/     # page entry scripts
├── student/  doctor/  department-admin/  super-admin/   # HTML pages
├── dev/                       # test runners, style guide, playground, validators
└── docs/                      # api-contract, data-model, manual-test-guide, PROGRESS
```
</details>

---

## 🚀 Quick Start

ES modules are blocked on `file://`, so the project must be served over HTTP.

**Option A: VS Code Live Server (recommended)**
1. Open the project folder in VS Code
2. Install the **Live Server** extension
3. Right-click `index.html` → **Open with Live Server**

**Option B: Python**
```bash
python3 -m http.server 3000
# open http://localhost:3000/index.html
```

---

## 🔑 Demo Accounts

> These are **mock accounts** for local demo only.

| Role | Email | Password |
|---|---|---|
| 🎓 Student | `student@aplus.edu` | `Student123` |
| 👨‍🏫 Doctor | `doctor@aplus.edu` | `Doctor123` |
| 🏢 Department Admin | `dept@aplus.edu` | `Dept123` |
| 🏛️ Dean | `dean@aplus.edu` | `Dean123` |

<details>
<summary><b>All seed accounts</b></summary>

| Email | Password | Role | Name | Notes |
|---|---|---|---|---|
| `doctor@aplus.edu` | `Doctor123` | doctor | Ahmed Mansour | Teaches SE301 and SE304 |
| `doctor2@aplus.edu` | `Doctor2!` | doctor | Sara Nabil | Teaches SE302 |
| `student@aplus.edu` | `Student123` | student | Karim Adel | Enrolled in Course A |
| `student2@aplus.edu` | `Student2!` | student | Nour Hassan | Courses A and B |
| `student3@aplus.edu` | `Student3!` | student | Yara Ibrahim | Courses A, B, and C |
| `student4@aplus.edu` | `Student4!` | student | Omar Farouk | Courses B and C |
| `student5@aplus.edu` | `Student5!` | student | Laila Mostafa | Course C only (isolation test) |
| `dept@aplus.edu` | `Dept123` | department_admin | Rania Hatem | Department administrator |
| `dean@aplus.edu` | `Dean123` | super_admin | Hassan Ali | College dean |
| `disabled@aplus.edu` | `Disabled123` | student | Disabled Student | Login denied (test account) |
</details>

---

## 🎬 Demo Walkthrough

A 6 to 8 minute tour of the full four-role workflow. Open separate tabs per role and leave **Remember me** unchecked so each tab keeps its own session.

| # | Role | Action | What to observe |
|---|---|---|---|
| 1 | 🏛️ Dean | Create a department and its admin | A temporary password is shown **once** with a copy button |
| 2 | 🏢 Dept Admin | Add a doctor, a course, and a student, then enroll the student | Provisioning flow with generated credentials |
| 3 | 👨‍🏫 Doctor | Create an assignment | It is published to enrolled students |
| 4 | 🎓 Student | Submit the assignment | Instant AI feedback appears, with **no score visible** |
| 5 | 👨‍🏫 Doctor | Open the submission and grade it | Doctor-only AI score panel, then the final grade |
| 6 | 🏛️ Dean | Set the absence threshold to `1` | Policy saved with a timestamp |
| 7 | 👨‍🏫 Doctor | Mark the student absent | The student's inbox badge turns gold **live**, with an absence warning |
| 8 | 🏛️ Dean | Send a college announcement, then export a report | A dated CSV downloads (UTF-8 BOM, Excel-ready) |

<details>
<summary><b>Step-by-step details</b></summary>

**Preparation:** start the server, open `http://localhost:3000/index.html`, and optionally clear `aplus_mock_db` from `localStorage` for a clean seed.

**Step 1: Dean.** Sign in as `dean@aplus.edu`. Go to **Departments**, click **Create Department** (Name: `Artificial Intelligence`, Code: `AI`, Admin: `Dr. Sami Mansour`, `sami@aplus.edu`, ID `ADM2026001`). Copy the temporary password.

**Step 2: Dept Admin.** In a second tab sign in as `sami@aplus.edu`. Add Doctor (`Dr. Tarek Fayed`, `tarek.fayed@aplus.edu`, `DR2026001`), create course `AI401 – Deep Learning & Neural Networks` (3 credits, 12 lectures), add student `Ziad Amr` (`ziad.amr@aplus.edu`, `AI2026001`, level 3), then enroll him in `AI401`.

**Step 3: Doctor.** Sign in as Dr. Tarek. Create `Assignment 1: Backpropagation from Scratch` for `AI401`, with a future due date and max grade `20`.

**Step 4: Student.** Sign in as Ziad. Open the assignment, submit text, and confirm. Instant AI feedback appears. Verify there is no AI score on screen.

**Step 5: Doctor.** Open the submission. The grading panel shows the internal AI score and confidence. Set the final grade (e.g. `18/20`) with feedback and save.

**Step 6: Dean.** Open **Settings**, change *Absence Warning Threshold* to `1`, save.

**Step 7: Attendance.** As the doctor, mark Ziad **Absent** for `AI401`. In the student tab, the inbox badge turns gold without refresh. Open the message to see the absence warning.

**Step 8: Announcements and Reports.** As Dean, send an announcement to *Whole College*. Then open **Reports**, switch tabs (Attendance, Submissions & Grades, Doctor Ratings, At-Risk Students), apply filters, and click **Export CSV**.
</details>

---

## 🎨 Design System

All styling is driven by CSS custom properties in `css/tokens.css`.

| Token | Value | Usage |
|---|---|---|
| `--primary` | `#1F4B7F` | Buttons, active navigation, links |
| `--navy-900` | `#0F2A4D` | Headings, wordmark |
| `--secondary` | `#2F80C4` | Focus rings, hover borders |
| `--aqua` | `#27A7C4` | Progress bars, rings, charts |
| `--gold` | `#D4A72C` | Unread badges and points only |
| `--success` | `#2E9E5B` | Success states only |

**Principles**
- **No tinted or translucent boxes.** Statuses use solid dots, and gold count circles are the only filled badges.
- **Motion with purpose.** Page enter, stagger cascade, and card lift, with full `prefers-reduced-motion` support.
- **Typography.** Plus Jakarta Sans (headings), Inter (body), Montserrat (brand), Source Serif 4 (topbar title).

A live component showcase is available at `dev/style-guide.html`.

---

## 🧪 Testing & Quality

```bash
node dev/node-test-runner.mjs     # run all mock scenarios
node dev/check-contract.mjs       # verify 86 endpoints match docs/api-contract.md
node dev/check-assets.mjs         # verify every local asset reference resolves
```

Also available in the browser: `dev/test-runner.html` and `dev/mock-playground.html` (interactive API sandbox).

<details>
<summary><b>Real-backend parity check</b></summary>

Use only a disposable test database:
```bash
export TEST_DATABASE_URL='mysql+pymysql://…/aplus_test?charset=utf8mb4'
./backend/scripts/run_parity_server.sh

# in another terminal
python3 backend/scripts/check_contract.py
```
</details>

<details>
<summary><b>Manual test checklist</b></summary>

| # | Scenario | Expected result |
|---|---|---|
| 1 | Shared fonts load | Fonts load from one place (`tokens.css`); topbar falls back cleanly to Georgia |
| 2 | No tinted boxes | No chips or soft badges anywhere; solid gold unread badges only |
| 3 | Card hover lift | `.card--interactive` lifts 2px with elevated shadow |
| 4 | Page enter animation | `#page-content` fades in and rises 8px over 200ms |
| 5 | Count-up animation | Numbers count from 0 once scrolled into view |
| 6 | Progress rings | Accessible SVG rings with `role="img"` and `aria-label` |
| 7 | Reduced motion | All animations disabled, final states shown immediately |
| 8 | Active navigation | Solid `--primary` background with white text and icon |
| 9 | Profile footer link | One ellipsized `Eng. <name>` link, no hover styling |
| 10 | Hover behavior | Navigation uses soft blue; buttons match Sign in; no underlines |
| 11 | Button feedback | Buttons scale to 0.98 on press |
| 12 | Auth guard and sign-in | Login, role checks, and logout redirects work |
| 13 | Topbar title | Exactly one serif `<h1>` per page; `document.title` updates |
| 14 | Doctor shell | 8 sidebar items; footer shows `Dr. <Name>` |
| 15 | Doctor gold badge | Assignments shows a solid gold count badge |
| 16 | Cross-role guard | Wrong-role access redirects to the user's own dashboard |

See [`docs/manual-test-guide.md`](./docs/manual-test-guide.md) for per-page checks and accessibility verification.
</details>

---

## 📚 Documentation

| Document | Description |
|---|---|
| [`docs/api-contract.md`](./docs/api-contract.md) | REST API specification and full route inventory |
| [`docs/data-model.md`](./docs/data-model.md) | Relational schema and business constraints |
| [`docs/manual-test-guide.md`](./docs/manual-test-guide.md) | Login flows, workflows, and cross-tab validation |
| [`docs/PROGRESS.md`](./docs/PROGRESS.md) | Stage and scenario handoff status |

---

## 🗺️ Roadmap

- [x] Student and Doctor portals
- [x] Mock backend with 86 endpoints and automated tests
- [x] Design system with motion and accessibility support
- [x] Department Admin and Dean portals (provisioning, announcements, reports)
- [ ] Department Admin and Dean dashboards (full content)
- [ ] Live FastAPI + MySQL backend
- [ ] Full n8n integration with the live backend (notifications, AI agents)

---

## 👤 Author

## 👥 Team

Built by team **A Plus (A+)**.

| Name | Role | Links |
|---|---|---|
| **Abdalla Mohamed** | AI Engineer Automation & Machine Learning |  [LinkedIn](https://www.linkedin.com/in/abdalla-mohamed-ai/) • [GitHub](https://github.com/abdallamohamed164461) |
| **Fatma Mohamed** | AI Engineer |[LinkedIn](https://www.linkedin.com/in/fatma-mohammed-581905381/)|
| **MALK Mohamed** | AI Engineer  |[LinkedIn](https://www.linkedin.com/in/malk-bassiouny-93a31340a/)|

[![LinkedIn](https://img.shields.io/badge/LinkedIn-0A66C2?style=flat-square&logo=linkedin&logoColor=white)](https://www.linkedin.com/in/abdalla-mohamed-ai/)
[![GitHub](https://img.shields.io/badge/GitHub-181717?style=flat-square&logo=github&logoColor=white)](https://github.com/abdallamohamed164461)
