/* ==========================================================================
   js/core/splash.js - Shared session splash for login and role dashboards.
   Depends on js/api.js, js/config.js and js/config/strings.js.
   Exports showSplash, completeStep, failSplash and hideSplash.
   ========================================================================== */

import {
  BRANDING,
  LOGIN_ROUTE,
  SPLASH_SESSION_STORAGE_KEY,
} from "../config.js";
import { clearSession, getCurrentUser } from "../api.js";
import { STRINGS } from "../config/strings.js";

const splashState = {
  root: null,
  startedAt: 0,
  minimumDurationOverride: null,
  progress: 0,
  targetProgress: 0,
  progressFrame: null,
  timeoutId: null,
  stillWorkingId: null,
  steps: [],
  failed: false,
  previousOverflow: "",
  inertElements: [],
  resolveShow: null,
  visibilityHandler: null,
  pointerHandler: null,
};

/* ------------------------------------------------------------------------
   1. Shared motion token lookup
   ------------------------------------------------------------------------ */

/** Reads a CSS duration token and converts it to milliseconds. */
function readDurationToken(name) {
  const value = getComputedStyle(document.documentElement).getPropertyValue(name).trim();
  if (value.endsWith("ms")) return Number.parseFloat(value);
  if (value.endsWith("s")) return Number.parseFloat(value) * 1000;
  return 0;
}

/* ------------------------------------------------------------------------
   2. Splash markup
   ------------------------------------------------------------------------ */

/** Builds a generic heading or a signed-in user's personalized greeting. */
function buildWelcomeHeading(showUserName) {
  if (!showUserName) return STRINGS.splash.welcome;
  const user = getCurrentUser();
  if (!user?.full_name) return STRINGS.splash.welcome;
  const fullName = String(user.full_name).trim().replace(/^Dr\.?\s*/i, "");
  const displayName = user.role === "student"
    ? fullName
    : `${STRINGS.profile.doctorPrefix} ${fullName}`;
  return STRINGS.splash.welcomeBackName(displayName);
}

/** Creates heading words with staggered reveal animation. */
function createHeading(text) {
  const heading = document.createElement("h1");
  heading.className = "a-plus-splash__heading";
  text.split(" ").forEach((word, index, words) => {
    const span = document.createElement("span");
    span.className = "a-plus-splash__heading-word";
    span.style.setProperty("--word-index", String(index));
    span.textContent = `${word}${index < words.length - 1 ? " " : ""}`;
    if (word === "A" || word === "Plus") span.classList.add("a-plus-splash__heading-brand");
    heading.append(span);
  });
  return heading;
}

/** Builds the splash DOM with semantic status and the requested greeting mode. */
function createSplashMarkup(showUserName) {
  const root = document.createElement("section");
  root.className = "a-plus-splash";
  root.setAttribute("role", "status");
  root.setAttribute("aria-live", "polite");
  root.setAttribute("aria-busy", "true");

  const hiddenText = document.createElement("span");
  hiddenText.className = "a-plus-splash__sr-only";
  hiddenText.textContent = STRINGS.splash.visuallyHidden;

  const background = document.createElement("div");
  background.className = "a-plus-splash__background";

  ["one", "two", "three"].forEach((name) => {
    const blob = document.createElement("div");
    blob.className = `a-plus-splash__blob a-plus-splash__blob--${name}`;
    blob.dataset.parallax = name;
    background.append(blob);
  });

  const leftRipple = document.createElement("div");
  leftRipple.className = "a-plus-splash__ripple a-plus-splash__ripple--left";
  const rightRipple = document.createElement("div");
  rightRipple.className = "a-plus-splash__ripple a-plus-splash__ripple--right";
  const dotOne = document.createElement("div");
  dotOne.className = "a-plus-splash__dot a-plus-splash__dot--one";
  dotOne.dataset.parallax = "dot-one";
  const dotTwo = document.createElement("div");
  dotTwo.className = "a-plus-splash__dot a-plus-splash__dot--two";
  dotTwo.dataset.parallax = "dot-two";
  background.append(leftRipple, rightRipple, dotOne, dotTwo);

  ["one", "two", "three"].forEach((name) => {
    const snowflake = document.createElement("span");
    snowflake.className = `a-plus-splash__snowflake a-plus-splash__snowflake--${name}`;
    snowflake.textContent = name === "two" ? "❄" : "✦";
    background.append(snowflake);
  });

  const tagline = document.createElement("div");
  tagline.className = "a-plus-splash__tagline";
  STRINGS.splash.taglineWords.forEach((word, index) => {
    if (index > 0) {
      const separator = document.createElement("span");
      separator.className = "a-plus-splash__tagline-separator";
      separator.textContent = "·";
      tagline.append(separator);
    }
    const wordElement = document.createElement("span");
    wordElement.className = "a-plus-splash__tagline-word";
    wordElement.textContent = word;
    tagline.append(wordElement);
  });

  const center = document.createElement("main");
  center.className = "a-plus-splash__center";

  const logoWrap = document.createElement("div");
  logoWrap.className = "a-plus-splash__logo-wrap";
  const halo = document.createElement("div");
  halo.className = "a-plus-splash__halo";
  const logo = document.createElement("img");
  logo.className = "a-plus-splash__logo";
  logo.src = BRANDING.logoPath;
  logo.alt = "";
  logo.setAttribute("aria-hidden", "true");
  const glint = document.createElement("div");
  glint.className = "a-plus-splash__logo-glint";
  logoWrap.append(halo, logo, glint);

  const heading = createHeading(buildWelcomeHeading(showUserName));
  const status = document.createElement("p");
  status.className = "a-plus-splash__status";
  status.textContent = STRINGS.splash.steps.checkingSession;

  const progress = document.createElement("div");
  progress.className = "a-plus-splash__progress";
  progress.setAttribute("aria-hidden", "true");
  const progressFill = document.createElement("div");
  progressFill.className = "a-plus-splash__progress-fill";
  const progressHighlight = document.createElement("div");
  progressHighlight.className = "a-plus-splash__progress-highlight";
  progress.append(progressFill, progressHighlight);

  const error = document.createElement("div");
  error.className = "a-plus-splash__error";
  const errorMessage = document.createElement("p");
  errorMessage.className = "a-plus-splash__error-message";
  errorMessage.textContent = STRINGS.splash.errorMessage;
  const actions = document.createElement("div");
  actions.className = "a-plus-splash__actions";
  const retry = document.createElement("button");
  retry.type = "button";
  retry.className = "a-plus-splash__action a-plus-splash__action--primary";
  retry.textContent = STRINGS.splash.retry;
  const back = document.createElement("button");
  back.type = "button";
  back.className = "a-plus-splash__action";
  back.textContent = STRINGS.splash.backToSignIn;
  actions.append(retry, back);
  error.append(errorMessage, actions);

  center.append(logoWrap, heading, status, progress, error);
  root.append(hiddenText, background, tagline, center);
  return root;
}

/* ------------------------------------------------------------------------
   3. Progress and status
   ------------------------------------------------------------------------ */

/** Updates determinate progress through transform only and never backward. */
function animateProgress(target) {
  splashState.targetProgress = Math.max(splashState.progress, Math.min(target, 100));
  if (splashState.progressFrame) return;

  const tick = () => {
    const distance = splashState.targetProgress - splashState.progress;
    if (Math.abs(distance) < 0.35) {
      splashState.progress = splashState.targetProgress;
      splashState.progressFrame = null;
      updateProgress();
      return;
    }
    splashState.progress += distance * 0.08;
    updateProgress();
    splashState.progressFrame = requestAnimationFrame(tick);
  };
  splashState.progressFrame = requestAnimationFrame(tick);
}

/** Applies progress scale without changing layout. */
function updateProgress() {
  const fill = splashState.root?.querySelector(".a-plus-splash__progress-fill");
  if (fill) fill.style.transform = `scaleX(${splashState.progress / 100})`;
}

/** Cross-fades the real status message. */
function setStatus(message) {
  const status = splashState.root?.querySelector(".a-plus-splash__status");
  if (!status || status.textContent === message) return;
  status.classList.add("is-changing");
  setTimeout(() => {
    if (!splashState.root) return;
    status.textContent = message;
    status.classList.remove("is-changing");
  }, readDurationToken("--duration-splash-status"));
}

/* ------------------------------------------------------------------------
   4. Page lock, inert state and motion
   ------------------------------------------------------------------------ */

/** Locks scrolling and marks visible page regions inert. */
function lockPage() {
  splashState.previousOverflow = document.body.style.overflow;
  document.body.style.overflow = "hidden";
  document.body.classList.add("a-plus-splash-lock");
  document.querySelectorAll("#app-shell, #page-content, .page").forEach((element) => {
    splashState.inertElements.push(element);
    element.setAttribute("inert", "");
  });
}

/** Restores scrolling and inert state. */
function unlockPage() {
  document.body.style.overflow = splashState.previousOverflow;
  document.body.classList.remove("a-plus-splash-lock");
  splashState.inertElements.forEach((element) => element.removeAttribute("inert"));
  splashState.inertElements = [];
}

/** Pauses CSS loops while the tab is hidden. */
function bindVisibilityPause() {
  splashState.visibilityHandler = () => {
    splashState.root?.classList.toggle("is-paused", document.hidden);
  };
  document.addEventListener("visibilitychange", splashState.visibilityHandler);
}

/** Adds restrained pointer parallax on fine pointer devices. */
function bindPointerParallax() {
  if (!window.matchMedia("(pointer:fine)").matches) return;
  splashState.pointerHandler = (event) => {
    if (!splashState.root || document.hidden) return;
    const x = (event.clientX / window.innerWidth - 0.5) * 8;
    const y = (event.clientY / window.innerHeight - 0.5) * 8;
    splashState.root.querySelectorAll("[data-parallax]").forEach((element) => {
      const strength = element.dataset.parallax.startsWith("dot") ? 0.35 : 0.18;
      element.style.transform = `translate3d(${x * strength}px, ${y * strength}px, 0)`;
    });
  };
  window.addEventListener("pointermove", splashState.pointerHandler, { passive: true });
}

/** Removes listeners and pointer state after exit. */
function detachMotion() {
  if (splashState.visibilityHandler) {
    document.removeEventListener("visibilitychange", splashState.visibilityHandler);
  }
  if (splashState.pointerHandler) {
    window.removeEventListener("pointermove", splashState.pointerHandler);
  }
  splashState.visibilityHandler = null;
  splashState.pointerHandler = null;
}

/* ------------------------------------------------------------------------
   5. Error and public controls
   ------------------------------------------------------------------------ */

/** Binds Retry and Back to sign in actions. */
function bindErrorActions() {
  if (!splashState.root) return;
  const retry = splashState.root.querySelector(".a-plus-splash__action--primary");
  const back = splashState.root.querySelector(".a-plus-splash__action:not(.a-plus-splash__action--primary)");

  retry.addEventListener("click", async () => {
    splashState.failed = false;
    splashState.minimumDurationOverride = minimumDuration;
    splashState.progress = 0;
    splashState.targetProgress = 0;
    updateProgress();
    splashState.root.querySelector(".a-plus-splash__error")?.classList.remove("is-visible");
    splashState.root.querySelector(".a-plus-splash__status").hidden = false;
    splashState.root.querySelector(".a-plus-splash__progress").hidden = false;
    splashState.stillWorkingId = setTimeout(() => {
      setStatus(STRINGS.splash.steps.stillWorking);
    }, readDurationToken("--duration-splash-still-working"));
    splashState.timeoutId = setTimeout(() => {
      failSplash();
    }, readDurationToken("--duration-splash-timeout"));
    try {
      for (const step of splashState.steps) {
        if (step.statusMessage) setStatus(step.statusMessage);
        if (typeof step.run === "function") await step.run();
        completeStep(step.name);
      }
      await hideSplash();
    } catch (error) {
      failSplash();
    }
  });

  back.addEventListener("click", () => {
    clearSession();
    window.location.assign(LOGIN_ROUTE);
  });
}

/** Completes a named real loading step. */
export function completeStep(name) {
  if (!splashState.root) return;
  const step = splashState.steps.find((item) => item.name === name);
  if (!step) return;
  animateProgress(step.target);
  if (step.statusMessage) setStatus(step.statusMessage);
}

/** Shows a calm server error state. */
export function failSplash(reason = STRINGS.splash.errorMessage) {
  if (!splashState.root) return;
  splashState.failed = true;
  if (splashState.timeoutId) clearTimeout(splashState.timeoutId);
  if (splashState.stillWorkingId) clearTimeout(splashState.stillWorkingId);
  if (splashState.progressFrame) cancelAnimationFrame(splashState.progressFrame);
  splashState.progressFrame = null;
  const status = splashState.root.querySelector(".a-plus-splash__status");
  const progress = splashState.root.querySelector(".a-plus-splash__progress");
  const error = splashState.root.querySelector(".a-plus-splash__error");
  if (status) status.hidden = true;
  if (progress) progress.hidden = true;
  if (error) {
    error.querySelector(".a-plus-splash__error-message").textContent =
      reason || STRINGS.splash.errorMessage;
    error.classList.add("is-visible");
  }
  splashState.root.setAttribute("aria-busy", "false");
}

/** Waits for the minimum splash time, exits, removes the root and restores the page. */
export async function hideSplash() {
  if (!splashState.root || splashState.failed) return;
  setStatus(STRINGS.splash.steps.almostThere);
  animateProgress(100);
  const elapsed = performance.now() - splashState.startedAt;
  const minimumDuration = splashState.minimumDurationOverride
    ?? readDurationToken("--duration-splash-minimum");
  const remaining = Math.max(0, minimumDuration - elapsed);
  await new Promise((resolve) => setTimeout(resolve, remaining));
  if (!splashState.root) return;

  splashState.root.setAttribute("aria-busy", "false");
  splashState.root.classList.add("is-exiting");
  const logoWrap = splashState.root.querySelector(".a-plus-splash__logo-wrap");
  if (logoWrap) logoWrap.style.transform = "scale(1.04)";
  await new Promise((resolve) =>
    setTimeout(resolve, readDurationToken("--duration-splash-exit"))
  );

  if (splashState.timeoutId) clearTimeout(splashState.timeoutId);
  if (splashState.stillWorkingId) clearTimeout(splashState.stillWorkingId);
  detachMotion();
  unlockPage();
  document.body.classList.remove("a-plus-splash-reduced");
  splashState.root.remove();
  splashState.root = null;
  if (splashState.resolveShow) {
    splashState.resolveShow(true);
    splashState.resolveShow = null;
  }
}

/**
 * Runs loading steps and shows the splash once per browser session unless forced.
 * @param {{steps?: Array, force?: boolean, minimumDuration?: number|null, showUserName?: boolean}} options
 */
export function showSplash({
  steps = [],
  force = false,
  minimumDuration = null,
  showUserName = true,
} = {}) {
  if (!force) {
    if (sessionStorage.getItem(SPLASH_SESSION_STORAGE_KEY) === "1") {
      return Promise.resolve(false);
    }
  }
  if (splashState.root) return Promise.resolve(false);

  sessionStorage.setItem(SPLASH_SESSION_STORAGE_KEY, "1");
  splashState.failed = false;
  splashState.root = createSplashMarkup(showUserName);
  splashState.startedAt = performance.now();
  splashState.progress = 0;
  splashState.targetProgress = 0;
  splashState.steps = steps;
  document.body.append(splashState.root);
  lockPage();
  bindVisibilityPause();
  bindPointerParallax();
  bindErrorActions();

  if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
    document.body.classList.add("a-plus-splash-reduced");
  }
  requestAnimationFrame(() => splashState.root?.classList.add("is-visible"));
  animateProgress(4);

  splashState.stillWorkingId = setTimeout(() => {
    setStatus(STRINGS.splash.steps.stillWorking);
  }, readDurationToken("--duration-splash-still-working"));
  splashState.timeoutId = setTimeout(() => {
    failSplash();
  }, readDurationToken("--duration-splash-timeout"));

  return new Promise(async (resolve) => {
    splashState.resolveShow = resolve;
    try {
      for (const step of steps) {
        if (!splashState.root) return;
        if (step.statusMessage) setStatus(step.statusMessage);
        if (typeof step.run === "function") await step.run();
        completeStep(step.name);
      }
      if (splashState.timeoutId) clearTimeout(splashState.timeoutId);
      if (splashState.stillWorkingId) clearTimeout(splashState.stillWorkingId);
      await hideSplash();
    } catch (error) {
      failSplash();
      resolve(false);
    }
  });
}
