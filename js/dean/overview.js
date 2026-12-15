/**
 * js/dean/overview.js – Dean College Overview page.
 * Renders hero card, count-up metrics, department comparison bars,
 * needs-attention list, and top-3 leaderboard per department.
 *
 * Depends on: js/core/layout.js, js/api/dean-api.js, shared components.
 */

import { getDeanAnalytics, getDeanOverview } from "../api/dean-api.js";
import { getCurrentUser } from "../api.js";
import { createEmptyState } from "../components/empty-state.js";
import { createErrorState } from "../components/error-state.js";
import { createLeaderboard } from "../components/leaderboard.js";
import { createMetricCard } from "../components/metric-card.js";
import { createProgressBar } from "../components/progress-bar.js";
import { createSkeleton } from "../components/skeleton.js";
import { createTabs } from "../components/tabs.js";
import { STRINGS } from "../config/strings.js";
import { initCountUp } from "../core/count-up.js";
import { initDeanPage, setPageTitle } from "../core/layout.js";

const S = STRINGS.deanOverview;

const PERIODS = [
  { value: "last_week",   label: S.periodThisMonth  },
  { value: "last_30_days", label: S.periodLast30Days },
  { value: "all_time",    label: S.periodAllTime     },
];

const REASON_LABELS = {
  high_absence:    "High absences",
  low_submissions: "Low submissions",
  low_ratings:     "Low doctor ratings",
};

initDeanPage("overview");
setPageTitle(STRINGS.pages.deanOverview);

const content = document.getElementById("page-content");

/** Renders a full-width section with a heading. */
function section(title) {
  const wrap = document.createElement("section");
  wrap.className = "dashboard-section";
  const h2 = document.createElement("h2");
  h2.className = "section-heading";
  h2.textContent = title;
  wrap.append(h2);
  return wrap;
}

/** Renders a single department comparison block (attendance, submission, grade bars). */
function renderDeptBar(dept) {
  const card = document.createElement("div");
  card.className = "card dept-comparison-card";

  const name = document.createElement("h3");
  name.textContent = dept.department_name;
  card.append(name);

  const rows = [
    { label: "Attendance",  value: dept.attendance_rate  },
    { label: "Submissions", value: dept.submission_rate  },
    { label: "Avg Grade",   value: dept.average_grade    },
  ];

  rows.forEach(({ label, value }) => {
    const row = document.createElement("div");
    row.className = "progress-row";
    const cap = document.createElement("span");
    cap.className = "progress-label";
    const numericValue = Number.isFinite(Number(value)) ? Number(value) : 0;
    const pct = Math.min(100, Math.max(0, Math.round(numericValue)));
    cap.textContent = `${label}: ${pct}%`;
    row.append(cap, createProgressBar(pct, `${dept.department_name} ${label}`));
    card.append(row);
  });

  return card;
}

/** Renders the needs-attention list. */
function renderNeedsAttention(items, departments = []) {
  const sec = section(S.needsAttention);
  const filterRow = document.createElement("div");
  filterRow.className = "todo-form-grid needs-attention-filter";
  const select = document.createElement("select");
  select.className = "input";
  select.setAttribute("aria-label", "Department");
  const allOption = document.createElement("option");
  allOption.value = "";
  allOption.textContent = "All Departments";
  select.append(allOption);
  departments.forEach((department) => {
    const option = document.createElement("option");
    option.value = department.department_id;
    option.textContent = department.department_name;
    select.append(option);
  });
  select.value = needsAttentionDepartmentId;
  filterRow.append(select);
  sec.append(filterRow);

  const visibleItems = needsAttentionDepartmentId
    ? items.filter((item) => item.department_id === needsAttentionDepartmentId)
    : items;
  const list = document.createElement("div");
  list.className = "attention-scroll";

  select.addEventListener("change", () => {
    needsAttentionDepartmentId = select.value;
    list.replaceChildren();
    const filtered = needsAttentionDepartmentId
      ? items.filter((item) => item.department_id === needsAttentionDepartmentId)
      : items;
    if (!filtered.length) {
      list.append(createEmptyState(S.noNeedsAttention));
      return;
    }
    filtered.forEach((item) => list.append(createAttentionCard(item)));
  });

  if (!visibleItems.length) {
    list.append(createEmptyState(S.noNeedsAttention));
  } else {
    visibleItems.forEach((item) => list.append(createAttentionCard(item)));
  }
  sec.append(list);
  return sec;
}

function createAttentionCard(item) {
  const li = document.createElement("article");
  li.className = "attention-card";
  const header = document.createElement("strong");
  header.textContent = `${item.department_name} — ${item.course_name || item.course_code}`;
  const reasons = document.createElement("span");
  reasons.textContent = item.reasons.map((r) => REASON_LABELS[r] || r).join(", ");
  li.append(header, reasons);
  return li;
}

/** Renders the top-3 leaderboard cards per department. */
function renderTopStudents(departments) {
  const sec = section(S.topStudentsByDept);
  const grid = document.createElement("div");
  grid.className = "dashboard-grid";

  departments.forEach((dept) => {
    const card = document.createElement("div");
    card.className = "card";
    const title = document.createElement("h3");
    title.textContent = dept.department_name;
    card.append(title);

    // The backend returns one ranking scoped to the selected period.
    const currentMonth = dept.top_students && dept.top_students[0];
    const ranking = currentMonth ? (currentMonth.ranking || []) : [];

    const entries = ranking.map((e) => ({
      rank: e.rank,
      name: e.full_name || e.name || `Student #${e.rank}`,
      points: e.points,
    }));
    card.append(createLeaderboard(entries, S.noTopStudents));
    grid.append(card);
  });

  sec.append(grid);
  return sec;
}

let currentPeriod = "all_time";
let currentLevel = "2";
let analyticsSection = null;
let needsAttentionDepartmentId = "";

/** Loads and renders analytics scoped to the selected period and academic level. */
async function loadAnalytics(period, level = currentLevel) {
  if (!analyticsSection) return;
  analyticsSection.innerHTML = "";
  analyticsSection.append(createSkeleton({ lines: 4, label: STRINGS.shared.loading }));

  try {
    const analytics = await getDeanAnalytics(period, level === "all" ? null : level);

    analyticsSection.innerHTML = "";

    // Department comparison bars
    const compSec = section(S.departmentComparison);
    const barsGrid = document.createElement("div");
    barsGrid.className = "dashboard-grid";
    (analytics.departments || []).forEach((dept) => barsGrid.append(renderDeptBar(dept)));
    if (!analytics.departments || !analytics.departments.length) {
      barsGrid.append(createEmptyState(STRINGS.shared.noItems));
    }
    compSec.append(barsGrid);
    analyticsSection.append(compSec);

    // Needs attention
    analyticsSection.append(renderNeedsAttention(
      analytics.needs_attention || [],
      analytics.departments || [],
    ));

    // Top students per dept
    analyticsSection.append(renderTopStudents(analytics.departments || []));
  } catch {
    analyticsSection.innerHTML = "";
    analyticsSection.append(
      createErrorState(S.loadError, () => loadAnalytics(currentPeriod, currentLevel))
    );
  }
}

/** Loads overview summary (hero + metrics) + analytics. */
async function loadPage() {
  content.classList.add("page-stack");
  content.innerHTML = "";
  content.append(createSkeleton({ lines: 3, label: STRINGS.shared.loading }));

  try {
    const overview = await getDeanOverview();

    content.innerHTML = "";

    // Hero card
    const fullName = String(getCurrentUser()?.full_name || "Dean").trim().replace(/^Dr\.?\s*/i, "");
    const hero = document.createElement("div");
    hero.className = "card card--hero page-stack";
    const heroTitle = document.createElement("h1");
    heroTitle.textContent = S.welcome(`${STRINGS.profile.doctorPrefix} ${fullName}`);
    const heroSub = document.createElement("p");
    heroSub.textContent = S.summary(
      overview.dept_count,
      overview.total_students,
      overview.total_doctors,
      overview.total_courses
    );
    hero.append(heroTitle, heroSub);
    content.append(hero);

    // Metric grid — static values from overview; submission_rate & doctor_rating need analytics
    const metricsGrid = document.createElement("div");
    metricsGrid.className = "metric-grid dean-metric-grid";
    metricsGrid.append(
      createMetricCard(S.students,    overview.total_students,         ""),
      createMetricCard(S.doctors,     overview.total_doctors,          ""),
      createMetricCard(S.courses,     overview.total_courses,          ""),
      createMetricCard(S.departments, overview.dept_count,             ""),
      createMetricCard(S.attendanceRate, overview.college_avg_attendance, "%"),
    );
    content.append(metricsGrid);
    initCountUp(content);

    // Period filter tabs
    const tabsRow = document.createElement("div");
    tabsRow.className = "page-heading-row";
    tabsRow.append(
      createTabs(PERIODS, currentPeriod, (period) => {
        currentPeriod = period;
        loadAnalytics(period, currentLevel);
      }, "Analysis period")
    );
    const levelFilter = document.createElement("label");
    levelFilter.className = "dean-level-filter";
    levelFilter.textContent = "Academic level";
    const levelSelect = document.createElement("select");
    levelSelect.className = "input";
    levelSelect.setAttribute("aria-label", "Academic level");
    const allLevels = document.createElement("option");
    allLevels.value = "all";
    allLevels.textContent = "All Levels";
    levelSelect.append(allLevels);
    (overview.academic_levels || []).forEach((level) => {
      const option = document.createElement("option");
      option.value = String(level);
      option.textContent = `Level ${level}`;
      levelSelect.append(option);
    });
    currentLevel = (overview.academic_levels || []).some((level) => String(level) === "2")
      ? "2"
      : String(overview.academic_levels?.[0] || "all");
    levelSelect.value = currentLevel;
    levelSelect.addEventListener("change", () => {
      currentLevel = levelSelect.value;
      loadAnalytics(currentPeriod, currentLevel);
    });
    levelFilter.append(levelSelect);
    tabsRow.append(levelFilter);
    content.append(tabsRow);

    // Analytics area (swapped on period change)
    analyticsSection = document.createElement("div");
    analyticsSection.className = "page-stack";
    content.append(analyticsSection);

    await loadAnalytics(currentPeriod, currentLevel);
  } catch {
    content.innerHTML = "";
    content.append(createErrorState(S.loadError, loadPage));
  }
}

loadPage();
