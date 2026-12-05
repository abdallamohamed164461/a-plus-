/* ==========================================================================
   js/dev/splash-preview.js - Developer-only controls for splash states.
   Depends on js/core/splash.js and real splash CSS.
   ========================================================================== */

import { showSplash, failSplash } from "../core/splash.js";
import { STRINGS } from "../config/strings.js";

/** Returns the shared real loading steps used by the preview. */
function previewSteps(slow) {
  return [
    {
      name: "checkingSession",
      target: 12,
      statusMessage: STRINGS.splash.steps.checkingSession,
      run: () => new Promise((resolve) => setTimeout(resolve, slow ? 2200 : 500)),
    },
    {
      name: "loadingProfile",
      target: 48,
      statusMessage: STRINGS.splash.steps.loadingProfile,
      run: () => new Promise((resolve) => setTimeout(resolve, slow ? 2600 : 700)),
    },
    {
      name: "preparingDashboard",
      target: 90,
      statusMessage: STRINGS.splash.steps.preparingDashboard,
      run: () => new Promise((resolve) => setTimeout(resolve, slow ? 2200 : 900)),
    },
  ];
}

/** Starts a normal preview load. */
async function previewNormal() {
  document.body.classList.remove("a-plus-splash-reduced");
  await showSplash({ steps: previewSteps(false), force: true });
}

/** Starts a slow preview load that reaches the calm still-working state. */
async function previewSlow() {
  document.body.classList.remove("a-plus-splash-reduced");
  await showSplash({ steps: previewSteps(true), force: true });
}

/** Starts and fails a preview to display calm retry actions. */
async function previewError() {
  document.body.classList.remove("a-plus-splash-reduced");
  showSplash({
    force: true,
    steps: [
      {
        name: "checkingSession",
        target: 12,
        statusMessage: STRINGS.splash.steps.checkingSession,
        run: () => new Promise((resolve) => setTimeout(resolve, 700)),
      },
    ],
  });
  setTimeout(() => failSplash(), 900);
}

/** Starts a static preview without CSS animation loops. */
async function previewReduced() {
  document.body.classList.add("a-plus-splash-reduced");
  await showSplash({ steps: previewSteps(false), force: true });
}

document.getElementById("preview-normal")?.addEventListener("click", previewNormal);
document.getElementById("preview-slow")?.addEventListener("click", previewSlow);
document.getElementById("preview-error")?.addEventListener("click", previewError);
document.getElementById("preview-reduced")?.addEventListener("click", previewReduced);
