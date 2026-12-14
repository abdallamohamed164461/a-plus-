<div align="center">

<img src="images/logo.png" alt="A Plus logo" width="110"/>

# A Plus (A+)

### A modern college Learning Management System

Four role-based portals, instant AI feedback on submissions, and automated attendance warnings, built with **pure HTML, CSS, and vanilla JavaScript**. Zero libraries, zero build tools.

![HTML5](https://img.shields.io/badge/HTML5-E34F26?style=flat-square&logo=html5&logoColor=white)
![CSS3](https://img.shields.io/badge/CSS3-1572B6?style=flat-square&logo=css3&logoColor=white)
![JavaScript](https://img.shields.io/badge/JavaScript_ES_Modules-F7DF1E?style=flat-square&logo=javascript&logoColor=black)
![Dependencies](https://img.shields.io/badge/dependencies-0-2E9E5B?style=flat-square)
![Endpoints](https://img.shields.io/badge/mock_API_endpoints-86-1F4B7F?style=flat-square)


</div>

---

## 📸 Screenshots

<img width="1102" height="713" alt="7FA3891C-8904-4727-8A17-C2BFFA4DAA17_1_105_c" src="https://github.com/user-attachments/assets/a5a6b3d0-56f8-4c64-ba22-5db309a1da36" />

---

## 📖 Overview

**A Plus** is a web-based LMS designed for a college Software Engineering department. It connects four kinds of users in one platform: students, doctors (instructors), department admins, and the college dean. Each role gets its own portal, permissions, and workflow.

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

### 🤖 Automation & AI
| Feature | How it works |
|---|---|
| **Instant AI feedback** | Students receive automated feedback on submission. The AI score is **never exposed** to students; only doctors see it |
| **Absence warnings** | When absences reach the Dean's configured threshold, a warning is sent automatically and the student's inbox badge updates in real time |
| **Live cross-tab updates** | A shared mock database broadcasts changes across browser tabs, simulating a multi-user system |

---

## 🧱 Tech Stack

| Layer | Details |
|---|---|
| **Frontend** | HTML5, CSS3, vanilla JavaScript (ES modules), no frameworks or build step |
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
```

**Key design decisions**
- **Single source of truth for design:** all colors, fonts, spacing, and motion tokens live in `css/tokens.css`.
- **Mock/live switch:** one flag in `js/config.js` (`USE_MOCK`) toggles between the in-browser backend and a real API.
- **Contract-first API:** every endpoint is documented in `docs/api-contract.md` and automatically checked against the router.
- **Security by design:** route guards check token and role before rendering, and the only file that touches Web Storage is `js/api.js`.

<details>
<summary><b>📁 Project structure</b></summary>
