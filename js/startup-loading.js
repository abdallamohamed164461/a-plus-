/**
 * js/startup-loading.js - Routes a fresh browser session through the standalone splash page.
 * Depends on js/config.js.
 */

import { SPLASH_SESSION_STORAGE_KEY } from "./config.js";

/** Sends only the first page entry in a browser session to the startup splash. */
function routeFreshSessionThroughSplash() {
  if (sessionStorage.getItem(SPLASH_SESSION_STORAGE_KEY) === "1") return;
  window.location.replace("/loading/index.html");
}

routeFreshSessionThroughSplash();
