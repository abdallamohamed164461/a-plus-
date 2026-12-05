/* ==========================================================================
   js/startup-loading.js - Sends a first index.html visit to the startup loading route.
   Depends on js/api.js and js/config.js.
   ========================================================================== */

/* ==========================================================================
   js/startup-loading.js - Shows A Plus loading whenever index.html is opened.
   Depends on js/core/splash.js and shared API clients.
   ========================================================================== */

import { getCurrentUser, isAuthenticated } from "./api.js";
import { ROLE_ROUTES } from "./config.js";
import { STRINGS } from "./config/strings.js";
import { showSplash } from "./core/splash.js";
import { getDashboardSummary, getProfile as getStudentProfile } from "./api/student-api.js";
import { getDoctorDashboardSummary, getDoctorProfile } from "./api/doctor-api.js";
import { getAdminDashboard, getAdminProfile } from "./api/admin-api.js";
import { getDeanOverview, getDeanProfile } from "./api/dean-api.js";

/** Builds real startup steps for the active role or login startup. */
function buildStartupSteps(role) {
  if (!role) {
    return [
      { name: "checkingSession", target: 90, statusMessage: STRINGS.splash.steps.checkingSession, run: () => Promise.resolve() },
    ];
  }
  if (role === "student") {
    return [
      { name: "checkingSession", target: 12, statusMessage: STRINGS.splash.steps.checkingSession, run: () => Promise.resolve() },
      { name: "loadingProfile", target: 48, statusMessage: STRINGS.splash.steps.loadingProfile, run: getStudentProfile },
      { name: "preparingDashboard", target: 90, statusMessage: STRINGS.splash.steps.preparingDashboard, run: getDashboardSummary },
    ];
  }
  if (role === "doctor") {
    return [
      { name: "checkingSession", target: 12, statusMessage: STRINGS.splash.steps.checkingSession, run: () => Promise.resolve() },
      { name: "loadingProfile", target: 48, statusMessage: STRINGS.splash.steps.loadingProfile, run: getDoctorProfile },
      { name: "preparingDashboard", target: 90, statusMessage: STRINGS.splash.steps.preparingDashboard, run: getDoctorDashboardSummary },
    ];
  }
  if (role === "department_admin") {
    return [
      { name: "checkingSession", target: 12, statusMessage: STRINGS.splash.steps.checkingSession, run: () => Promise.resolve() },
      { name: "loadingProfile", target: 48, statusMessage: STRINGS.splash.steps.loadingProfile, run: getAdminProfile },
      { name: "preparingDashboard", target: 90, statusMessage: STRINGS.splash.steps.preparingDashboard, run: getAdminDashboard },
    ];
  }
  return [
    { name: "checkingSession", target: 12, statusMessage: STRINGS.splash.steps.checkingSession, run: () => Promise.resolve() },
    { name: "loadingProfile", target: 48, statusMessage: STRINGS.splash.steps.loadingProfile, run: getDeanProfile },
    { name: "preparingDashboard", target: 90, statusMessage: STRINGS.splash.steps.preparingDashboard, run: getDeanOverview },
  ];
}

/** Shows the startup splash every time index.html is opened. */
async function startIndexLoading() {
  const user = getCurrentUser();
  const role = isAuthenticated() ? user?.role : null;
  const completed = await showSplash({
    force: true,
    steps: buildStartupSteps(role),
  });
  if (completed && role && ROLE_ROUTES[role]) {
    window.location.replace(ROLE_ROUTES[role]);
  }
}

startIndexLoading();
