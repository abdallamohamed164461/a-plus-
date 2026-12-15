CREATE DATABASE IF NOT EXISTS aplus CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE aplus;

CREATE TABLE departments (
	name VARCHAR(120) NOT NULL, 
	code VARCHAR(10) NOT NULL, 
	college VARCHAR(160) NOT NULL, 
	created_at DATETIME(6) NOT NULL, 
	id VARCHAR(36) NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (name), 
	UNIQUE (code)
)ENGINE=InnoDB CHARSET=utf8mb4 COLLATE utf8mb4_unicode_ci;

CREATE TABLE users (
	email VARCHAR(120) NOT NULL, 
	password_hash VARCHAR(255) NOT NULL, 
	full_name VARCHAR(120) NOT NULL, 
	`role` VARCHAR(30) NOT NULL, 
	department_id VARCHAR(36), 
	university_id VARCHAR(50), 
	academic_level VARCHAR(20), 
	disabled BOOL NOT NULL, 
	created_at DATETIME(6) NOT NULL, 
	id VARCHAR(36) NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (email), 
	FOREIGN KEY(department_id) REFERENCES departments (id) ON DELETE SET NULL, 
	UNIQUE (university_id)
)ENGINE=InnoDB CHARSET=utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE INDEX ix_users_department_id ON users (department_id);
CREATE INDEX ix_users_role ON users (`role`);

CREATE TABLE broadcasts (
	sender_id VARCHAR(36) NOT NULL, 
	scope VARCHAR(30) NOT NULL, 
	audience VARCHAR(50) NOT NULL, 
	department_id VARCHAR(36), 
	subject VARCHAR(200) NOT NULL, 
	body TEXT NOT NULL, 
	recipient_count INTEGER NOT NULL, 
	created_at DATETIME(6) NOT NULL, 
	id VARCHAR(36) NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(sender_id) REFERENCES users (id) ON DELETE CASCADE, 
	FOREIGN KEY(department_id) REFERENCES departments (id) ON DELETE SET NULL
)ENGINE=InnoDB CHARSET=utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE INDEX ix_broadcasts_department_id ON broadcasts (department_id);

CREATE TABLE courses (
	code VARCHAR(20) NOT NULL, 
	title VARCHAR(150) NOT NULL, 
	department_id VARCHAR(36) NOT NULL, 
	doctor_id VARCHAR(36) NOT NULL, 
	credit_hours INTEGER NOT NULL, 
	schedule VARCHAR(100), 
	room VARCHAR(50), 
	total_lectures INTEGER NOT NULL, 
	id VARCHAR(36) NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (code), 
	FOREIGN KEY(department_id) REFERENCES departments (id) ON DELETE RESTRICT, 
	FOREIGN KEY(doctor_id) REFERENCES users (id) ON DELETE RESTRICT
)ENGINE=InnoDB CHARSET=utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE INDEX ix_courses_doctor_id ON courses (doctor_id);
CREATE INDEX ix_courses_department_id ON courses (department_id);

CREATE TABLE points_ledger (
	student_id VARCHAR(36) NOT NULL, 
	month VARCHAR(7) NOT NULL, 
	source VARCHAR(30) NOT NULL, 
	points INTEGER NOT NULL, 
	reference_id VARCHAR(36), 
	description VARCHAR(200) NOT NULL, 
	created_at DATETIME(6) NOT NULL, 
	id VARCHAR(36) NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(student_id) REFERENCES users (id) ON DELETE CASCADE
)ENGINE=InnoDB CHARSET=utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE INDEX ix_points_ledger_student_month ON points_ledger (student_id, month);

CREATE TABLE roadmaps (
	student_id VARCHAR(36) NOT NULL, 
	title VARCHAR(200) NOT NULL, 
	steps_json JSON NOT NULL, 
	created_at DATETIME(6) NOT NULL, 
	id VARCHAR(36) NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(student_id) REFERENCES users (id) ON DELETE CASCADE
)ENGINE=InnoDB CHARSET=utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE INDEX ix_roadmaps_student_id ON roadmaps (student_id);

CREATE TABLE settings (
	absence_warning_threshold INTEGER NOT NULL, 
	rating_cooldown_days INTEGER NOT NULL, 
	points_submission_on_time INTEGER NOT NULL, 
	points_quiz_completion INTEGER NOT NULL, 
	points_attendance_present INTEGER NOT NULL, 
	updated_at DATETIME(6) NOT NULL, 
	updated_by VARCHAR(36), 
	id VARCHAR(36) NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(updated_by) REFERENCES users (id) ON DELETE SET NULL
)ENGINE=InnoDB CHARSET=utf8mb4 COLLATE utf8mb4_unicode_ci;

CREATE TABLE todos (
	student_id VARCHAR(36) NOT NULL, 
	title VARCHAR(200) NOT NULL, 
	course_code VARCHAR(20), 
	due_date DATE, 
	priority VARCHAR(10) NOT NULL, 
	completed BOOL NOT NULL, 
	created_at DATETIME(6) NOT NULL, 
	id VARCHAR(36) NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(student_id) REFERENCES users (id) ON DELETE CASCADE
)ENGINE=InnoDB CHARSET=utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE INDEX ix_todos_student_id ON todos (student_id);

CREATE TABLE assignments (
	course_id VARCHAR(36) NOT NULL, 
	title VARCHAR(200) NOT NULL, 
	description TEXT NOT NULL, 
	reference_solution TEXT, 
	grading_criteria JSON, 
	due_date DATETIME(6) NOT NULL, 
	max_grade INTEGER NOT NULL, 
	created_at DATETIME(6) NOT NULL, 
	id VARCHAR(36) NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(course_id) REFERENCES courses (id) ON DELETE CASCADE
)ENGINE=InnoDB CHARSET=utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE INDEX ix_assignments_course_id ON assignments (course_id);

CREATE TABLE enrollments (
	student_id VARCHAR(36) NOT NULL, 
	course_id VARCHAR(36) NOT NULL, 
	enrolled_at DATETIME(6) NOT NULL, 
	id VARCHAR(36) NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT uq_enrollments_student_course UNIQUE (student_id, course_id), 
	FOREIGN KEY(student_id) REFERENCES users (id) ON DELETE CASCADE, 
	FOREIGN KEY(course_id) REFERENCES courses (id) ON DELETE CASCADE
)ENGINE=InnoDB CHARSET=utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE INDEX ix_enrollments_course_id ON enrollments (course_id);

CREATE TABLE lectures (
	course_id VARCHAR(36) NOT NULL, 
	number INTEGER NOT NULL, 
	title VARCHAR(200) NOT NULL, 
	date DATE NOT NULL, 
	material_url VARCHAR(500), 
	id VARCHAR(36) NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(course_id) REFERENCES courses (id) ON DELETE CASCADE
)ENGINE=InnoDB CHARSET=utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE INDEX ix_lectures_course_id ON lectures (course_id);

CREATE TABLE quizzes (
	course_id VARCHAR(36) NOT NULL, 
	title VARCHAR(200) NOT NULL, 
	duration_minutes INTEGER NOT NULL, 
	available_from DATETIME(6) NOT NULL, 
	available_to DATETIME(6) NOT NULL, 
	questions_json JSON NOT NULL, 
	id VARCHAR(36) NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(course_id) REFERENCES courses (id) ON DELETE CASCADE
)ENGINE=InnoDB CHARSET=utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE INDEX ix_quizzes_course_id ON quizzes (course_id);

CREATE TABLE sections (
	course_id VARCHAR(36) NOT NULL, 
	number INTEGER NOT NULL, 
	title VARCHAR(200) NOT NULL, 
	date DATE, 
	material_url VARCHAR(500), 
	id VARCHAR(36) NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT uq_sections_course_number UNIQUE (course_id, number), 
	FOREIGN KEY(course_id) REFERENCES courses (id) ON DELETE CASCADE
)ENGINE=InnoDB CHARSET=utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE INDEX ix_sections_course_id ON sections (course_id);

CREATE TABLE attendance_sessions (
	course_id VARCHAR(36) NOT NULL, 
	lecture_id VARCHAR(36), 
	date DATE NOT NULL, 
	method VARCHAR(20) NOT NULL, 
	id VARCHAR(36) NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(course_id) REFERENCES courses (id) ON DELETE CASCADE, 
	FOREIGN KEY(lecture_id) REFERENCES lectures (id) ON DELETE SET NULL
)ENGINE=InnoDB CHARSET=utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE INDEX ix_attendance_sessions_course_id ON attendance_sessions (course_id);

CREATE TABLE messages (
	sender_id VARCHAR(36), 
	sender_type VARCHAR(20) NOT NULL, 
	sender_name VARCHAR(100) NOT NULL, 
	recipient_id VARCHAR(36) NOT NULL, 
	course_id VARCHAR(36), 
	lecture_id VARCHAR(36), 
	type VARCHAR(20) NOT NULL, 
	subject VARCHAR(200) NOT NULL, 
	body TEXT NOT NULL, 
	is_read BOOL NOT NULL, 
	created_at DATETIME(6) NOT NULL, 
	id VARCHAR(36) NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(sender_id) REFERENCES users (id) ON DELETE SET NULL, 
	FOREIGN KEY(recipient_id) REFERENCES users (id) ON DELETE CASCADE, 
	FOREIGN KEY(course_id) REFERENCES courses (id) ON DELETE SET NULL, 
	FOREIGN KEY(lecture_id) REFERENCES lectures (id) ON DELETE SET NULL
)ENGINE=InnoDB CHARSET=utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE INDEX ix_messages_recipient_read ON messages (recipient_id, is_read);
CREATE INDEX ix_messages_course_id ON messages (course_id);

CREATE TABLE quiz_attempts (
	quiz_id VARCHAR(36) NOT NULL, 
	student_id VARCHAR(36) NOT NULL, 
	answers_json JSON NOT NULL, 
	score INTEGER NOT NULL, 
	total INTEGER NOT NULL, 
	submitted_at DATETIME(6) NOT NULL, 
	id VARCHAR(36) NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT uq_quiz_attempts_quiz_student UNIQUE (quiz_id, student_id), 
	FOREIGN KEY(quiz_id) REFERENCES quizzes (id) ON DELETE CASCADE, 
	FOREIGN KEY(student_id) REFERENCES users (id) ON DELETE CASCADE
)ENGINE=InnoDB CHARSET=utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE INDEX ix_quiz_attempts_student_id ON quiz_attempts (student_id);

CREATE TABLE ratings (
	student_id VARCHAR(36) NOT NULL, 
	target_type VARCHAR(20) NOT NULL, 
	target_id VARCHAR(36) NOT NULL, 
	course_id VARCHAR(36), 
	lecture_id VARCHAR(36), 
	section_id VARCHAR(36), 
	score INTEGER NOT NULL, 
	comment TEXT, 
	created_at DATETIME(6) NOT NULL, 
	id VARCHAR(36) NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT uq_ratings_student_section UNIQUE (student_id, section_id), 
	CONSTRAINT ck_ratings_score_range CHECK (score >= 1 AND score <= 5), 
	FOREIGN KEY(student_id) REFERENCES users (id) ON DELETE CASCADE, 
	FOREIGN KEY(course_id) REFERENCES courses (id) ON DELETE SET NULL, 
	FOREIGN KEY(lecture_id) REFERENCES lectures (id) ON DELETE SET NULL, 
	FOREIGN KEY(section_id) REFERENCES sections (id) ON DELETE SET NULL
)ENGINE=InnoDB CHARSET=utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE INDEX ix_ratings_target ON ratings (target_type, target_id);
CREATE INDEX ix_ratings_student_id ON ratings (student_id);

CREATE TABLE submissions (
	assignment_id VARCHAR(36) NOT NULL, 
	student_id VARCHAR(36) NOT NULL, 
	content TEXT NOT NULL, 
	submitted_at DATETIME(6) NOT NULL, 
	is_late BOOL NOT NULL, 
	ai_score_out_of_10 NUMERIC(3, 1), 
	ai_feedback TEXT, 
	ai_confidence NUMERIC(3, 2), 
	ai_criteria JSON, 
	ai_rationale TEXT, 
	doctor_final_grade INTEGER, 
	doctor_feedback TEXT, 
	grade_released BOOL NOT NULL, 
	graded_at DATETIME(6), 
	id VARCHAR(36) NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT uq_submissions_assignment_student UNIQUE (assignment_id, student_id), 
	FOREIGN KEY(assignment_id) REFERENCES assignments (id) ON DELETE CASCADE, 
	FOREIGN KEY(student_id) REFERENCES users (id) ON DELETE CASCADE
)ENGINE=InnoDB CHARSET=utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE INDEX ix_submissions_student_id ON submissions (student_id);

CREATE TABLE attendance_records (
	session_id VARCHAR(36) NOT NULL, 
	student_id VARCHAR(36) NOT NULL, 
	status VARCHAR(20) NOT NULL, 
	id VARCHAR(36) NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT uq_attendance_records_session_student UNIQUE (session_id, student_id), 
	FOREIGN KEY(session_id) REFERENCES attendance_sessions (id) ON DELETE CASCADE, 
	FOREIGN KEY(student_id) REFERENCES users (id) ON DELETE CASCADE
)ENGINE=InnoDB CHARSET=utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE INDEX ix_attendance_records_student_id ON attendance_records (student_id);

CREATE TABLE course_markets (
	id VARCHAR(36) NOT NULL,
	course_id VARCHAR(36) NOT NULL,
	why_important TEXT NOT NULL,
	department_importance TEXT NOT NULL,
	recommended_courses JSON NOT NULL,
	projects JSON NOT NULL,
	resources JSON NOT NULL,
	published BOOL NOT NULL DEFAULT 0,
	agreement_confirmed BOOL NOT NULL DEFAULT 0,
	published_by VARCHAR(36),
	published_at DATETIME(6),
	updated_at DATETIME(6) NOT NULL,
	PRIMARY KEY (id),
	CONSTRAINT uq_course_markets_course UNIQUE (course_id),
	FOREIGN KEY(course_id) REFERENCES courses (id) ON DELETE CASCADE,
	FOREIGN KEY(published_by) REFERENCES users (id) ON DELETE SET NULL
)ENGINE=InnoDB CHARSET=utf8mb4 COLLATE utf8mb4_unicode_ci;
