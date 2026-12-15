/**
 * js/doctor/assignments.js – Doctor assignment creation and course assignment list.
 * Depends on: doctor API, shared layout, and shared UI components.
 */

import { createDoctorAssignment, getDoctorAssignments, getDoctorCourses, updateDoctorAssignment } from "../api/doctor-api.js";
import { initDoctorPage } from "../core/layout.js";
import { STRINGS } from "../config/strings.js";
import { createFormField, showFieldErrors } from "../components/form-field.js";
import { createEmptyState } from "../components/empty-state.js";
import { createErrorState } from "../components/error-state.js";
import { createSkeleton } from "../components/skeleton.js";
import { createStatusDot } from "../components/status-dot.js";
import { formatDate } from "../components/date-format.js";
import { showToast } from "../components/toast.js";

const root = document.getElementById("page-content");
let assignments = [];
let courses = [];
let selectedCourseId = "";
let editingAssignmentId = "";

/** Mounts the doctor's shell and loads their courses and assignments. */
async function start() {
  initDoctorPage("assignments");
  if (!root || !document.querySelector(".app-shell")) return;
  root.append(createSkeleton({ label: STRINGS.shared.loading }));
  await loadAssignments();
}

/** Loads both required list resources and keeps API errors visible with retry. */
async function loadAssignments() {
  try {
    [assignments, courses] = await Promise.all([getDoctorAssignments(), getDoctorCourses()]);
    renderAssignments();
  } catch (error) {
    root.replaceChildren(createErrorState(error.message || STRINGS.shared.loadError, loadAssignments));
  }
}

/** Renders the creation form and only assignments owned by the current doctor. */
function renderAssignments() {
  root.replaceChildren();
  const page = document.createElement("section");
  page.className = "page-stack";
  const form = createAssignmentForm();
  const filter = createFormField({
    label: STRINGS.assignments.courseId,
    name: "course",
    options: [
      { value: "", text: "All courses" },
      ...courses.map((course) => ({ value: course.id, text: `${course.code} — ${course.title}` })),
    ],
  });
  const select = filter.querySelector("select");
  select.value = selectedCourseId;
  select.addEventListener("change", () => {
    selectedCourseId = select.value;
    renderAssignments();
  });
  const list = document.createElement("div");
  list.className = "card-list assignment-card-list";
  const visible = assignments.filter((assignment) => !selectedCourseId || assignment.course_id === selectedCourseId);
  if (!visible.length) list.append(createEmptyState(STRINGS.assignments.noCourseAssignments));
  visible.forEach((assignment, index) => list.append(createAssignmentCard(assignment, index)));
  page.append(form, filter, list);
  root.append(page);
}

/** Creates the validated assignment form with courses restricted by the API. */
function createAssignmentForm() {
  const form = document.createElement("form");
  form.className = "card page-stack";
  const heading = document.createElement("h2");
  heading.textContent = STRINGS.assignments.createFormTitle;
  const courseField = createFormField({
    label: STRINGS.assignments.courseId,
    name: "course_id",
    required: true,
    options: [
      { value: "", text: STRINGS.assignments.courseSelectPrompt },
      ...courses.map((course) => ({ value: course.id, text: `${course.code} — ${course.title}` })),
    ],
  });
  const titleField = createFormField({ label: STRINGS.assignments.title, name: "title", required: true });
  const descriptionField = createFormField({ label: STRINGS.assignments.description, name: "description", multiline: true });
  descriptionField.querySelector("textarea").placeholder = STRINGS.assignments.descriptionPlaceholder;
  const refSolutionField = createFormField({ label: "Reference Solution (Model Answer – AI/Doctor only)", name: "reference_solution", multiline: true });
  refSolutionField.querySelector("textarea").placeholder = "Enter the model answer used by AI to evaluate student submissions (hidden from students)...";
  const dueField = createFormField({ label: STRINGS.assignments.dueDate, name: "due_date", type: "datetime-local", required: true });
  const gradeField = createFormField({ label: STRINGS.assignments.maxGrade, name: "max_grade", type: "number", required: true });
  gradeField.querySelector("input").min = "1";
  gradeField.querySelector("input").step = "1";
  gradeField.querySelector("input").value = "20";
  const error = createFormMessage();
  const submit = document.createElement("button");
  submit.type = "submit";
  submit.className = "btn btn-primary";
  submit.textContent = STRINGS.assignments.create;
  form.append(heading, courseField, titleField, descriptionField, refSolutionField, dueField, gradeField, error, submit);
  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    const data = new FormData(form);
    submit.disabled = true;
    try {
      await createDoctorAssignment({
        course_id: String(data.get("course_id")),
        title: String(data.get("title")),
        description: String(data.get("description")),
        reference_solution: String(data.get("reference_solution") || "").trim() || null,
        due_date: new Date(String(data.get("due_date"))).toISOString(),
        max_grade: Number(data.get("max_grade")),
      });
      showToast(STRINGS.assignments.assignmentCreated, { kind: "success" });
      await loadAssignments();
    } catch (requestError) {
      showFieldErrors(form, requestError, error);
      submit.disabled = false;
    }
  });
  return form;
}

/** Creates an assignment summary and a link to its submission and grading panel. */
function createAssignmentCard(assignment, index) {
  const card = document.createElement("article");
  card.className = "card assignment-card stagger";
  const heading = document.createElement("div");
  heading.className = "assignment-card__header";
  const title = document.createElement("h3");
  title.className = "assignment-card__title";
  title.textContent = assignment.title;
  const status = createStatusDot(`${assignment.pending_submissions} ${STRINGS.assignments.pendingCount}`,
    assignment.pending_submissions ? "warning" : "success");
  heading.append(title, status);
  const meta = document.createElement("div");
  meta.className = "assignment-card__meta";
  const course = courses.find((item) => item.id === assignment.course_id);
  const courseMark = document.createElement("span");
  courseMark.className = `course-mark course-color-${(index % 6) + 1}`;
  courseMark.textContent = assignment.course_code;
  const due = document.createElement("span");
  const date = formatDate(assignment.due_date);
  due.textContent = `${STRINGS.assignments.due}: ${date.absolute} (${date.relative})`;
  meta.append(courseMark, due);
  const counts = document.createElement("p");
  counts.className = "tabular-nums";
  counts.textContent = `${STRINGS.assignments.submittedCount}: ${assignment.total_submissions} / ${course?.enrolled_count ?? 0} · ${STRINGS.assignments.gradedCount}: ${assignment.graded_submissions}`;
  const link = document.createElement("a");
  link.className = "btn btn-secondary";
  link.href = `assignment.html?id=${encodeURIComponent(assignment.id)}`;
  link.textContent = STRINGS.assignments.openSubmissions;
  const edit = document.createElement("button");
  edit.type = "button";
  edit.className = "btn btn-secondary";
  edit.textContent = STRINGS.assignments.edit;
  edit.addEventListener("click", () => {
    editingAssignmentId = assignment.id;
    renderAssignments();
  });
  card.append(heading, meta, counts, link, edit);
  if (editingAssignmentId === assignment.id) {
    card.append(createAssignmentEditForm(assignment));
  }
  return card;
}

/** Creates an inline form for editing a published assignment. */
function createAssignmentEditForm(assignment) {
  const form = document.createElement("form");
  form.className = "card page-stack";
  const heading = document.createElement("h3");
  heading.textContent = STRINGS.assignments.edit;
  const titleField = createFormField({ label: STRINGS.assignments.title, name: "title", required: true });
  titleField.querySelector("input").value = assignment.title;
  const descriptionField = createFormField({ label: STRINGS.assignments.description, name: "description", multiline: true });
  descriptionField.querySelector("textarea").value = assignment.description || "";
  const solutionField = createFormField({ label: "Reference Solution (Model Answer – AI/Doctor only)", name: "reference_solution", multiline: true });
  solutionField.querySelector("textarea").value = assignment.reference_solution || "";
  const dueField = createFormField({ label: STRINGS.assignments.dueDate, name: "due_date", type: "datetime-local", required: true });
  dueField.querySelector("input").value = toLocalDateTime(new Date(assignment.due_date));
  const gradeField = createFormField({ label: STRINGS.assignments.maxGrade, name: "max_grade", type: "number", required: true });
  gradeField.querySelector("input").min = "1";
  gradeField.querySelector("input").step = "1";
  gradeField.querySelector("input").value = String(assignment.max_grade);
  const error = createFormMessage();
  const submit = document.createElement("button");
  submit.type = "submit";
  submit.className = "btn btn-primary";
  submit.textContent = STRINGS.assignments.saveChanges;
  const cancel = document.createElement("button");
  cancel.type = "button";
  cancel.className = "btn btn-secondary";
  cancel.textContent = STRINGS.assignments.cancelEdit;
  cancel.addEventListener("click", () => {
    editingAssignmentId = "";
    renderAssignments();
  });
  form.append(heading, titleField, descriptionField, solutionField, dueField, gradeField, error, submit, cancel);
  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    const data = new FormData(form);
    submit.disabled = true;
    try {
      await updateDoctorAssignment(assignment.id, {
        title: String(data.get("title")).trim(),
        description: String(data.get("description")),
        reference_solution: String(data.get("reference_solution") || ""),
        due_date: new Date(String(data.get("due_date"))).toISOString(),
        max_grade: Number(data.get("max_grade")),
      });
      editingAssignmentId = "";
      showToast(STRINGS.assignments.updated, { kind: "success" });
      await loadAssignments();
    } catch (requestError) {
      showFieldErrors(form, requestError, error);
      submit.disabled = false;
    }
  });
  return form;
}

/** Creates a hidden form-level validation message for unmapped API errors. */
function createFormMessage() {
  const message = document.createElement("p");
  message.className = "form-message";
  message.hidden = true;
  return message;
}

/** Converts a date into the local datetime-local control's value format. */
function toLocalDateTime(date) {
  const offset = date.getTimezoneOffset() * 60_000;
  return new Date(date.getTime() - offset).toISOString().slice(0, 16);
}

start();
