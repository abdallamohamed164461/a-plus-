/** Department doctor directory backed by existing admin APIs. */
import { createAdminDoctor, deactivateAdminDoctor, getAdminCourses, getAdminDoctors, reactivateAdminDoctor, updateAdminDoctor, updateAdminCourse } from "../api/admin-api.js";
import { createDataTable } from "../components/data-table.js";
import { confirmDialog } from "../components/dialog.js";
import { createErrorState } from "../components/error-state.js";
import { createFormField, showFieldErrors } from "../components/form-field.js";
import { createSkeleton } from "../components/skeleton.js";
import { createStatusDot } from "../components/status-dot.js";
import { showToast } from "../components/toast.js";
import { initAdminPage, setPageTitle } from "../core/layout.js";

const root = document.getElementById("page-content");
let doctors = [];
let courses = [];
let searchTerm = "";
let courseFilter = "";
let statusFilter = "";
let resultsContainer = null;

async function start() {
  initAdminPage("doctors");
  if (!root || !document.querySelector(".app-shell")) return;
  setPageTitle("Doctors");
  root.append(createSkeleton({ lines: 7 }));
  await load();
}

async function load() {
  try {
    [doctors, courses] = await Promise.all([
      getAdminDoctors(searchTerm, courseFilter, statusFilter),
      getAdminCourses(),
    ]);
    render();
  } catch (error) {
    root.replaceChildren(createErrorState(error.message || "Doctors could not be loaded.", load));
  }
}

function render() {
  root.replaceChildren();
  const page = document.createElement("section");
  page.className = "page-stack";
  const head = document.createElement("div");
  head.className = "course-work-row";
  const title = document.createElement("h2");
  title.textContent = "Doctors";
  head.append(title, button("Add doctor", "btn btn-primary", () => openForm()));
  page.append(head, createFilters());
  resultsContainer = document.createElement("div");
  resultsContainer.className = "page-stack";
  page.append(resultsContainer);
  renderResults();
  root.append(page);
}

function createFilters() {
  const form = document.createElement("div");
  form.className = "todo-form-grid";
  const search = createFormField({ label: "Search", name: "search" });
  const searchInput = search.querySelector("input");
  searchInput.placeholder = "Search by name, email, or university ID";
  searchInput.value = searchTerm;
  searchInput.addEventListener("input", () => {
    searchTerm = searchInput.value;
    renderResults();
  });
  const course = createFormField({
    label: "Course",
    name: "course",
    options: [{ value: "", text: "All courses" }, ...courses.map((item) => ({ value: item.id, text: `${item.code} - ${item.title}` }))],
  });
  const courseSelect = course.querySelector("select");
  courseSelect.value = courseFilter;
  courseSelect.addEventListener("change", async () => {
    courseFilter = courseSelect.value;
    await load();
  });
  const status = createFormField({
    label: "Status",
    name: "status",
    options: [{ value: "", text: "All statuses" }, { value: "active", text: "Active" }, { value: "disabled", text: "Deactivated" }],
  });
  const statusSelect = status.querySelector("select");
  statusSelect.value = statusFilter;
  statusSelect.addEventListener("change", async () => {
    statusFilter = statusSelect.value;
    await load();
  });
  form.append(search, course, status);
  return form;
}

function renderResults() {
  if (!resultsContainer) return;
  const query = searchTerm.trim().toLowerCase();
  const visible = doctors.filter((doctor) =>
    !query || [doctor.full_name, doctor.email, doctor.university_id].some((value) =>
      String(value ?? "").toLowerCase().includes(query)
    )
  );
  resultsContainer.replaceChildren();
  resultsContainer.append(createDataTable({
    label: "Faculty doctors",
    emptyMessage: "No doctors match the selected filters.",
    rows: visible,
    columns: [
      { key: "full_name", label: "Name" },
      { key: "email", label: "Email" },
      { key: "courses", label: "Courses", render: (row) => row.courses.map((course) => course.code).join(", ") || "-" },
      { key: "status", label: "Status", render: (row) => createStatusDot(row.disabled ? "Deactivated" : "Active", row.disabled ? "warning" : "success") },
      { key: "actions", label: "Actions", render: actions },
    ],
  }));
}

function button(label, className, fn) {
  const element = document.createElement("button");
  element.type = "button";
  element.className = className;
  element.textContent = label;
  element.addEventListener("click", fn);
  return element;
}

function actions(doctor) {
  const box = document.createElement("div");
  box.className = "todo-actions";
  if (!doctor.is_external) {
    box.append(
      button("Edit", "btn btn-secondary", () => openForm(doctor)),
      button(doctor.disabled ? "Reactivate" : "Deactivate", "btn btn-secondary", () => toggle(doctor)),
    );
  }
  box.append(button("Assign courses", "btn btn-secondary", () => assign(doctor)));
  return box;
}

function openForm(doctor) {
  const dialog = document.createElement("dialog");
  dialog.className = "confirm-dialog";
  const form = document.createElement("form");
  form.className = "confirm-dialog__form";
  const heading = document.createElement("h2");
  heading.textContent = doctor ? "Edit doctor" : "Add doctor";
  const fields = [
    createFormField({ label: "Full name", name: "full_name", required: true }),
    createFormField({ label: "Email", name: "email", type: "email", required: true }),
    createFormField({ label: "University ID", name: "university_id", required: true }),
  ];
  fields.forEach((field) => {
    const input = field.querySelector("input");
    if (doctor) input.value = doctor[input.name] || "";
  });
  const message = document.createElement("p");
  message.className = "form-message";
  message.hidden = true;
  const save = Object.assign(document.createElement("button"), { type: "submit", className: "btn btn-primary", textContent: "Save" });
  const cancel = button("Cancel", "btn btn-secondary", () => dialog.close());
  const actionsRow = document.createElement("div");
  actionsRow.className = "dialog-actions";
  actionsRow.append(cancel, save);
  form.append(heading, ...fields, message, actionsRow);
  dialog.append(form);
  document.body.append(dialog);
  dialog.showModal();
  dialog.addEventListener("close", () => dialog.remove(), { once: true });
  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    try {
      const data = Object.fromEntries(new FormData(form));
      const result = doctor ? await updateAdminDoctor(doctor.id, data) : await createAdminDoctor(data);
      dialog.close();
      showToast("Doctor saved.", { kind: "success" });
      if (!doctor) password(result.temp_password);
      await load();
    } catch (error) {
      showFieldErrors(form, error, message);
    }
  });
}

function password(value) {
  const dialog = document.createElement("dialog");
  dialog.className = "confirm-dialog";
  const form = document.createElement("form");
  form.method = "dialog";
  form.className = "confirm-dialog__form";
  const heading = document.createElement("h2");
  heading.textContent = "Temporary password";
  const note = document.createElement("p");
  note.textContent = "Copy this password now. It will not be shown again.";
  const code = document.createElement("code");
  code.textContent = value;
  const copy = button("Copy password", "btn btn-secondary", async () => {
    await navigator.clipboard?.writeText(value);
    showToast("Temporary password copied.", { kind: "success" });
  });
  const close = Object.assign(document.createElement("button"), { className: "btn btn-primary", textContent: "Close" });
  form.append(heading, note, code, copy, close);
  dialog.append(form);
  document.body.append(dialog);
  dialog.showModal();
  dialog.addEventListener("close", () => dialog.remove(), { once: true });
}

async function toggle(doctor) {
  if (!await confirmDialog({
    title: doctor.disabled ? "Reactivate doctor?" : "Deactivate doctor?",
    message: doctor.disabled ? "This doctor can sign in again." : "This doctor cannot sign in until reactivated.",
  })) return;
  try {
    doctor.disabled ? await reactivateAdminDoctor(doctor.id) : await deactivateAdminDoctor(doctor.id);
    await load();
  } catch (error) {
    showToast(error.message, { kind: "error" });
  }
}

function assign(doctor) {
  const dialog = document.createElement("dialog");
  dialog.className = "confirm-dialog";
  const form = document.createElement("form");
  form.className = "confirm-dialog__form";
  const heading = document.createElement("h2");
  heading.textContent = `Assign courses: ${doctor.full_name}`;
  const actionsRow = document.createElement("div");
  actionsRow.className = "dialog-actions";
  courses.forEach((course) => {
    const label = document.createElement("label");
    const check = document.createElement("input");
    check.type = "checkbox";
    check.value = course.id;
    check.checked = course.doctor_id === doctor.id;
    label.append(check, document.createTextNode(` ${course.code} - ${course.title}`));
    form.append(label);
  });
  const cancel = button("Cancel", "btn btn-secondary", () => dialog.close());
  const save = Object.assign(document.createElement("button"), { className: "btn btn-primary", textContent: "Save", type: "submit" });
  actionsRow.append(cancel, save);
  form.append(heading, actionsRow);
  dialog.append(form);
  document.body.append(dialog);
  dialog.showModal();
  dialog.addEventListener("close", () => dialog.remove(), { once: true });
  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    try {
      for (const course of courses) {
        const checked = form.querySelector(`input[value="${course.id}"]`).checked;
        if (checked && course.doctor_id !== doctor.id) await updateAdminCourse(course.id, { doctor_id: doctor.id });
      }
      dialog.close();
      await load();
    } catch (error) {
      showToast(error.message, { kind: "error" });
    }
  });
}

start();
