/**
 * js/mock/dean-analytics-service.js – Dean-safe, period-aware institutional aggregates.
 * Analytics stay anonymous; dean-only at-risk report rows include student names.
 */

import { getNow } from "../core/clock.js";

const PERIODS = new Set(["last_week", "last_30_days", "all_time"]);
const ATTENTION_ATTENDANCE = 75;
const ATTENTION_SUBMISSIONS = 60;
const ATTENTION_RATING = 3;

function getStudentLevel(user) {
  return user.academic_level ?? user.level ?? null;
}

/** Validates a requested analytics time window. */
export function resolvePeriod(value) {
  return PERIODS.has(value) ? value : "all_time";
}

/** Returns whether an ISO or date-only value falls inside the requested window. */
export function isInPeriod(value, period) {
  if (period === "all_time") return true;
  const now = getNow();
  const date = new Date(value);
  const start = new Date(now.getTime() - (period === "last_week" ? 7 : 30) * 24 * 60 * 60 * 1000);
  return date >= start && date <= now;
}

/** Rounds finite metric values to one decimal place, preserving missing values. */
function average(values) {
  if (!values.length) return null;
  return Math.round((values.reduce((sum, value) => sum + value, 0) / values.length) * 10) / 10;
}

/** Builds per-course metrics without exposing student identities. */
function courseMetrics(db, course, period, threshold, academicLevel) {
  const sessions = db.attendance_sessions.filter((item) => item.course_id === course.id && isInPeriod(item.date, period));
  const sessionIds = new Set(sessions.map((item) => item.id));
  const activeStudents = new Set(db.users
    .filter((user) => user.role === "student" && !user.disabled && (academicLevel === null || String(getStudentLevel(user)) === academicLevel))
    .map((user) => user.id));
  const studentIds = new Set(db.enrollments
    .filter((item) => item.course_id === course.id && activeStudents.has(item.student_id))
    .map((item) => item.student_id));
  const records = db.attendance_records.filter((item) => (
    sessionIds.has(item.session_id) && (academicLevel === null || studentIds.has(item.student_id))
  ));
  const attendancePresentCount = records.filter((item) => item.status === "present").length;
  const attendanceRate = records.length ? Math.round((attendancePresentCount / records.length) * 1000) / 10 : null;
  const assignments = db.assignments.filter((item) => item.course_id === course.id && new Date(item.created_at) <= getNow() && (period === "all_time" || (new Date(item.due_date) <= getNow() && isInPeriod(item.due_date, period))));
  const assignmentIds = new Set(assignments.map((item) => item.id));
  const submissionOpportunities = assignments.length * studentIds.size;
  const submissionByOpportunity = new Map(
    db.submissions
      .filter((item) => assignmentIds.has(item.assignment_id) && studentIds.has(item.student_id) && new Date(item.submitted_at) <= getNow())
      .map((item) => [`${item.assignment_id}:${item.student_id}`, item]),
  );
  const submissions = [...submissionByOpportunity.values()];
  const submissionRate = submissionOpportunities
    ? Math.round(Math.min(submissions.length / submissionOpportunities * 100, 100) * 10) / 10
    : null;
  const assignmentMaxGrades = new Map(assignments.map((assignment) => [assignment.id, Number(assignment.max_grade)]));
  const grades = submissions
    .filter((item) => typeof item.doctor_final_grade === "number" && assignmentMaxGrades.get(item.assignment_id) > 0)
    .map((item) => Math.min(Math.max(item.doctor_final_grade / assignmentMaxGrades.get(item.assignment_id) * 100, 0), 100));
  const overdueAssignments = assignments.filter((assignment) => new Date(assignment.due_date) <= getNow());
  const overdueAssignmentIds = new Set(overdueAssignments.map((assignment) => assignment.id));
  const overdueSubmissionCount = submissions.filter((item) => overdueAssignmentIds.has(item.assignment_id)).length;
  const overdueSubmissionOpportunities = overdueAssignments.length * studentIds.size;
  const maxGrade = assignments.length
    ? Math.max(...assignments.map((assignment) => Number(assignment.max_grade) || 0))
    : null;
  const ratings = db.ratings.filter((item) => (
    item.target_type === "doctor"
    && item.course_id === course.id
    && isInPeriod(item.created_at, period)
    && (academicLevel === null || studentIds.has(item.student_id))
  ));
  const absentByStudent = new Map();
  records.filter((item) => item.status === "absent" && studentIds.has(item.student_id)).forEach((item) => absentByStudent.set(item.student_id, (absentByStudent.get(item.student_id) || 0) + 1));
  const points = db.points_ledger.filter((item) => studentIds.has(item.student_id) && isInPeriod(item.created_at, period)).map((item) => item.points);
  return {
    course_id: course.id, course_code: course.code, course_name: course.title,
    attendance_rate: attendanceRate, submission_rate: submissionRate, average_grade: average(grades), max_grade: maxGrade,
    attendance_present_count: attendancePresentCount, attendance_record_count: records.length,
    submission_count: submissions.length, submission_opportunities: submissionOpportunities,
    overdue_submission_rate: overdueSubmissionOpportunities
      ? Math.min(overdueSubmissionCount / overdueSubmissionOpportunities * 100, 100)
      : null,
    grade_percentage_total: grades.reduce((sum, grade) => sum + grade, 0), graded_submission_count: grades.length,
    average_doctor_rating: average(ratings.map((item) => item.score)), doctor_rating_count: ratings.length,
    at_risk_count: [...absentByStudent.values()].filter((count) => count >= threshold).length,
    average_points: average(points),
  };
}

/** Returns department metrics and nested dean-safe course metrics for a period. */
export function buildDeanAnalytics(db, periodValue, academicLevel = null) {
  const period = resolvePeriod(periodValue);
  const threshold = db.settings?.absence_warning_threshold ?? 2;
  const departments = db.departments.map((department) => {
    const courses = db.courses.filter((course) => course.department_id === department.id).map((course) => courseMetrics(db, course, period, threshold, academicLevel));
    const students = db.users.filter((user) => user.role === "student" && user.department_id === department.id && !user.disabled && (academicLevel === null || String(getStudentLevel(user)) === academicLevel));
    const ranking = students.map((student) => ({
      name: student.full_name,
      full_name: student.full_name,
      points: db.points_ledger
        .filter((entry) => entry.student_id === student.id && isInPeriod(entry.created_at, period))
        .reduce((sum, entry) => sum + entry.points, 0),
    }))
      .sort((a, b) => b.points - a.points || a.full_name.localeCompare(b.full_name))
      .slice(0, 3)
      .map((entry, index) => ({ ...entry, rank: index + 1 }));
    const top_students = [{ period, ranking }];
    return { department_id: department.id, department_name: department.name, ...summarize(courses), courses, top_students };
  });
  const allCourses = departments.flatMap((department) => department.courses.map((course) => ({ ...course, department_id: department.department_id, department_name: department.department_name })));
  return { period, level: academicLevel, ...summarize(allCourses), departments, needs_attention: allCourses.filter((course) => (course.attendance_rate !== null && course.attendance_rate < ATTENTION_ATTENDANCE) || (course.overdue_submission_rate !== null && course.overdue_submission_rate < ATTENTION_SUBMISSIONS) || (course.average_doctor_rating !== null && course.average_doctor_rating < ATTENTION_RATING)).map((course) => ({ department_id: course.department_id, department_name: course.department_name, course_id: course.course_id, course_code: course.course_code, reasons: [course.attendance_rate !== null && course.attendance_rate < ATTENTION_ATTENDANCE ? "high_absence" : null, course.overdue_submission_rate !== null && course.overdue_submission_rate < ATTENTION_SUBMISSIONS ? "low_submissions" : null, course.average_doctor_rating !== null && course.average_doctor_rating < ATTENTION_RATING ? "low_ratings" : null].filter(Boolean) })) };
}

/** Calculates college or department rollups from anonymous course metrics. */
function summarize(courses) {
  const attendanceRecordCount = courses.reduce((sum, item) => sum + item.attendance_record_count, 0);
  const submissionOpportunities = courses.reduce((sum, item) => sum + item.submission_opportunities, 0);
  const gradedSubmissionCount = courses.reduce((sum, item) => sum + item.graded_submission_count, 0);
  return {
    attendance_rate: attendanceRecordCount
      ? Math.round(courses.reduce((sum, item) => sum + item.attendance_present_count, 0) / attendanceRecordCount * 1000) / 10
      : null,
    submission_rate: submissionOpportunities
      ? Math.round(Math.min(courses.reduce((sum, item) => sum + item.submission_count, 0) / submissionOpportunities * 100, 100) * 10) / 10
      : null,
    average_grade: gradedSubmissionCount
      ? Math.round(courses.reduce((sum, item) => sum + item.grade_percentage_total, 0) / gradedSubmissionCount * 10) / 10
      : null,
    average_doctor_rating: average(courses.map((item) => item.average_doctor_rating).filter((item) => item !== null)),
    doctor_rating_count: courses.reduce((sum, item) => sum + item.doctor_rating_count, 0),
    at_risk_count: courses.reduce((sum, item) => sum + item.at_risk_count, 0),
    average_points: average(courses.map((item) => item.average_points).filter((item) => item !== null)),
  };
}

/** Builds dean-only reports with named feedback comments and no AI scores. */
export function buildDeanReports(db, period) {
  const analytics = buildDeanAnalytics(db, period);
  const courses = analytics.departments.flatMap((department) => department.courses.map((course) => ({ department_id: department.department_id, department_name: department.department_name, ...course })));
  return {
    period: analytics.period,
    attendance: courses.map(({ department_id, department_name, course_code, course_name, attendance_rate, at_risk_count }) => ({ department_id, department_name, course_code, course_name, attendance_rate, at_risk_count })),
    submissions_and_grades: courses.map(({ department_id, department_name, course_code, course_name, submission_rate, average_grade, max_grade }) => ({ department_id, department_name, course_code, course_name, submission_rate, average_grade, max_grade })),
    doctor_ratings: courses.map(({ department_id, department_name, course_code, course_name, course_id, average_doctor_rating, doctor_rating_count }) => ({ department_id, department_name, course_code, course_name, average_doctor_rating, doctor_rating_count, feedback_comments: db.ratings.filter((item) => item.target_type === "doctor" && item.course_id === course_id && isInPeriod(item.created_at, analytics.period)).filter((item) => item.comment).map((item) => ({ student_name: db.users.find((user) => user.id === item.student_id)?.full_name || "", comment: item.comment, created_at: item.created_at })) })),
    at_risk_students: courses.flatMap(({ department_id, department_name, course_id, course_code, course_name }) => riskRows(db, department_id, department_name, course_id, course_code, analytics.period).map((row) => ({ ...row, course_name }))),
  };
}

/** Produces student-named at-risk rows for the dean-only report. */
function riskRows(db, departmentId, departmentName, courseId, courseCode, period) {
  const threshold = db.settings?.absence_warning_threshold ?? 2;
  const enrolledIds = new Set(db.enrollments.filter((item) => item.course_id === courseId).map((item) => item.student_id));
  const sessionIds = new Set(db.attendance_sessions.filter((item) => item.course_id === courseId && isInPeriod(item.date, period)).map((item) => item.id));
  const counts = new Map();
  db.attendance_records.filter((item) => sessionIds.has(item.session_id) && enrolledIds.has(item.student_id) && item.status === "absent").forEach((item) => counts.set(item.student_id, (counts.get(item.student_id) || 0) + 1));
  return [...counts].filter(([, count]) => count >= threshold).map(([studentId, absence_count]) => ({
    department_id: departmentId,
    department_name: departmentName,
    student_name: db.users.find((user) => user.id === studentId)?.full_name || "",
    course_code: courseCode,
    absence_count,
  }));
}
