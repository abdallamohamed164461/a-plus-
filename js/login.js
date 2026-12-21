/**
 * login.js – UI logic of the login page.
 * Flow: validate input → call api.login → save session → redirect by role.
 */
import { login, saveSession, ApiError } from "./api.js";
import { API_BASE_URL, BRANDING, ROLE_ROUTES, STORAGE_KEYS, SPLASH_LOGIN_MINIMUM_MS } from "./config.js";
import { showSplash } from "./core/splash.js";
import { STRINGS } from "./config/strings.js";
import { getDashboardSummary, getProfile as getStudentProfile } from "./api/student-api.js";
import { getDoctorDashboardSummary, getDoctorProfile } from "./api/doctor-api.js";
import { getAdminDashboard, getAdminProfile } from "./api/admin-api.js";
import { getDeanOverview, getDeanProfile } from "./api/dean-api.js";

/* ---------- Falling snow effect onto the username field ---------- */
(function initSnow() {
  const canvas = document.getElementById("snow-canvas");
  const target = document.getElementById("identifier");
  if (!canvas || !target || window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;
  const ctx = canvas.getContext("2d");
  if (!ctx) return;

  let width = (canvas.width = window.innerWidth);
  let height = (canvas.height = window.innerHeight);
  window.addEventListener("resize", () => {
    width = canvas.width = window.innerWidth;
    height = canvas.height = window.innerHeight;
  });

  function spawnFlake(randomY) {
    const rect = target.getBoundingClientRect();
    const minX = rect.left;
    const spanX = Math.max(rect.width, 120);
    return {
      x: minX + Math.random() * spanX,
      y: randomY ? Math.random() * Math.max(rect.top, 40) : -6 - Math.random() * 24,
      r: 1.4 + Math.random() * 1.8,
      vy: 0.45 + Math.random() * 0.65,
      vx: (Math.random() - 0.5) * 0.25,
      alpha: 0.55 + Math.random() * 0.35,
    };
  }

  const flakes = Array.from({ length: 36 }, () => spawnFlake(true));

  function tick() {
    ctx.clearRect(0, 0, width, height);
    const rect = target.getBoundingClientRect();
    for (let i = 0; i < flakes.length; i++) {
      const f = flakes[i];
      f.y += f.vy;
      f.x += f.vx;
      if (f.y >= rect.top + 2) {
        flakes[i] = spawnFlake(false);
        continue;
      }
      ctx.beginPath();
      ctx.arc(f.x, f.y, f.r, 0, Math.PI * 2);
      ctx.fillStyle = `rgba(148, 163, 184, ${f.alpha})`;
      ctx.shadowColor = "rgba(226, 232, 240, 0.9)";
      ctx.shadowBlur = 4;
      ctx.fill();
    }
    requestAnimationFrame(tick);
  }
  requestAnimationFrame(tick);
})();
const form        = document.getElementById("login-form");
const identifier  = document.getElementById("identifier");
const password    = document.getElementById("password");
const remember    = document.getElementById("remember");
const submitBtn   = document.getElementById("submit-btn");
const toggleBtn   = document.getElementById("toggle-password");
const formError   = document.getElementById("form-error");

/** Applies the centralized brand logo path to the sign-in page. */
function mountBrandLogo() {
  const logo = document.querySelector("[data-brand-logo]");
  if (logo) {
    logo.src = BRANDING.logoPath;
    logo.alt = BRANDING.logoAlt;
  }
}

mountBrandLogo();

/** Creates real splash steps for the active role after successful login. */
function createLoginSplashSteps(role) {
  const profileStep = {
    name: "loadingProfile",
    target: 48,
    statusMessage: STRINGS.splash.steps.loadingProfile,
  };
  const dashboardStep = {
    name: "preparingDashboard",
    target: 90,
    statusMessage: STRINGS.splash.steps.preparingDashboard,
  };

  if (role === "student") {
    profileStep.run = getStudentProfile;
    dashboardStep.run = getDashboardSummary;
  } else if (role === "doctor") {
    profileStep.run = getDoctorProfile;
    dashboardStep.run = getDoctorDashboardSummary;
  } else if (role === "department_admin") {
    profileStep.run = getAdminProfile;
    dashboardStep.run = getAdminDashboard;
  } else {
    profileStep.run = getDeanProfile;
    dashboardStep.run = getDeanOverview;
  }

  return [
    { name: "checkingSession", target: 12, statusMessage: STRINGS.splash.steps.checkingSession, run: () => Promise.resolve() },
    profileStep,
    dashboardStep,
  ];
}

/* ---------- Restore Remember Me on page load ---------- */
// لو المستخدم كان محدد Remember me بنرجع الـ identifier والـ password والـ checkbox متعلم تلقائياً
const savedIdentifier = localStorage.getItem(STORAGE_KEYS.rememberedId);
const savedPassword   = localStorage.getItem(STORAGE_KEYS.rememberedPassword);

if (savedIdentifier) {
  identifier.value = savedIdentifier;
  remember.checked = true;
  if (savedPassword) {
    password.value = savedPassword;
  } else {
    password.focus();
  }
}


/* ---------- Messages (all user-facing text in one place) ---------- */
const MESSAGES = {
  identifierRequired: "Enter your email or university ID.",
  passwordRequired:   "Enter your password.",
  invalidCredentials: "The email/ID or password is incorrect. Check them and try again.",
  accountDisabled:    "This account is disabled. Contact your college administrator.",
  accountLocked:      "Too many failed attempts. Your account is locked for 4 hours.",
  network:            "Can't reach the server. Check your connection and try again.",
  unknown:            "Something went wrong. Try again in a moment.",
  unknownRole:        "Your account has no access level yet. Contact your college administrator.",
};

/* ---------- Small UI helpers ---------- */

/** Shows or clears the error under one input. Pass message=null to clear. */
function setFieldError(input, message) {
  const errorEl = document.getElementById(`${input.id}-error`);
  errorEl.textContent = message ?? "";
  errorEl.hidden = !message;
  input.setAttribute("aria-invalid", message ? "true" : "false");
}

/** Shows or clears the form-level error box. */
function setFormError(message) {
  formError.textContent = message ?? "";
  formError.hidden = !message;
}

/** Disables the button while the request runs, to prevent double submits. */
function setLoading(isLoading) {
  submitBtn.disabled = isLoading;
  submitBtn.textContent = isLoading ? "Signing in…" : "Sign in";
}

/* ---------- Validation ---------- */

/** Returns true if the form is valid; otherwise shows errors and focuses the first bad field. */
function validate() {
  const idMissing = identifier.value.trim() === "";
  const pwMissing = password.value === "";
  setFieldError(identifier, idMissing ? MESSAGES.identifierRequired : null);
  setFieldError(password,   pwMissing ? MESSAGES.passwordRequired   : null);
  if (idMissing) identifier.focus();
  else if (pwMissing) password.focus();
  return !idMissing && !pwMissing;
}

/** Turns any error into a message the user can act on. */
function messageFor(error) {
  if (!(error instanceof ApiError)) return MESSAGES.unknown;
  if (error.status === 401) return MESSAGES.invalidCredentials;
  if (error.status === 403) return MESSAGES.accountDisabled;
  if (error.status === 429) return error.message || MESSAGES.accountLocked;
  if (error.status === 0)   return MESSAGES.network;
  return MESSAGES.unknown;
}

/* ---------- Events ---------- */

/** Show/hide password – بيبدل بين أيقونة العين المفتوحة والمغلقة. */
toggleBtn.addEventListener("click", () => {
  const isHidden = password.type === "password";
  password.type = isHidden ? "text" : "password";

  // hidden attribute مش موثوق على SVG – بنستخدم style.display مباشرة
  document.getElementById("icon-show").style.display = isHidden ? "none" : "block";
  document.getElementById("icon-hide").style.display = isHidden ? "block" : "none";

  toggleBtn.setAttribute("aria-label", isHidden ? "Hide password" : "Show password");
});

/** Clear an input's error as soon as the user edits it. */
for (const input of [identifier, password]) {
  input.addEventListener("input", () => { setFieldError(input, null); setFormError(null); });
}

/** Main submit handler. */
form.addEventListener("submit", async (event) => {
  event.preventDefault();                 // stop the browser's default page reload
  setFormError(null);
  if (!validate()) return;

  setLoading(true);
  try {
    const session = await login(identifier.value.trim(), password.value);

    const target = ROLE_ROUTES[session.user.role];
    if (!target) { setFormError(MESSAGES.unknownRole); return; }   // role the frontend doesn't know

    // حفظ أو مسح بيانات الاعتماد (identifier & password) بناءً على خيار Remember me
    if (remember.checked) {
      localStorage.setItem(STORAGE_KEYS.rememberedId, identifier.value.trim());
      localStorage.setItem(STORAGE_KEYS.rememberedPassword, password.value);
    } else {
      localStorage.removeItem(STORAGE_KEYS.rememberedId);
      localStorage.removeItem(STORAGE_KEYS.rememberedPassword);
    }

    saveSession(session, remember.checked);
    const completed = await showSplash({
      force: true,
      minimumDuration: SPLASH_LOGIN_MINIMUM_MS,
      steps: createLoginSplashSteps(session.user.role),
    });
    if (completed) window.location.assign(target);
  } catch (error) {
    setFormError(messageFor(error));
    password.value = "";                  // never keep a failed password in the field
    password.focus();
  } finally {
    setLoading(false);
  }
});

/* ---------- Student Create Account (Register) & Auth Tabs ---------- */
const tabLogin          = document.getElementById("tab-login");
const tabRegister       = document.getElementById("tab-register");
const registerForm      = document.getElementById("register-form");
const registerError     = document.getElementById("register-error");
const registerSuccess   = document.getElementById("register-success");
const regName           = document.getElementById("reg-name");
const regEmail          = document.getElementById("reg-email");
const regPassword       = document.getElementById("reg-password");
const regConfirm        = document.getElementById("reg-confirm-password");
const registerBtn       = document.getElementById("register-btn");

function switchAuthTab(mode) {
  const isLogin = mode === "login";
  form.hidden = !isLogin;
  registerForm.hidden = isLogin;
  tabLogin.classList.toggle("is-active", isLogin);
  tabRegister.classList.toggle("is-active", !isLogin);
  tabLogin.setAttribute("aria-selected", String(isLogin));
  tabRegister.setAttribute("aria-selected", String(!isLogin));
  registerError.hidden = true;
  registerSuccess.hidden = true;
}

if (tabLogin && tabRegister && registerForm) {
  tabLogin.addEventListener("click", () => switchAuthTab("login"));
  tabRegister.addEventListener("click", () => switchAuthTab("register"));

  document.querySelectorAll(".reg-eye-toggle").forEach((btn) => {
    btn.addEventListener("click", () => {
      const targetInput = document.getElementById(btn.dataset.target);
      if (!targetInput) return;
      const isHidden = targetInput.type === "password";
      targetInput.type = isHidden ? "text" : "password";
      btn.setAttribute("aria-label", isHidden ? "Hide password" : "Show password");
    });
  });

  registerForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    registerError.hidden = true;
    registerSuccess.hidden = true;

    if (regPassword.value !== regConfirm.value) {
      registerError.textContent = "Passwords do not match.";
      registerError.hidden = false;
      regConfirm.focus();
      return;
    }

    registerBtn.disabled = true;
    registerBtn.textContent = "Creating...";
    try {
      const res = await fetch(`${API_BASE_URL}/auth/register`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          full_name: regName.value.trim(),
          email: regEmail.value.trim(),
          password: regPassword.value,
        }),
      });
      const data = await res.json();
      if (!res.ok) {
        const detail = data.detail;
        const msg = (typeof detail === "string" ? detail : detail?.message) || data.message || "Registration failed.";
        registerError.textContent = msg;
        registerError.hidden = false;
        return;
      }
      identifier.value = regEmail.value.trim();
      regPassword.value = "";
      regConfirm.value = "";
      switchAuthTab("login");
      setFormError(null);
      password.focus();
    } catch {
      registerError.textContent = MESSAGES.network;
      registerError.hidden = false;
    } finally {
      registerBtn.disabled = false;
      registerBtn.textContent = "Create student account";
    }
  });
}
