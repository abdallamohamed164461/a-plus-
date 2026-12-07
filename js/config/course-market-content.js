/**
 * Starter market guidance for the six uploaded AI Level 2 subjects.
 * The text summarizes lecture topics and can be replaced by the course doctor.
 */

const RESOURCE_ROOT = "/uploads/lectures/";

export const AI_LEVEL_2_MARKET_CONTENT = [
  {
    aliases: ["data structures", "data structures and algorithms", "data structure and algorithms"],
    why_important: "Data structures organize information so software can store, retrieve, and update it efficiently. The uploaded lectures cover pointers, linked lists, stacks, and queues—the building blocks behind many everyday systems.",
    department_importance: "These foundations support later AI and software courses: algorithms need suitable representations, while search, scheduling, and data-processing systems depend on efficient collections.",
    recommended_courses: ["Algorithms and Complexity", "Operating Systems", "Artificial Intelligence"],
    projects: [
      "Build a linked-list playlist with insert, remove, search, and traversal operations.",
      "Create a stack-based expression evaluator and explain its time complexity.",
      "Simulate a service desk with a queue and compare first-come-first-served policies.",
    ],
    resources: [
      { title: "Classes, pointers, and ADTs", url: `${RESOURCE_ROOT}846053d076_Lecture_1_Classes_Pointers_ADT_Interactive.pdf` },
      { title: "Linked lists", url: `${RESOURCE_ROOT}a3dcd28fb9_Lecture_2_Linked_Lists.pdf` },
      { title: "Stacks", url: `${RESOURCE_ROOT}edf10478b7_Lecture_3_Stacks.pdf` },
      { title: "Queues", url: `${RESOURCE_ROOT}fc6669c2b1_Lecture_4_Queue_Interactive_[Repaired].pdf` },
    ],
  },
  {
    aliases: ["database systems", "databases", "database"],
    why_important: "Database concepts and SQL provide a reliable way to model, query, and maintain structured information. The uploaded chapters introduce relational data and the SQL operations used by real applications.",
    department_importance: "AI projects rely on trustworthy, well-organized data. Database foundations help the department build applications that preserve data quality, support reporting, and scale beyond prototype files.",
    recommended_courses: ["Advanced Database Systems", "Data Warehousing", "Data Engineering"],
    projects: [
      "Design and normalize a course-registration database, then document its keys and relationships.",
      "Write SQL reports for enrollment and attendance, including joins, grouping, and constraints.",
      "Build a small CRUD application that validates data before saving it to a relational database.",
    ],
    resources: [
      { title: "Database foundations and SQL", url: `${RESOURCE_ROOT}1cc8b9bca7_EbtsamDBCh1.pdf` },
      { title: "Database chapter 3", url: `${RESOURCE_ROOT}dd927ebf67_EbtsamDBCh03.pdf` },
      { title: "Basic SQL", url: `${RESOURCE_ROOT}1b8081eccc_Ch6_Basic_SQL.pdf` },
    ],
  },
  {
    aliases: ["software engineering", "software development methodologies", "software architecture"],
    why_important: "Software engineering turns an idea into a maintainable product through requirements, design, teamwork, and disciplined development. The uploaded lectures introduce development methodologies and Agile practices.",
    department_importance: "These practices help department teams deliver dependable projects, collaborate across roles, and turn AI prototypes into software that can be tested, maintained, and used.",
    recommended_courses: ["Software Architecture", "Software Testing", "DevOps and Cloud Computing"],
    projects: [
      "Plan a small student-services app with user stories, a prioritized backlog, and acceptance criteria.",
      "Deliver a working feature in two short Agile iterations and record feedback between iterations.",
      "Create a lightweight architecture and test plan for an AI-powered campus helper.",
    ],
    resources: [
      { title: "Software development methodologies", url: `${RESOURCE_ROOT}3dbb54f0a6_Lecture_1__-_Software_Development_Methodologies.pdf` },
      { title: "Agile software development", url: `${RESOURCE_ROOT}bafa098256_Lecture_2-__Agile_Software_Development.pdf` },
    ],
  },
  {
    aliases: ["information security", "cyber security", "cybersecurity", "security"],
    why_important: "Information security protects confidentiality, integrity, and availability. The uploaded lectures cover security principles and historical cryptography, including DES and 3DES; those ciphers are useful for study, not for new production systems.",
    department_importance: "Security is essential when AI and software systems handle student, research, or institutional data. It helps the department teach responsible design and protect projects throughout their lifecycle.",
    recommended_courses: ["Network Security", "Applied Cryptography", "Secure Software Engineering"],
    projects: [
      "Threat-model a student portal and map risks to practical mitigations.",
      "Build a secure file-sharing prototype using a maintained modern cryptography library.",
      "Compare DES/3DES with modern standards in a short security analysis without using legacy ciphers for protection.",
    ],
    resources: [
      { title: "Information security foundations", url: `${RESOURCE_ROOT}d9924e086c_lec_1.pdf` },
      { title: "Information security lecture 2", url: `${RESOURCE_ROOT}5253edfa73_lec_2.pdf` },
      { title: "Information security lecture 3", url: `${RESOURCE_ROOT}533fdcea6d_lec_3.pdf` },
      { title: "DES and 3DES (historical study)", url: `${RESOURCE_ROOT}d007120826_lec_4_,_5.pdf` },
    ],
  },
  {
    aliases: ["digital circuits", "digital circuit", "digital logic", "digital logic design", "digital electronics"],
    why_important: "Digital circuits explain how Boolean logic and electronic components represent and process information. Understanding the layer beneath software makes hardware behavior and system constraints less mysterious.",
    department_importance: "This foundation connects AI software to the computing hardware it runs on and prepares students for embedded systems, computer architecture, and hardware-aware computing.",
    recommended_courses: ["Computer Organization and Architecture", "Embedded Systems", "Computer Networks"],
    projects: [
      "Design and test a combinational logic circuit from a truth table.",
      "Implement a binary adder and document its inputs, outputs, and test cases.",
      "Model a simple traffic-light controller as a finite-state machine.",
    ],
    resources: [
      { title: "Digital circuits — part 1", url: `${RESOURCE_ROOT}e58096dfea_Digital_Circuits_Ch1_P1.pdf` },
      { title: "Digital circuits — part 2", url: `${RESOURCE_ROOT}f3504e27d6_Digital_Circuit_Ch1_P2.pdf` },
    ],
  },
  {
    aliases: ["probability", "probability and statistics", "probability & statistics", "statistics"],
    why_important: "Probability provides a language for uncertainty. The uploaded material covers sample spaces, events, counting, conditional probability, independence, and Bayes' theorem.",
    department_importance: "AI systems make predictions from uncertain evidence. Probability helps students reason about model outputs, evaluate data, and distinguish a confident result from a reliable one.",
    recommended_courses: ["Statistics for Data Science", "Machine Learning", "Data Mining"],
    projects: [
      "Use Bayes' theorem to build and evaluate a small spam-classification demonstration.",
      "Write a Monte Carlo simulation and compare its estimate with an analytical probability.",
      "Analyze a sample dataset and explain how uncertainty affects a model's evaluation.",
    ],
    resources: [
      { title: "Probability: events, conditional probability, and Bayes' theorem", url: `${RESOURCE_ROOT}7517a452ea_Lec1_261006_012156.pdf` },
      { title: "Counting rules, permutations, and combinations", url: `${RESOURCE_ROOT}7c2f8d84f0_Lec2_260929_125955.pdf` },
    ],
  },
];

/** Returns a copy of starter content when a course title identifies a known subject. */
export function getCourseMarketTemplate(course) {
  const title = String(course?.title || "").toLowerCase().replace(/[^a-z0-9]+/g, " ").trim();
  const match = AI_LEVEL_2_MARKET_CONTENT.find(({ aliases }) =>
    aliases.some((alias) => {
      const normalizedAlias = alias.toLowerCase().replace(/[^a-z0-9]+/g, " ").trim();
      return title === normalizedAlias || title.includes(normalizedAlias);
    })
  );
  if (!match) return null;

  const { aliases: _aliases, ...content } = match;
  return {
    ...content,
    recommended_courses: [...content.recommended_courses],
    projects: [...content.projects],
    resources: content.resources.map((resource) => ({ ...resource })),
    is_starter_content: true,
  };
}
