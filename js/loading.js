/* ==========================================================================
   js/loading.js - Startup/loading route controller for A Plus.
   Depends on js/core/splash.js and role API clients.
   ========================================================================== */

import { ROLE_ROUTES } from "./config.js";
import { getCurrentUser, isAuthenticated } from "./api.js";
import { showSplash } from "./core/splash.js";
import { SPLASH_TRIGGERS } from "./core/splash-policy.js";
import { STRINGS } from "./config/strings.js";
import { getDashboardSummary, getProfile as getStudentProfile } from "./api/student-api.js";
import { getDoctorDashboardSummary, getDoctorProfile } from "./api/doctor-api.js";
import { getAdminDashboard, getAdminProfile } from "./api/admin-api.js";
import { getDeanOverview, getDeanProfile } from "./api/dean-api.js";

/** Builds real loading steps for the active signed-in role. */
function buildLoadingSteps(role) {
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
  if (role === "super_admin") {
    return [
      { name: "checkingSession", target: 12, statusMessage: STRINGS.splash.steps.checkingSession, run: () => Promise.resolve() },
      { name: "loadingProfile", target: 48, statusMessage: STRINGS.splash.steps.loadingProfile, run: getDeanProfile },
      { name: "preparingDashboard", target: 90, statusMessage: STRINGS.splash.steps.preparingDashboard, run: getDeanOverview },
    ];
  }
  return [
    { name: "checkingSession", target: 90, statusMessage: STRINGS.splash.steps.checkingSession, run: () => Promise.resolve() },
  ];
}

/** Runs startup loading and resolves to login or the active role dashboard. */
async function startLoadingRoute() {
  const user = getCurrentUser();
  const authenticated = isAuthenticated();
  const role = authenticated ? user?.role : null;
  const destination = role && ROLE_ROUTES[role] ? ROLE_ROUTES[role] : "/index.html?loaded=1";

  const completed = await showSplash({
    trigger: authenticated ? SPLASH_TRIGGERS.LOGIN_SUCCESS : SPLASH_TRIGGERS.COLD_START,
    steps: buildLoadingSteps(role),
  });
  if (completed) window.location.replace(destination);
}

startLoadingRoute();
