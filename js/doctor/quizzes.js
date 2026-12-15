/**
 * js/doctor/quizzes.js - Doctor quiz creation, course list, and attempt results.
 * Depends on doctor quiz APIs and shared components.
 */

import { createDoctorQuiz, getDoctorCourse, getDoctorCourses, getDoctorQuizResults, getDoctorQuizzes, updateDoctorQuiz } from "../api/doctor-api.js";
import { getToken } from "../api.js";
import { API_BASE_URL } from "../config.js";
import { initDoctorPage, setPageTitle } from "../core/layout.js";
import { STRINGS } from "../config/strings.js";
import { createDataTable } from "../components/data-table.js";
import { createEmptyState } from "../components/empty-state.js";
import { createErrorState } from "../components/error-state.js";
import { createFormField, showFieldErrors } from "../components/form-field.js";
import { createSkeleton } from "../components/skeleton.js";
import { createStatusDot } from "../components/status-dot.js";
import { formatDate } from "../components/date-format.js";
import { showToast } from "../components/toast.js";

const root = document.getElementById("page-content");
const quizId = new URLSearchParams(location.search).get("id");
let courses = [];
let selectedCourseId = "";
let editingQuizId = "";
let currentQuizzes = [];

/** Mounts the doctor's quiz list, creation form, or selected results. */
async function start() {
  initDoctorPage("quizzes");
  if (!root || !document.querySelector(".app-shell")) return;
  root.append(createSkeleton({ label: STRINGS.shared.loading }));
  await loadQuizzes();
}

/** Loads the required course, quiz, and result data for the current route. */
async function loadQuizzes() {
  try {
    if (quizId) {
      const allQuizzes = await getDoctorQuizzes();
      const quiz = allQuizzes.find((entry) => entry.id === quizId);
      if (!quiz) throw new Error(STRINGS.quizzes.loadError);
      const [course, results] = await Promise.all([
        getDoctorCourse(quiz.course_id),
        getDoctorQuizResults(quiz.id),
      ]);
      renderResults(quiz, course, results.attempts);
      return;
    }
    [courses] = await Promise.all([getDoctorCourses()]);
    renderQuizList(await getDoctorQuizzes());
  } catch (error) {
    root.replaceChildren(createErrorState(error.message || STRINGS.quizzes.loadError, loadQuizzes));
  }
}

/** Renders quiz creation and the doctor's existing quiz list. */
function renderQuizList(quizzes) {
  currentQuizzes = quizzes;
  root.replaceChildren();
  const page = document.createElement("section");
  page.className = "page-stack";
  const title = document.createElement("h2");
  title.textContent = STRINGS.quizzes.title;
  const editingQuiz = quizzes.find((quiz) => quiz.id === editingQuizId) || null;
  if (!editingQuiz) editingQuizId = "";
  page.append(title, createQuizForm(editingQuiz));
  const filter = document.createElement("div");
  filter.className = "quiz-course-tabs";
  filter.setAttribute("aria-label", STRINGS.quizzes.course);

  const allCourse = document.createElement("button");
  allCourse.type = "button";
  allCourse.className = selectedCourseId ? "btn btn-secondary" : "btn btn-primary";
  allCourse.textContent = "All courses";
  allCourse.addEventListener("click", () => {
    selectedCourseId = "";
    renderQuizList(quizzes);
  });
  filter.append(allCourse);

  courses.forEach((course) => {
    const courseButton = document.createElement("button");
    courseButton.type = "button";
    courseButton.className = selectedCourseId === course.id ? "btn btn-primary" : "btn btn-secondary";
    courseButton.textContent = `${course.code} — ${course.title}`;
    courseButton.addEventListener("click", () => {
      selectedCourseId = course.id;
      renderQuizList(quizzes);
    });
    filter.append(courseButton);
  });
  const listHeading = document.createElement("h3");
  listHeading.textContent = STRINGS.quizzes.title;
  const list = document.createElement("div");
  list.className = "card-list";
  const visible = quizzes.filter((quiz) => !selectedCourseId || quiz.course_id === selectedCourseId);
  if (!visible.length) list.append(createEmptyState(STRINGS.quizzes.noQuizzes));
  visible.forEach((quiz) => {
    const card = document.createElement("article");
    card.className = "card quiz-card";
    const heading = document.createElement("h3");
    heading.textContent = quiz.title;
    const status = createStatusDot(STRINGS.quizzes[quiz.status] || quiz.status, quiz.status === "active" ? "success" : quiz.status === "closed" ? "neutral" : "info");
    const course = document.createElement("p");
    course.textContent = `${STRINGS.quizzes.course}: ${quiz.course_code}`;
    const activity = document.createElement("p");
    activity.textContent = `${quiz.questions_count} ${STRINGS.quizzes.questions} · ${quiz.completed_count} / ${quiz.total_enrolled} ${STRINGS.quizzes.attempts}`;
    const date = document.createElement("p");
    date.textContent = `${STRINGS.quizzes.opens}: ${formatDate(quiz.available_from).absolute} · ${STRINGS.quizzes.closes}: ${formatDate(quiz.available_to).absolute}`;
    const average = document.createElement("p");
    average.className = "tabular-nums";
    average.textContent = `${STRINGS.quizzes.average}: ${quiz.average_score ?? STRINGS.shared.noItems}`;
    const link = document.createElement("a");
    link.className = "btn btn-secondary";
    link.href = `quiz.html?id=${encodeURIComponent(quiz.id)}`;
    link.textContent = STRINGS.quizzes.viewResults;
    const edit = document.createElement("button");
    edit.type = "button";
    edit.className = "btn btn-secondary";
    edit.textContent = STRINGS.quizzes.edit;
    edit.addEventListener("click", () => {
      editingQuizId = quiz.id;
      renderQuizList(quizzes);
      root.querySelector("form input[name='title']")?.focus();
    });
    card.append(heading, status, course, activity, date, average, link, edit);
    list.append(card);
  });
  page.append(filter, listHeading, list);
  root.append(page);
}

/** Builds the quiz creation form with addable question and option inputs. */
function createQuizForm(quiz = null) {
  const form = document.createElement("form");
  form.className = "card page-stack";
  const heading = document.createElement("h3");
  heading.textContent = quiz ? STRINGS.quizzes.edit : STRINGS.quizzes.createTitle;
  const titleField = createFormField({ label: STRINGS.quizzes.quizTitle, name: "title", required: true });
  const courseField = createFormField({
    label: STRINGS.quizzes.course,
    name: "course_id",
    required: true,
    options: [
      { value: "", text: STRINGS.quizzes.courseSelect },
      ...courses.map((course) => ({ value: course.id, text: `${course.code} — ${course.title}` })),
    ],
  });
  const courseSelect = courseField.querySelector("select");
  if (quiz) {
    courseSelect.value = quiz.course_id;
    courseSelect.disabled = true;
  }
  const durationField = createFormField({ label: STRINGS.quizzes.duration, name: "duration_minutes", type: "number", required: true });
  durationField.querySelector("input").min = "1";
  durationField.querySelector("input").value = String(quiz?.duration_minutes ?? 20);
  const fromField = createFormField({ label: STRINGS.quizzes.availableFrom, name: "available_from", type: "datetime-local", required: true });
  const toField = createFormField({ label: STRINGS.quizzes.availableTo, name: "available_to", type: "datetime-local", required: true });
  if (quiz) {
    titleField.querySelector("input").value = quiz.title;
    fromField.querySelector("input").value = toLocalDateTime(new Date(quiz.available_from));
    toField.querySelector("input").value = toLocalDateTime(new Date(quiz.available_to));
  }
  const questions = document.createElement("div");
  questions.className = "quiz-question-list";
  (quiz?.questions?.length ? quiz.questions : [null]).forEach((question, index) => {
    questions.append(createQuestionEditor(index + 1, question));
  });
  const addQuestion = document.createElement("button");
  addQuestion.type = "button";
  addQuestion.className = "btn btn-secondary";
  addQuestion.textContent = STRINGS.quizzes.addQuestion;
  addQuestion.addEventListener("click", () => questions.append(createQuestionEditor(questions.children.length + 1)));
  const message = document.createElement("p");
  message.className = "form-message";
  message.hidden = true;
  const submit = document.createElement("button");
  submit.type = "submit";
  submit.className = "btn btn-primary";
  submit.textContent = quiz ? STRINGS.quizzes.saveChanges : STRINGS.quizzes.create;
  const cancel = document.createElement("button");
  cancel.type = "button";
  cancel.className = "btn btn-secondary";
  cancel.textContent = STRINGS.quizzes.cancelEdit;
  cancel.hidden = !quiz;
  cancel.addEventListener("click", () => {
    editingQuizId = "";
    renderQuizList(currentQuizzes);
  });
  const aiToggle = document.createElement("button");
  aiToggle.type = "button";
  aiToggle.className = "btn btn-secondary";
  aiToggle.textContent = "✨ Build with AI";

  const aiPanel = document.createElement("div");
  aiPanel.className = "card page-stack";
  aiPanel.hidden = true;
  const aiTitle = document.createElement("h4");
  aiTitle.textContent = "Generate Quiz Questions from Lecture PDF";
  const pdfInput = document.createElement("input");
  pdfInput.type = "file";
  pdfInput.accept = ".pdf,application/pdf";
  const countInput = document.createElement("input");
  countInput.type = "number";
  countInput.min = "1";
  countInput.max = "30";
  countInput.value = "5";
  countInput.placeholder = "Number of questions (e.g. 5)";
  const aiBtn = document.createElement("button");
  aiBtn.type = "button";
  aiBtn.className = "btn btn-primary";
  aiBtn.textContent = "Generate Questions";
  aiPanel.append(aiTitle, pdfInput, countInput, aiBtn);

  aiToggle.addEventListener("click", () => {
    aiPanel.hidden = !aiPanel.hidden;
  });

  aiBtn.addEventListener("click", async () => {
    const file = pdfInput.files?.[0];
    if (!file) {
      showToast("Please select a lecture PDF first.", { kind: "error" });
      return;
    }
    aiBtn.disabled = true;
    aiBtn.textContent = "Generating...";
    try {
      const fd = new FormData();
      fd.append("file", file);
      fd.append("num_questions", countInput.value || "5");
      fd.append("lecture_name", form.querySelector('[name="title"]')?.value || file.name);
      const res = await fetch(`${API_BASE_URL}/doctor/quizzes/generate-ai`, {
        method: "POST",
        headers: { Authorization: `Bearer ${getToken()}` },
        body: fd,
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.message || "Failed to generate questions.");
      questions.innerHTML = "";
      (data.questions || []).forEach((q, idx) => {
        const editor = createQuestionEditor(idx + 1);
        const textEl = editor.querySelector('[name="question_text"]');
        if (textEl) textEl.value = q.text || "";
        const optEls = editor.querySelectorAll('[name="option"]');
        (q.options || []).forEach((opt, i) => {
          if (optEls[i]) optEls[i].value = opt;
        });
        const corrEl = editor.querySelector('[name="correct_index"]');
        if (corrEl && Number.isInteger(q.correct_index)) corrEl.value = String(q.correct_index);
        questions.append(editor);
      });
      showToast(`Generated ${(data.questions || []).length} questions for review!`, { kind: "success" });
      aiPanel.hidden = true;
    } catch (err) {
      showToast(err.message || "AI generation failed.", { kind: "error" });
    } finally {
      aiBtn.disabled = false;
      aiBtn.textContent = "Generate Questions";
    }
  });

  form.append(heading, aiToggle, aiPanel, titleField, courseField, durationField, fromField, toField, questions, addQuestion, message, submit, cancel);
  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    const formData = new FormData(form);
    const questionRows = [...questions.querySelectorAll(".quiz-question-editor")];
    const quizQuestions = questionRows.map((row) => ({
      text: row.querySelector('[name="question_text"]').value.trim(),
      options: [...row.querySelectorAll('[name="option"]')].map((input) => input.value.trim()),
      correct_index: Number(row.querySelector('[name="correct_index"]').value),
      points: Number(row.dataset.points || 1),
      id: row.dataset.questionId,
    }));
    const payload = {
      title: String(formData.get("title")).trim(),
      duration_minutes: Number(formData.get("duration_minutes")),
      available_from: new Date(String(formData.get("available_from"))).toISOString(),
      available_to: new Date(String(formData.get("available_to"))).toISOString(),
      questions: quizQuestions,
    };
    if (!quizQuestions.length) {
      message.textContent = STRINGS.quizzes.answerRequired;
      message.hidden = false;
      return;
    }
    submit.disabled = true;
    try {
      if (quiz) {
        await updateDoctorQuiz(quiz.id, payload);
        editingQuizId = "";
        showToast(STRINGS.quizzes.updated, { kind: "success" });
      } else {
        await createDoctorQuiz({ ...payload, course_id: String(formData.get("course_id")) });
        showToast(STRINGS.quizzes.created, { kind: "success" });
      }
      await loadQuizzes();
    } catch (error) {
      showFieldErrors(form, error, message);
      submit.disabled = false;
    }
  });
  if (!quiz) setDefaultWindow(fromField.querySelector("input"), toField.querySelector("input"));
  return form;
}

/** Creates one question editor with four options and a correct-answer selector. */
function createQuestionEditor(index, initialQuestion = null) {
  const fieldset = document.createElement("fieldset");
  fieldset.className = "quiz-question quiz-question-editor";
  fieldset.dataset.questionId = initialQuestion?.id || `question-${index}-${Date.now()}`;
  fieldset.dataset.points = String(initialQuestion?.points ?? 1);
  const legend = document.createElement("legend");
  legend.textContent = `${STRINGS.quizzes.question} ${index}`;
  const removeBtn = document.createElement("button");
  removeBtn.type = "button";
  removeBtn.className = "btn btn--ghost btn--sm";
  removeBtn.style.alignSelf = "flex-end";
  removeBtn.textContent = "Remove question";
  removeBtn.addEventListener("click", () => {
    const parent = fieldset.parentElement;
    if (!parent || parent.children.length <= 1) {
      showToast("A quiz must have at least one question.", { kind: "error" });
      return;
    }
    fieldset.remove();
    Array.from(parent.children).forEach((el, idx) => {
      const leg = el.querySelector("legend");
      if (leg) leg.textContent = `${STRINGS.quizzes.question} ${idx + 1}`;
    });
  });
  const question = createFormField({ label: STRINGS.quizzes.question, name: "question_text", required: true, multiline: true });
  question.querySelector("textarea").value = initialQuestion?.text || "";
  fieldset.append(legend, removeBtn, question);
  const optionCount = Math.max(4, initialQuestion?.options?.length ?? 0);
  for (let optionIndex = 0; optionIndex < optionCount; optionIndex += 1) {
    const optionField = createFormField({
      label: `${STRINGS.quizzes.option} ${optionIndex + 1}`,
      name: "option",
      required: true,
    });
    optionField.querySelector("input").value = initialQuestion?.options?.[optionIndex] || "";
    fieldset.append(optionField);
  }
  const correct = createFormField({
    label: STRINGS.quizzes.correctOption,
    name: "correct_index",
    required: true,
    options: Array.from({ length: optionCount }, (_value, value) => ({ value: String(value), text: `${STRINGS.quizzes.option} ${value + 1}` })),
  });
  correct.querySelector("select").value = String(initialQuestion?.correct_index ?? 0);
  fieldset.append(correct);
  return fieldset;
}

/** Sets a sensible future availability window for newly created quizzes. */
function setDefaultWindow(fromInput, toInput) {
  const now = new Date();
  const tomorrow = new Date(now);
  tomorrow.setDate(tomorrow.getDate() + 1);
  fromInput.value = toLocalDateTime(now);
  toInput.value = toLocalDateTime(tomorrow);
}

/** Converts a date into the local datetime-local control's value format. */
function toLocalDateTime(date) {
  const offset = date.getTimezoneOffset() * 60_000;
  return new Date(date.getTime() - offset).toISOString().slice(0, 16);
}

/** Renders an individual quiz's aggregate and per-attempt result table. */
function renderResults(quiz, course, attempts) {
  root.replaceChildren();
  setPageTitle(STRINGS.quizzes.results);
  const page = document.createElement("section");
  page.className = "page-stack";
  const back = document.createElement("a");
  back.href = "quizzes.html";
  back.textContent = STRINGS.quizzes.back;
  const summary = document.createElement("article");
  summary.className = "card page-stack";
  const title = document.createElement("h2");
  title.textContent = quiz.title;
  const courseLabel = document.createElement("p");
  courseLabel.textContent = `${course.code} — ${course.title}`;
  const average = document.createElement("p");
  average.className = "tabular-nums";
  average.textContent = `${STRINGS.quizzes.average}: ${quiz.average_score ?? STRINGS.shared.noItems}`;
  summary.append(title, courseLabel, average);
  const table = createDataTable({
    label: STRINGS.quizzes.results,
    emptyMessage: STRINGS.quizzes.noAttempts,
    rows: attempts,
    columns: [
      { key: "student_name", label: STRINGS.quizzes.student },
      { key: "submitted_at", label: STRINGS.quizzes.submittedAt, render: (row) => formatDate(row.submitted_at).absolute },
      { key: "score", label: STRINGS.quizzes.score, render: (row) => `${row.score} / ${row.total}` },
    ],
  });
  page.append(back, summary, table);
  root.append(page);
}

start();
