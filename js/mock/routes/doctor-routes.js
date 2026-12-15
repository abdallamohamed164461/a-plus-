/**
 * js/mock/routes/doctor-routes.js – Registers mock API routes for one application domain.
 * Exports its route definitions for the central request pipeline.
 */

import * as academic from "../handlers/doctor-academic-handlers.js";
import * as engagement from "../handlers/doctor-engagement-handlers.js";

/** Returns this domain's method, path, handler, and allowed-role definitions. */
export function getRoutes() {
  return [
    ["GET", /^\/doctor\/dashboard\/summary$/, (db,u) => academic.handleDoctorDashboard(db,u), ["doctor"]],
    ["GET", /^\/doctor\/courses$/, (db,u) => academic.handleDoctorCourses(db,u), ["doctor"]],
    ["GET", /^\/doctor\/courses\/([^/]+)$/, (db,u,p) => academic.handleDoctorCourse(db,u,p[1]), ["doctor"]],
    ["PUT", /^\/doctor\/courses\/([^/]+)\/market$/, (db,u,p,b) => academic.handleDoctorSaveCourseMarket(db,u,p[1],b), ["doctor"]],
    ["POST", /^\/doctor\/courses\/([^/]+)\/market\/resources$/, (db,u,p,b) => academic.handleDoctorAddCourseMarketResource(db,u,p[1],b), ["doctor"]],
    ["POST", /^\/doctor\/lectures\/upload-pdf$/, (db,u) => academic.handleDoctorUploadLecturePdf(db,u), ["doctor"]],
    ["GET", /^\/doctor\/assignments\/pending-count$/, (db,u) => academic.handleDoctorPendingCount(db,u), ["doctor"]],
    ["GET", /^\/doctor\/assignments$/, (db,u,_p,_b,q) => academic.handleDoctorAssignments(db,u,q), ["doctor"]],
    ["POST", /^\/doctor\/assignments$/, (db,u,_p,b) => academic.handleDoctorCreateAssignment(db,u,b), ["doctor"]],
    ["PATCH", /^\/doctor\/assignments\/([^/]+)$/, (db,u,p,b) => academic.handleDoctorUpdateAssignment(db,u,p[1],b), ["doctor"]],
    ["POST", /^\/doctor\/lectures$/, (db,u,_p,b) => academic.handleDoctorCreateLecture(db,u,b), ["doctor"]],
    ["PATCH", /^\/doctor\/lectures\/([^/]+)$/, (db,u,p,b) => academic.handleDoctorUpdateLecture(db,u,p[1],b), ["doctor"]],
    ["POST", /^\/doctor\/sections$/, (db,u,_p,b) => academic.handleDoctorCreateSection(db,u,b), ["doctor"]],
    ["PATCH", /^\/doctor\/sections\/([^/]+)$/, (db,u,p,b) => academic.handleDoctorUpdateSection(db,u,p[1],b), ["doctor"]],
    ["POST", /^\/doctor\/submissions\/([^/]+)\/grade$/, (db,u,p,b) => academic.handleDoctorGradeSubmission(db,u,p[1],b), ["doctor"]],
    ["GET", /^\/doctor\/quizzes\/([^/]+)\/results$/, (db,u,p) => academic.handleDoctorQuizResults(db,u,p[1]), ["doctor"]],
    ["GET", /^\/doctor\/quizzes$/, (db,u,_p,_b,q) => academic.handleDoctorQuizzes(db,u,q), ["doctor"]],
    ["POST", /^\/doctor\/quizzes$/, (db,u,_p,b) => academic.handleDoctorCreateQuiz(db,u,b), ["doctor"]],
    ["PATCH", /^\/doctor\/quizzes\/([^/]+)$/, (db,u,p,b) => academic.handleDoctorUpdateQuiz(db,u,p[1],b), ["doctor"]],
    ["GET", /^\/doctor\/attendance$/, (db,u,_p,_b,q) => engagement.handleDoctorAttendance(db,u,q), ["doctor"]],
    ["POST", /^\/doctor\/attendance$/, (db,u,_p,b) => engagement.handleDoctorRecordAttendance(db,u,b), ["doctor"]],
    ["PATCH", /^\/doctor\/attendance\/([^/]+)$/, (db,u,p,b) => engagement.handleDoctorUpdateAttendance(db,u,p[1],b), ["doctor"]],
    ["DELETE", /^\/doctor\/attendance\/([^/]+)$/, (db,u,p) => engagement.handleDoctorDeleteAttendance(db,u,p[1]), ["doctor"]],
    ["GET", /^\/doctor\/students$/, (db,u,_p,_b,q) => engagement.handleDoctorStudents(db,u,q), ["doctor"]],
    ["POST", /^\/doctor\/students\/([^/]+)\/bonus$/, (db,u,p,b) => engagement.handleDoctorGrantBonus(db,u,p[1],b), ["doctor"]],
    ["GET", /^\/doctor\/messages$/, (db,u,_p,_b,q) => engagement.handleDoctorMessages(db,u,q), ["doctor"]],
    ["POST", /^\/doctor\/messages$/, (db,u,_p,b) => engagement.handleDoctorSendMessage(db,u,b), ["doctor"]],
    ["GET", /^\/doctor\/inbox$/, (db,u,_p,_b,q) => engagement.handleDoctorInbox(db,u,q), ["doctor"]],
    ["GET", /^\/doctor\/inbox\/unread-count$/, (db,u) => engagement.handleDoctorUnreadCount(db,u), ["doctor"]],
    ["PUT", /^\/doctor\/inbox\/([^/]+)\/read$/, (db,u,p) => engagement.handleDoctorMarkRead(db,u,p[1]), ["doctor"]],
    ["GET", /^\/doctor\/ratings$/, (db,u) => engagement.handleDoctorRatings(db,u), ["doctor"]],
    ["GET", /^\/doctor\/profile$/, (db,u) => engagement.handleDoctorProfile(db,u), ["doctor"]],
  ];
}
