/**
 * js/doctor/attendance.js – Doctor attendance roster, recording, and history.
 * Depends on: doctor API, business-rule configuration, and shared UI components.
 */

import { createDoctorLecture, getDoctorAttendanceSessions, getDoctorCourse, getDoctorCourses, getDoctorStudents, recordAttendanceSession, updateAttendanceSession, updateDoctorLecture } from "../api/doctor-api.js";
import { initDoctorPage } from "../core/layout.js";
import { ABSENCE_WARNING_THRESHOLD } from "../config.js";
import { STRINGS } from "../config/strings.js";
import { createDataTable } from "../components/data-table.js";
import { createEmptyState } from "../components/empty-state.js";
import { createErrorState } from "../components/error-state.js";
import { createFormField, showFieldErrors } from "../components/form-field.js";
import { createSkeleton } from "../components/skeleton.js";
import { createStatusDot } from "../components/status-dot.js";
import { confirmDialog } from "../components/dialog.js";
import { showToast } from "../components/toast.js";
import { deleteAttendanceSession } from "../api/doctor-api.js";

const root = document.getElementById("page-content");
let courses = [];
let sessions = [];
let roster = [];
let selectedCourseId = "";
let selectedHistoryCourseId = "";
let selectedStatuses = new Map();
let lectures = [];
let selectedLectureId = "";
let formNotice = "";

/** Mounts the page and loads doctor-owned courses and attendance history. */
async function start() {
  initDoctorPage("attendance");
  if (!root || !document.querySelector(".app-shell")) return;
  root.append(createSkeleton({ label: STRINGS.shared.loading }));
  await loadAttendance();
}

/** Loads all required data and initializes a roster for the first available course. */
async function loadAttendance() {
  try {
    [courses, sessions] = await Promise.all([getDoctorCourses(), getDoctorAttendanceSessions()]);
    selectedCourseId ||= courses[0]?.id || "";
    if (selectedCourseId) await loadCourseData(selectedCourseId);
    renderAttendance();
  } catch (error) {
    root.replaceChildren(createErrorState(error.message || STRINGS.attendance.loadError, loadAttendance));
  }
}

/** Loads the selected course's enrolled roster and defaults statuses to present. */
async function loadRoster(courseId) {
  roster = await getDoctorStudents(courseId);
  selectedStatuses = new Map(roster.map((student) => [student.student_id, "present"]));
}

/** Loads lectures and picks the first unrecorded lecture as the default session target. */
async function loadCourseData(courseId) {
  if (!courseId) {
    lectures = [];
    selectedLectureId = "";
    roster = [];
    selectedStatuses = new Map();
    return;
  }
  const course = await getDoctorCourse(courseId);
  lectures = [...(course.lectures || [])].sort((a, b) => a.number - b.number);
  const recordedLectureIds = new Set(
    sessions
      .filter((session) => session.course_id === courseId && session.lecture_id)
      .map((session) => session.lecture_id)
  );
  const nextLecture = lectures.find((lecture) => !recordedLectureIds.has(lecture.id));
  selectedLectureId = nextLecture?.id || "";
  await loadRoster(courseId);
}

/** Renders course/session controls, roster status buttons, and the session table. */
function renderAttendance() {
  root.replaceChildren();
  const page = document.createElement("section");
  page.className = "page-stack";
  const heading = document.createElement("h2");
  heading.textContent = STRINGS.attendance.title;
  page.append(heading);
  page.append(createAttendanceForm());
  const historyTitle = document.createElement("h3");
  historyTitle.textContent = STRINGS.attendance.history;
  const historyFilter = createFormField({
    label: STRINGS.attendance.course,
    name: "history_course",
    options: [
      { value: "", text: "All courses" },
      ...courses.map((course) => ({ value: course.id, text: `${course.code} — ${course.title}` })),
    ],
  });
  const historySelect = historyFilter.querySelector("select");
  historySelect.value = selectedHistoryCourseId;
  historySelect.addEventListener("change", () => {
    selectedHistoryCourseId = historySelect.value;
    renderAttendance();
  });
  const historyRows = sessions.filter((session) => !selectedHistoryCourseId || session.course_id === selectedHistoryCourseId);
  const table = createDataTable({
    label: STRINGS.attendance.history,
    emptyMessage: STRINGS.attendance.noHistory,
    rows: historyRows,
    columns: [
      { key: "course_code", label: STRINGS.attendance.course },
      { key: "lecture_title", label: STRINGS.attendance.lecture, render: (row) => row.lecture_number ? `Lec ${row.lecture_number}${row.lecture_title ? ` — ${row.lecture_title}` : ""}` : STRINGS.attendance.lecture },
      { key: "date", label: STRINGS.attendance.date },
      { key: "present_count", label: STRINGS.attendance.present },
      { key: "absent_count", label: STRINGS.attendance.absent },
      { key: "total", label: STRINGS.attendance.sessions },
      { key: "actions", label: "Actions", render: (row) => {
        const actions = document.createElement("div");
        actions.className = "todo-actions";
        const edit = document.createElement("button");
        edit.type = "button";
        edit.className = "btn btn-secondary";
        edit.textContent = "Edit";
        edit.addEventListener("click", () => openEditAttendanceDialog(row));
        const remove = document.createElement("button");
        remove.type = "button";
        remove.className = "btn btn-secondary";
        remove.textContent = "Delete";
        remove.addEventListener("click", () => removeAttendanceSession(row));
        actions.append(edit, remove);
        return actions;
      } },
    ],
  });
  page.append(historyTitle, historyFilter, table);
  root.append(page);
}

/** Builds the roster submission form and exposes threshold warning feedback. */
function createAttendanceForm() {
  const form = document.createElement("form");
  form.className = "card page-stack";
  const title = document.createElement("h3");
  title.textContent = STRINGS.attendance.roster;
  const courseField = createFormField({
    label: STRINGS.attendance.course,
    name: "course_id",
    required: true,
    options: [
      { value: "", text: STRINGS.attendance.selectCourse },
      ...courses.map((course) => ({ value: course.id, text: `${course.code} — ${course.title}` })),
    ],
  });
  const courseSelect = courseField.querySelector("select");
  courseSelect.value = selectedCourseId;
  courseSelect.addEventListener("change", async () => {
    selectedCourseId = courseSelect.value;
    try {
      await loadCourseData(selectedCourseId);
      formNotice = "";
      renderAttendance();
    } catch (error) {
      root.replaceChildren(createErrorState(error.message || STRINGS.attendance.loadError, loadAttendance));
    }
  });
  const dateField = createFormField({ label: STRINGS.attendance.date, name: "date", type: "date", required: true });
  dateField.querySelector("input").value = todayDate();
  const lectureField = createFormField({
    label: STRINGS.attendance.lecture,
    name: "lecture_id",
    required: true,
    options: [
      { value: "", text: "Select lecture" },
      ...lectures.map((lecture) => ({
        value: lecture.id,
        text: `Lec ${lecture.number}${lecture.title ? ` — ${lecture.title}` : ""}`,
      })),
    ],
  });
  const lectureSelect = lectureField.querySelector("select");
  lectureSelect.value = selectedLectureId;
  const selectedLecture = lectures.find((lecture) => lecture.id === selectedLectureId);
  const lectureNameField = createFormField({
    label: "Lecture name",
    name: "lecture_name",
  });
  const lectureNameInput = lectureNameField.querySelector("input");
  lectureNameInput.value = selectedLecture?.title || "";
  lectureNameInput.disabled = !selectedLectureId;
  const saveLectureName = document.createElement("button");
  saveLectureName.type = "button";
  saveLectureName.className = "btn btn-secondary";
  saveLectureName.textContent = "Save lecture name";
  saveLectureName.disabled = !selectedLectureId;
  saveLectureName.addEventListener("click", async () => {
    const name = lectureNameInput.value.trim();
    if (!name || !selectedLectureId) return;
    try {
      const updated = await updateDoctorLecture(selectedLectureId, { title: name });
      lectures = lectures.map((lecture) =>
        lecture.id === selectedLectureId ? { ...lecture, title: updated.title } : lecture
      );
      const selectedOption = [...lectureSelect.options].find((option) => option.value === selectedLectureId);
      if (selectedOption) selectedOption.textContent = `Lec ${selectedLecture?.number}${name ? ` — ${name}` : ""}`;
      sessions = await getDoctorAttendanceSessions();
      showToast("Lecture name updated.", { kind: "success" });
      renderAttendance();
    } catch (error) {
      showToast(error.message || "Could not update lecture name.", { kind: "error" });
    }
  });
  lectureSelect.addEventListener("change", () => {
    selectedLectureId = lectureSelect.value;
    const lecture = lectures.find((item) => item.id === selectedLectureId);
    lectureNameInput.value = lecture?.title || "";
    lectureNameInput.disabled = !lecture;
    saveLectureName.disabled = !lecture;
  });
  const addLecture = document.createElement("button");
  addLecture.type = "button";
  addLecture.className = "btn btn-secondary";
  addLecture.textContent = "Add new lecture";
  addLecture.disabled = !selectedCourseId;
  addLecture.addEventListener("click", () => openAddLectureDialog());
  const rosterList = document.createElement("div");
  rosterList.className = "attendance-roster";
  if (!selectedCourseId) rosterList.append(createEmptyState(STRINGS.attendance.noCourse));
  else if (!roster.length) rosterList.append(createEmptyState(STRINGS.attendance.noStudents));
  roster.forEach((student) => rosterList.append(createRosterRow(student)));
  const warning = document.createElement("p");
  warning.className = "attendance-warning-note";
  warning.setAttribute("role", "status");
  warning.textContent = formNotice;
  warning.hidden = !formNotice;
  const error = document.createElement("p");
  error.className = "form-message";
  error.hidden = true;
  const submit = document.createElement("button");
  submit.type = "submit";
  submit.className = "btn btn-primary";
  submit.textContent = STRINGS.attendance.save;
  form.append(title, courseField, lectureField, lectureNameField, saveLectureName, addLecture, dateField, rosterList, warning, error, submit);
  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    const date = String(new FormData(form).get("date"));
    const warningRecipients = roster.filter((student) =>
      selectedStatuses.get(student.student_id) === "absent"
      && student.absences_count + 1 === ABSENCE_WARNING_THRESHOLD
    );
    submit.disabled = true;
    try {
      await recordAttendanceSession({
        course_id: selectedCourseId,
        lecture_id: selectedLectureId || undefined,
        date,
        method: "manual",
        records: roster.map((student) => ({
          student_id: student.student_id,
          status: selectedStatuses.get(student.student_id),
        })),
      });
      sessions = await getDoctorAttendanceSessions();
      formNotice = warningRecipients.length
        ? `${STRINGS.attendance.warningSent} ${warningRecipients.map((student) => student.name).join(", ")}.`
        : "";
      showToast(STRINGS.attendance.saved, { kind: "success" });
      renderAttendance();
    } catch (requestError) {
      showFieldErrors(form, requestError, error);
      submit.disabled = false;
    }
  });
  return form;
}

/** Creates the next sequential lecture for the selected course. */
function openAddLectureDialog() {
  if (!selectedCourseId) return;
  const dialog = document.createElement("dialog");
  dialog.className = "confirm-dialog";
  const form = document.createElement("form");
  form.className = "confirm-dialog__form";
  const heading = document.createElement("h2");
  heading.textContent = "Add new lecture";
  const nextNumber = lectures.length
    ? Math.max(...lectures.map((lecture) => lecture.number)) + 1
    : 1;
  const titleField = createFormField({
    label: STRINGS.attendance.lecture,
    name: "title",
    required: true,
  });
  titleField.querySelector("input").value = `Lec ${nextNumber}`;
  const dateField = createFormField({
    label: STRINGS.attendance.date,
    name: "date",
    type: "date",
    required: true,
  });
  dateField.querySelector("input").value = todayDate();
  const message = document.createElement("p");
  message.className = "form-message";
  message.hidden = true;
  const actions = document.createElement("div");
  actions.className = "dialog-actions";
  const cancel = document.createElement("button");
  cancel.type = "button";
  cancel.className = "btn btn-secondary";
  cancel.textContent = STRINGS.dialog.cancel;
  cancel.addEventListener("click", () => dialog.close());
  const save = document.createElement("button");
  save.type = "submit";
  save.className = "btn btn-primary";
  save.textContent = "Add lecture";
  actions.append(cancel, save);
  form.append(heading, titleField, dateField, message, actions);
  dialog.append(form);
  document.body.append(dialog);
  dialog.showModal();
  dialog.addEventListener("close", () => dialog.remove(), { once: true });
  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    save.disabled = true;
    const data = new FormData(form);
    try {
      const lecture = await createDoctorLecture({
        course_id: selectedCourseId,
        number: nextNumber,
        title: String(data.get("title")).trim(),
        date: String(data.get("date")),
      });
      lectures = [...lectures, lecture].sort((a, b) => a.number - b.number);
      selectedLectureId = lecture.id;
      dialog.close();
      showToast("Lecture added.", { kind: "success" });
      renderAttendance();
    } catch (error) {
      showFieldErrors(form, error, message);
      save.disabled = false;
    }
  });
}

/** Deletes one attendance session after explicit doctor confirmation. */
async function removeAttendanceSession(session) {
  const lectureLabel = session.lecture_number ? `Lec ${session.lecture_number}` : "this lecture";
  const confirmed = await confirmDialog({
    title: `Delete ${lectureLabel}?`,
    message: "This removes the session and all attendance states and attendance points recorded for it.",
    confirmLabel: "Delete",
  });
  if (!confirmed) return;
  try {
    await deleteAttendanceSession(session.id);
    sessions = await getDoctorAttendanceSessions();
    showToast("Attendance session deleted.", { kind: "success" });
    await loadCourseData(selectedCourseId);
    renderAttendance();
  } catch (error) {
    showToast(error.message || "Could not delete attendance.", { kind: "error" });
  }
}

/** Opens a full-session editor and lets the doctor change every student's status. */
async function openEditAttendanceDialog(session) {
  let enrolled = [];
  try {
    enrolled = await getDoctorStudents(session.course_id);
  } catch (error) {
    showToast(error.message || STRINGS.attendance.loadError, { kind: "error" });
    return;
  }
  const dialog = document.createElement("dialog");
  dialog.className = "confirm-dialog";
  const form = document.createElement("form");
  form.className = "confirm-dialog__form";
  const heading = document.createElement("h2");
  heading.textContent = `Edit attendance — Lec ${session.lecture_number ?? ""}`;
  const courseLabel = document.createElement("p");
  courseLabel.textContent = `Course: ${session.course_code}`;
  const lectureNumberLabel = document.createElement("p");
  lectureNumberLabel.textContent = `Lecture: Lec ${session.lecture_number ?? ""}`;
  const lectureTitleField = createFormField({
    label: "Lecture name",
    name: "lecture_title",
    required: true,
  });
  lectureTitleField.querySelector("input").value = session.lecture_title || `Lec ${session.lecture_number ?? ""}`;
  const dateField = createFormField({
    label: STRINGS.attendance.date,
    name: "date",
    type: "date",
    required: true,
  });
  dateField.querySelector("input").value = session.date;
  const statuses = new Map(
    (session.records || []).map((record) => [record.student_id, record.status])
  );
  const rosterList = document.createElement("div");
  rosterList.className = "attendance-roster";
  enrolled.forEach((student) => {
    if (!statuses.has(student.student_id)) statuses.set(student.student_id, "present");
    const row = document.createElement("fieldset");
    row.className = "attendance-roster-row";
    const legend = document.createElement("legend");
    legend.textContent = student.name;
    const controls = document.createElement("div");
    controls.className = "segmented-control";
    ["present", "absent", "excused"].forEach((status) => {
      const button = document.createElement("button");
      button.type = "button";
      button.className = "segmented-control__option";
      button.textContent = STRINGS.attendance[status];
      button.setAttribute("aria-pressed", String(statuses.get(student.student_id) === status));
      button.addEventListener("click", () => {
        statuses.set(student.student_id, status);
        controls.querySelectorAll("button").forEach((option, index) => {
          option.setAttribute("aria-pressed", String(["present", "absent", "excused"][index] === status));
        });
      });
      controls.append(button);
    });
    row.append(legend, controls);
    rosterList.append(row);
  });
  const message = document.createElement("p");
  message.className = "form-message";
  message.hidden = true;
  const actions = document.createElement("div");
  actions.className = "dialog-actions";
  const cancel = document.createElement("button");
  cancel.type = "button";
  cancel.className = "btn btn-secondary";
  cancel.textContent = STRINGS.dialog.cancel;
  cancel.addEventListener("click", () => dialog.close());
  const save = document.createElement("button");
  save.type = "submit";
  save.className = "btn btn-primary";
  save.textContent = "Save attendance";
  actions.append(cancel, save);
  form.append(heading, courseLabel, lectureNumberLabel, lectureTitleField, dateField, rosterList, message, actions);
  dialog.append(form);
  document.body.append(dialog);
  dialog.showModal();
  dialog.addEventListener("close", () => dialog.remove(), { once: true });
  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    save.disabled = true;
    try {
      const lectureTitle = String(new FormData(form).get("lecture_title")).trim();
      if (session.lecture_id) {
        await updateDoctorLecture(session.lecture_id, {
          title: lectureTitle,
          date: String(new FormData(form).get("date")),
        });
      }
      await updateAttendanceSession(session.id, {
        date: String(new FormData(form).get("date")),
        records: enrolled.map((student) => ({
          student_id: student.student_id,
          status: statuses.get(student.student_id),
        })),
      });
      sessions = await getDoctorAttendanceSessions();
      dialog.close();
      showToast("Attendance updated.", { kind: "success" });
      renderAttendance();
    } catch (error) {
      showFieldErrors(form, error, message);
      save.disabled = false;
    }
  });
}

/** Creates one roster row with an accessible solid-selected attendance control. */
function createRosterRow(student) {
  const row = document.createElement("fieldset");
  row.className = "attendance-roster-row";
  const legend = document.createElement("legend");
  legend.textContent = student.name;
  const prior = document.createElement("span");
  prior.className = "attendance-roster-absence";
  prior.textContent = `${student.absences_count} ${STRINGS.attendance.absences}`;
  const controls = document.createElement("div");
  controls.className = "segmented-control";
  controls.setAttribute("aria-label", `${student.name}: ${STRINGS.attendance.recordStatus}`);
  ["present", "absent", "excused"].forEach((status) => {
    const button = document.createElement("button");
    button.type = "button";
    button.className = "segmented-control__option";
    button.textContent = STRINGS.attendance[status];
    button.setAttribute("aria-pressed", String(selectedStatuses.get(student.student_id) === status));
    button.addEventListener("click", () => {
      selectedStatuses.set(student.student_id, status);
      renderAttendance();
    });
    controls.append(button);
  });
  row.append(legend, prior, controls);
  return row;
}

/** Returns the browser-local current date in an HTML date-input format. */
function todayDate() {
  const now = new Date();
  const year = now.getFullYear();
  const month = String(now.getMonth() + 1).padStart(2, "0");
  const day = String(now.getDate()).padStart(2, "0");
  return `${year}-${month}-${day}`;
}

start();
