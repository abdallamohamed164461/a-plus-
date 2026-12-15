/**
 * Renders published market guidance shared by student and doctor course pages.
 */

import { API_BASE_URL } from "../config.js";
import { STRINGS } from "../config/strings.js";
import { createEmptyState } from "./empty-state.js";

/** Creates the market content card without trusting or injecting supplied HTML. */
export function createCourseMarketContent(market) {
  const card = document.createElement("article");
  card.className = "card page-stack";
  const heading = document.createElement("h3");
  heading.textContent = STRINGS.courses.market;
  card.append(heading);

  if (!market) {
    card.append(createEmptyState(STRINGS.courses.marketEmpty));
    return card;
  }

  if (market.is_starter_content) {
    const note = document.createElement("p");
    note.textContent = STRINGS.courses.marketStarterNote;
    card.append(note);
  }

  appendTextSection(card, STRINGS.courses.marketWhy, market.why_important);
  appendTextSection(card, STRINGS.courses.marketDepartment, market.department_importance);
  appendListSection(card, STRINGS.courses.marketRecommended, market.recommended_courses);
  appendListSection(card, STRINGS.courses.marketProjects, market.projects);
  appendResources(card, market.resources);
  return card;
}

function appendTextSection(parent, label, content) {
  if (!content) return;
  const section = document.createElement("section");
  const heading = document.createElement("h4");
  heading.textContent = label;
  const text = document.createElement("p");
  text.textContent = content;
  section.append(heading, text);
  parent.append(section);
}

function appendListSection(parent, label, items) {
  if (!Array.isArray(items) || items.length === 0) return;
  const section = document.createElement("section");
  const heading = document.createElement("h4");
  heading.textContent = label;
  const list = document.createElement("ul");
  for (const item of items) {
    const row = document.createElement("li");
    row.textContent = item;
    list.append(row);
  }
  section.append(heading, list);
  parent.append(section);
}

function appendResources(parent, resources) {
  if (!Array.isArray(resources) || resources.length === 0) return;
  const section = document.createElement("section");
  const heading = document.createElement("h4");
  heading.textContent = STRINGS.courses.marketResources;
  const list = document.createElement("ul");
  for (const resource of resources) {
    if (!resource?.title || !resource?.url) continue;
    const resolvedUrl = resource.url.startsWith("/")
      ? `${API_BASE_URL}${resource.url}`
      : resource.url;
    let parsedUrl;
    try {
      parsedUrl = new URL(resolvedUrl);
    } catch {
      continue;
    }
    if (!["http:", "https:"].includes(parsedUrl.protocol)) continue;
    const item = document.createElement("li");
    const link = document.createElement("a");
    link.href = parsedUrl.href;
    link.target = "_blank";
    link.rel = "noopener noreferrer";
    link.textContent = resource.title;
    item.append(link);
    list.append(item);
  }
  if (list.childElementCount) section.append(heading, list);
  if (section.childElementCount) parent.append(section);
}
