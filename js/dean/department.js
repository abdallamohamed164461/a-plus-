/**
 * js/dean/department.js – Dean Department Detail page (read-only).
 * Reuses shared component patterns from the admin dashboard.
 * Reads ?id= from the URL; keeps "departments" nav item active.
 *
 * Depends on: js/core/layout.js, js/api/dean-api.js, shared components.
 */

import { getDeanDepartmentDetail } from "../api/dean-api.js";
import { createEmptyState } from "../components/empty-state.js";
import { createErrorState } from "../components/error-state.js";
import { createLeaderboard } from "../components/leaderboard.js";
import { createMetricCard } from "../components/metric-card.js";
import { createSkeleton } from "../components/skeleton.js";
import { STRINGS } from "../config/strings.js";
import { initCountUp } from "../core/count-up.js";
import { initDeanPage, setPageTitle } from "../core/layout.js";

// Keep "departments" active so nav breadcrumb remains correct
initDeanPage("departments");

const content = document.getElementById("page-content");
content.classList.add("department-detail-page");

/** Builds a section with a heading element. */
function section(title) {
  const wrap = document.createElement("section");
  wrap.className = "dashboard-section";
  const h2 = document.createElement("h2");
  h2.className = "section-heading";
  h2.textContent = title;
  wrap.append(h2);
  return wrap;
}

/** Loads the requested department detail and renders a recoverable error when absent. */
async function loadPage() {
  content.innerHTML = "";
  content.append(createSkeleton({ lines: 4, label: STRINGS.shared.loading }));

  const id = new URLSearchParams(location.search).get("id");
  if (!id) {
    content.innerHTML = "";
    content.append(createErrorState("No department ID provided.", () => history.back()));
    return;
  }

  try {
    const data = await getDeanDepartmentDetail(id);

    setPageTitle(data.dept_name);

    content.innerHTML = "";

    // ── Page heading and navigation ──
    const header = document.createElement("header");
    header.className = "department-detail-header";
    const backLink = document.createElement("a");
    backLink.href = "departments.html";
    backLink.className = "btn btn-secondary department-detail-back";
    backLink.setAttribute("aria-label", "Back to Departments");
    const backIcon = document.createElement("span");
    backIcon.className = "department-detail-back-icon";
    backIcon.setAttribute("aria-hidden", "true");
    backIcon.textContent = "←";
    backLink.append(backIcon, document.createTextNode("All Departments"));

    const h1 = document.createElement("h1");
    h1.className = "department-detail-title";
    h1.textContent = data.dept_name;
    header.append(backLink, h1);
    content.append(header);

    // ── Metric grid ──
    const metricsGrid = document.createElement("div");
    metricsGrid.className = "metric-grid";
    const attendanceCard = createMetricCard("Avg Attendance", data.avg_attendance_rate, "%");
    if (data.avg_attendance_rate == null) {
      const attendanceValue = attendanceCard.querySelector(".metric-card__value");
      attendanceValue.textContent = "—";
      delete attendanceValue.dataset.countUp;
    }
    metricsGrid.append(
      createMetricCard("Students",    data.student_count,       ""),
      createMetricCard("Doctors",     data.doctor_count,        ""),
      createMetricCard("Courses",     data.course_count,        ""),
      attendanceCard,
    );
    content.append(metricsGrid);
    initCountUp(content);

    // ── Top students ──
    const topSec = section("Top Students (Current Month)");
    topSec.className = "dashboard-section department-detail-top";
    const entries = (data.top_students || []).map((e) => ({
      rank:   e.rank,
      name:   e.full_name || `Student #${e.rank}`,
      points: e.points,
    }));
    topSec.append(createLeaderboard(entries, STRINGS.deanOverview.noTopStudents));
    content.append(topSec);

    // ── At-risk students ──
    const atRiskSec = section("At-Risk Students");
    atRiskSec.classList.add("department-detail-risk");
    if (!data.at_risk_students || !data.at_risk_students.length) {
      atRiskSec.append(createEmptyState("No at-risk students in this department."));
    } else {
      const list = document.createElement("ul");
      list.className = "attention-list department-detail-risk-list";
      data.at_risk_students.forEach(({ student_name, course_name, course_code, absence_count }) => {
        const li = document.createElement("li");
        li.className = "attention-item card";
        li.textContent = `${student_name || "Student"} — ${course_name || course_code} — ${absence_count} absence${absence_count !== 1 ? "s" : ""}`;
        list.append(li);
      });
      atRiskSec.append(list);
    }
    content.append(atRiskSec);

    const directoryGrid = document.createElement("div");
    directoryGrid.className = "department-detail-directory-grid";

    // ── Doctors list ──
    const docSec = section("Doctors");
    if (!data.doctors || !data.doctors.length) {
      docSec.append(createEmptyState("No doctors in this department."));
    } else {
      const list = document.createElement("ul");
      list.className = "department-detail-list";
      data.doctors.forEach((doc) => {
        const li = document.createElement("li");
        li.className = "card department-detail-list-item";
        const name = document.createElement("strong");
        name.textContent = doc.full_name;
        const courses = document.createElement("span");
        courses.textContent = doc.courses.length
          ? ` — ${doc.courses.join(", ")}`
          : " — no courses assigned";
        li.append(name, courses);
        list.append(li);
      });
      docSec.append(list);
    }
    directoryGrid.append(docSec);

    // ── Courses list ──
    const coursesSec = section("Courses");
    if (!data.courses || !data.courses.length) {
      coursesSec.append(createEmptyState("No courses in this department."));
    } else {
      const list = document.createElement("ul");
      list.className = "department-detail-list";
      data.courses.forEach((course) => {
        const li = document.createElement("li");
        li.className = "card department-detail-list-item";
        const code = document.createElement("strong");
        code.textContent = `${course.code} — ${course.title}`;
        const meta = document.createElement("span");
        meta.textContent = ` · ${course.doctor} · ${course.enrolled_count} student${course.enrolled_count !== 1 ? "s" : ""}`;
        li.append(code, meta);
        list.append(li);
      });
      coursesSec.append(list);
    }
    directoryGrid.append(coursesSec);
    content.append(directoryGrid);
  } catch (error) {
    content.innerHTML = "";
    const message = error instanceof Error && error.message
      ? `Department details could not be loaded: ${error.message}`
      : "Department details could not be loaded.";
    content.append(createErrorState(message, loadPage));
  }
}

loadPage();
