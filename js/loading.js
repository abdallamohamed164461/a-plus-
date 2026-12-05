/**
 * js/loading.js - Runs the standalone startup splash and then opens sign-in.
 * Depends on js/config.js and js/core/splash.js.
 */

import { SPLASH_SESSION_STORAGE_KEY } from "./config.js";
import { STRINGS } from "./config/strings.js";
import { showSplash } from "./core/splash.js";

/** Shows the generic startup splash without loading or routing to a saved account. */
async function startLoadingRoute() {
  if (sessionStorage.getItem(SPLASH_SESSION_STORAGE_KEY) === "1") {
    window.location.replace("/index.html");
    return;
  }

  const completed = await showSplash({
    showUserName: false,
    steps: [
      {
        name: "checkingSession",
        target: 90,
        statusMessage: STRINGS.splash.steps.checkingSession,
        run: () => Promise.resolve(),
      },
    ],
  });
  if (completed) window.location.replace("/index.html");
}

startLoadingRoute();
