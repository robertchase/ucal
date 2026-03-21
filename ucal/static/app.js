/* ucal — Phase 1 frontend */

/** Hours displayed in the grid (6 AM to 10 PM). */
const START_HOUR = 6;
const END_HOUR = 22;
const HOUR_HEIGHT = 60; // must match --hour-height in CSS
const DAY_NAMES = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"];
const MONTH_NAMES = [
  "Jan", "Feb", "Mar", "Apr", "May", "Jun",
  "Jul", "Aug", "Sep", "Oct", "Nov", "Dec",
];

/** Regex to detect sunrise/sunset calendar events. */
const SUN_RE = /Sunrise:\s*([\d:]+\s*[ap]m),\s*Sunset:\s*([\d:]+\s*[ap]m)/i;

/** Regex to detect Day of Year events. */
const DOY_RE = /Day\s+(\d+)\s+of\s+\d{4}/i;

/** Regex to detect age events (title format: "<days> {<factors>}"). */
const AGE_RE = /(\d+)\s+\{([^}]*)\}/;

/** Current week start (Monday at midnight, local time). */
let currentWeekStart = getWeekFromHash() || getMondayOfWeek(new Date());

/** ISO timestamp of when the currently displayed data was cached. */
let lastCachedAt = null;

/** Interval ID for the cache-age ticker. */
let cacheAgeTicker = null;

/* ── Bootstrap ─────────────────────────────────────────────── */

document.addEventListener("DOMContentLoaded", async () => {
  setWeekHash(currentWeekStart);
  setupNavigation();
  buildGridShell();
  const authed = await checkAuth();
  if (authed) {
    await loadWeek(); // use cache; refresh icon bypasses it
  }
  updateNowLine();
  setInterval(updateNowLine, 60_000);
  cacheAgeTicker = setInterval(updateCacheAge, 10_000);
});

/* ── Auth ──────────────────────────────────────────────────── */

async function checkAuth() {
  try {
    const resp = await fetch("/auth/status");
    const data = await resp.json();
    const banner = document.getElementById("auth-banner");
    const status = document.getElementById("auth-status");
    if (data.authenticated) {
      banner.hidden = true;
      status.textContent = "Connected";
      return true;
    } else {
      banner.hidden = false;
      status.textContent = "";
      return false;
    }
  } catch {
    return false;
  }
}

/* ── Navigation ────────────────────────────────────────────── */

function setupNavigation() {
  document.getElementById("btn-prev").addEventListener("click", () => {
    currentWeekStart = addDays(currentWeekStart, -7);
    setWeekHash(currentWeekStart);
    loadWeek();
  });
  document.getElementById("btn-next").addEventListener("click", () => {
    currentWeekStart = addDays(currentWeekStart, 7);
    setWeekHash(currentWeekStart);
    loadWeek();
  });
  document.getElementById("btn-today").addEventListener("click", () => {
    currentWeekStart = getMondayOfWeek(new Date());
    setWeekHash(currentWeekStart);
    loadWeek();
  });
  document.getElementById("btn-refresh").addEventListener("click", async () => {
    const btn = document.getElementById("btn-refresh");
    btn.classList.add("spinning");
    await loadWeek(true);
    btn.classList.remove("spinning");
  });
}

/* ── Data loading ──────────────────────────────────────────── */

async function loadWeek(refresh = false) {
  const weekEnd = addDays(currentWeekStart, 7);
  updateWeekRangeLabel(currentWeekStart, addDays(currentWeekStart, 6));
  buildGridShell();

  try {
    const params = new URLSearchParams({
      start: toISOLocal(currentWeekStart),
      end: toISOLocal(weekEnd),
    });
    if (refresh) params.set("refresh", "true");
    const resp = await fetch(`/api/events?${params}`);
    if (!resp.ok) return;
    const events = await resp.json();
    lastCachedAt = resp.headers.get("X-Cached-At");
    updateCacheAge();
    renderEvents(events);
  } catch {
    // Network error — grid stays empty
  }
}

/* ── Grid rendering ────────────────────────────────────────── */

function buildGridShell() {
  const grid = document.getElementById("week-grid");
  const alldayGrid = document.getElementById("allday-grid");
  grid.innerHTML = "";
  alldayGrid.innerHTML = "";

  const today = new Date();
  const todayStr = dateStr(today);

  // Header row (grid row 1): empty corner + 7 day headers
  const corner = document.createElement("div");
  corner.className = "time-header";
  corner.style.gridRow = "1";
  corner.style.gridColumn = "1";
  grid.appendChild(corner);

  for (let d = 0; d < 7; d++) {
    const date = addDays(currentWeekStart, d);
    const hdr = document.createElement("div");
    hdr.className = "day-header";
    hdr.style.gridRow = "1";
    hdr.style.gridColumn = `${d + 2}`;
    if (dateStr(date) === todayStr) hdr.classList.add("today");
    hdr.innerHTML = `
      <div class="day-name">${DAY_NAMES[date.getDay()]}</div>
      <div class="day-number">${date.getDate()}</div>
    `;
    grid.appendChild(hdr);

    // All-day column placeholder
    const alldayCol = document.createElement("div");
    alldayCol.className = "allday-col";
    alldayCol.dataset.dayIndex = d;
    alldayGrid.appendChild(alldayCol);
  }

  // Hour rows (grid rows 2+): time label + 7 day cells
  // Explicit grid placement prevents day-column overlays from
  // interfering with auto-placement.
  for (let h = START_HOUR; h < END_HOUR; h++) {
    const row = h - START_HOUR + 2;

    const label = document.createElement("div");
    label.className = "time-label";
    label.style.gridRow = `${row}`;
    label.style.gridColumn = "1";
    label.innerHTML = `<span>${formatHour(h)}</span>`;
    grid.appendChild(label);

    for (let d = 0; d < 7; d++) {
      const cell = document.createElement("div");
      cell.className = "hour-cell";
      cell.style.gridRow = `${row}`;
      cell.style.gridColumn = `${d + 2}`;
      cell.dataset.hour = h;
      cell.dataset.day = d;
      grid.appendChild(cell);
    }
  }

  // Overlay day columns for absolute-positioned events
  for (let d = 0; d < 7; d++) {
    const col = document.createElement("div");
    col.className = "day-column";
    col.id = `day-col-${d}`;
    col.style.gridColumn = `${d + 2}`;
    col.style.gridRow = `2 / ${2 + (END_HOUR - START_HOUR)}`;
    grid.appendChild(col);
  }
}

/* ── Event rendering ───────────────────────────────────────── */

function renderEvents(events) {
  let alldayEvents = events.filter((e) => e.all_day);
  const timedEvents = events.filter((e) => !e.all_day);

  // Extract special events for today only
  const todayStr = dateStr(new Date());

  const sunMatch = extractSunTimes(alldayEvents, todayStr);
  if (sunMatch) {
    alldayEvents = alldayEvents.filter((e) => e !== sunMatch.event);
    injectSunTimes(sunMatch.sunrise, sunMatch.sunset);
  }

  const doyMatch = extractDoy(alldayEvents, todayStr);
  if (doyMatch) {
    alldayEvents = alldayEvents.filter((e) => e !== doyMatch.event);
    injectDoy(doyMatch.dayNum);
  }

  const ageMatch = extractAge(alldayEvents, todayStr);
  if (ageMatch) {
    alldayEvents = alldayEvents.filter((e) => e !== ageMatch.event);
    injectAge(ageMatch.days, ageMatch.factors);
  }

  // Hide "prime" calendar events for today
  alldayEvents = alldayEvents.filter((e) => {
    if (!coversDate(e, todayStr)) return true;
    return !(e.calendar_name && e.calendar_name.toLowerCase() === "prime");
  });

  renderAllDayEvents(alldayEvents);
  renderTimedEvents(timedEvents);
  updateNowLine();
}

/** Find a sunrise/sunset event that falls on the given date string. */
function extractSunTimes(alldayEvents, targetDateStr) {
  for (const event of alldayEvents) {
    const m = SUN_RE.exec(event.title);
    if (!m) continue;
    if (coversDate(event, targetDateStr)) {
      return { sunrise: m[1], sunset: m[2], event };
    }
  }
  return null;
}

/** Inject a sun-times line into today's day header. */
function injectSunTimes(sunrise, sunset) {
  const todayHeader = document.querySelector(".day-header.today");
  if (!todayHeader) return;
  const existing = todayHeader.querySelector(".sun-times");
  if (existing) existing.remove();

  const el = document.createElement("div");
  el.className = "sun-times";
  el.textContent = `\u25d0 ${sunrise} \u00b7 ${sunset} \u25d1`;
  el.title = `Sunrise ${sunrise}, Sunset ${sunset}`;
  todayHeader.appendChild(el);
}

/** Check whether an all-day event covers a given date string. */
function coversDate(event, dateString) {
  const startDate = new Date(event.start + "T00:00:00");
  const endDate = new Date(event.end + "T00:00:00");
  const target = new Date(dateString + "T00:00:00");
  return target >= startDate && target < endDate;
}

/** Find a Day of Year event that falls on the given date. */
function extractDoy(alldayEvents, targetDateStr) {
  for (const event of alldayEvents) {
    const m = DOY_RE.exec(event.title);
    if (!m) continue;
    if (coversDate(event, targetDateStr)) {
      return { dayNum: parseInt(m[1], 10), event };
    }
  }
  return null;
}

/** Inject the day-of-year number into today's day header. */
function injectDoy(dayNum) {
  const todayHeader = document.querySelector(".day-header.today");
  if (!todayHeader) return;
  const existing = todayHeader.querySelector(".day-of-year");
  if (existing) existing.remove();

  const el = document.createElement("div");
  el.className = "day-of-year";
  el.textContent = `day ${dayNum}`;
  todayHeader.appendChild(el);
}

/** Find an age event (calendar_name "age") that falls on the given date. */
function extractAge(alldayEvents, targetDateStr) {
  for (const event of alldayEvents) {
    if (!(event.calendar_name && event.calendar_name.toLowerCase() === "age")) continue;
    const m = AGE_RE.exec(event.title);
    if (!m) continue;
    if (coversDate(event, targetDateStr)) {
      const days = parseInt(m[1], 10);
      const factorsStr = m[2].trim();
      let factors;
      if (factorsStr.toLowerCase() === "prime") {
        factors = [days];
      } else {
        factors = factorsStr ? factorsStr.split(/\s+/).map(Number) : [];
      }
      return { days, factors, event };
    }
  }
  return null;
}

/** Format and inject an age line into today's day header. */
function injectAge(days, factors) {
  const todayHeader = document.querySelector(".day-header.today");
  if (!todayHeader) return;
  const existing = todayHeader.querySelector(".age-info");
  if (existing) existing.remove();

  let text;
  if (factors.length === 1 && factors[0] === days) {
    text = `${days} is Prime`;
  } else if (factors.length > 0) {
    text = `${days} = ${factors.join(" \u00d7 ")}`;
  } else {
    text = `${days}`;
  }

  const el = document.createElement("div");
  el.className = "age-info";
  el.textContent = text;
  todayHeader.appendChild(el);
}

function renderAllDayEvents(events) {
  for (const event of events) {
    const startDate = new Date(event.start + "T00:00:00");
    const endDate = new Date(event.end + "T00:00:00");

    for (let d = 0; d < 7; d++) {
      const dayDate = addDays(currentWeekStart, d);
      if (dayDate >= startDate && dayDate < endDate) {
        const col = document.querySelector(
          `.allday-col[data-day-index="${d}"]`
        );
        if (!col) continue;
        const el = document.createElement("div");
        el.className = "allday-event";
        el.style.backgroundColor = event.calendar_color;
        el.textContent = event.title;
        el.title = event.title;
        col.appendChild(el);
      }
    }
  }
}

function renderTimedEvents(events) {
  for (const event of events) {
    const start = new Date(event.start);
    const end = new Date(event.end);

    const dayIndex = getDayIndex(start);
    if (dayIndex < 0 || dayIndex > 6) continue;

    const col = document.getElementById(`day-col-${dayIndex}`);
    if (!col) continue;

    const startMinutes = start.getHours() * 60 + start.getMinutes();
    const endMinutes = end.getHours() * 60 + end.getMinutes();
    const topMinutes = startMinutes - START_HOUR * 60;
    const duration = Math.max(endMinutes - startMinutes, 15);

    const top = (topMinutes / 60) * HOUR_HEIGHT;
    const height = (duration / 60) * HOUR_HEIGHT;

    const el = document.createElement("div");
    el.className = "event";
    el.style.top = `${top}px`;
    el.style.height = `${height}px`;
    el.style.backgroundColor = event.calendar_color;

    const timeStr = formatTime(start) + " – " + formatTime(end);
    el.innerHTML = `
      <div class="event-time">${timeStr}</div>
      <div class="event-title">${escapeHtml(event.title)}</div>
    `;
    el.title = `${event.title}\n${timeStr}\n${event.calendar_name}`;

    col.appendChild(el);
  }
}

/* ── Now indicator ─────────────────────────────────────────── */

function updateNowLine() {
  document.querySelectorAll(".now-line").forEach((el) => el.remove());

  const now = new Date();
  const dayIndex = getDayIndex(now);
  if (dayIndex < 0 || dayIndex > 6) return;

  const col = document.getElementById(`day-col-${dayIndex}`);
  if (!col) return;

  const minutes = now.getHours() * 60 + now.getMinutes();
  const topMinutes = minutes - START_HOUR * 60;
  if (topMinutes < 0 || topMinutes > (END_HOUR - START_HOUR) * 60) return;

  const top = (topMinutes / 60) * HOUR_HEIGHT;
  const line = document.createElement("div");
  line.className = "now-line";
  line.style.top = `${top}px`;
  col.appendChild(line);
}

/* ── Cache age indicator ───────────────────────────────────── */

function updateCacheAge() {
  const el = document.getElementById("cache-age");
  if (!el || !lastCachedAt) {
    if (el) el.textContent = "";
    return;
  }

  const cachedDate = new Date(lastCachedAt);
  const ageMs = Date.now() - cachedDate.getTime();
  const ageSec = Math.floor(ageMs / 1000);
  const ageMin = Math.floor(ageSec / 60);
  const ageHr = Math.floor(ageMin / 60);

  let label;
  if (ageSec < 10) label = "just now";
  else if (ageSec < 60) label = `${ageSec}s ago`;
  else if (ageMin < 60) label = `${ageMin}m ago`;
  else label = `${ageHr}h ${ageMin % 60}m ago`;

  el.textContent = `cached ${label}`;

  // Color tiers: neutral → light red (>1h) → dark red (>6h)
  if (ageHr >= 6) el.className = "cache-age cache-age-stale";
  else if (ageHr >= 1) el.className = "cache-age cache-age-warn";
  else el.className = "cache-age";
}

/* ── URL hash state ────────────────────────────────────────── */

/** Read week start from URL hash (e.g. #week=2026-02-23). */
function getWeekFromHash() {
  const match = location.hash.match(/week=(\d{4}-\d{2}-\d{2})/);
  if (!match) return null;
  const d = new Date(match[1] + "T00:00:00");
  if (isNaN(d.getTime())) return null;
  return getMondayOfWeek(d);
}

/** Write current week to URL hash without triggering navigation. */
function setWeekHash(monday) {
  const iso = dateStr(monday);
  history.replaceState(null, "", `#week=${iso}`);
}

/* ── Helpers ───────────────────────────────────────────────── */

function getMondayOfWeek(date) {
  const d = new Date(date);
  d.setHours(0, 0, 0, 0);
  const day = d.getDay();
  const diff = day === 0 ? -6 : 1 - day; // Monday = 1
  d.setDate(d.getDate() + diff);
  return d;
}

function addDays(date, n) {
  const d = new Date(date);
  d.setDate(d.getDate() + n);
  return d;
}

function getDayIndex(date) {
  const d = new Date(date);
  d.setHours(0, 0, 0, 0);
  const weekStart = new Date(currentWeekStart);
  weekStart.setHours(0, 0, 0, 0);
  const diff = Math.round((d - weekStart) / 86_400_000);
  return diff;
}

function dateStr(date) {
  const y = date.getFullYear();
  const m = String(date.getMonth() + 1).padStart(2, "0");
  const d = String(date.getDate()).padStart(2, "0");
  return `${y}-${m}-${d}`;
}

function toISOLocal(date) {
  // Format as ISO 8601 with timezone offset
  const off = date.getTimezoneOffset();
  const sign = off <= 0 ? "+" : "-";
  const absOff = Math.abs(off);
  const hh = String(Math.floor(absOff / 60)).padStart(2, "0");
  const mm = String(absOff % 60).padStart(2, "0");
  return dateStr(date) + `T00:00:00${sign}${hh}:${mm}`;
}

function formatHour(h) {
  if (h === 0) return "12 AM";
  if (h < 12) return `${h} AM`;
  if (h === 12) return "12 PM";
  return `${h - 12} PM`;
}

function formatTime(date) {
  return date.toLocaleTimeString([], { hour: "numeric", minute: "2-digit" });
}

function updateWeekRangeLabel(start, end) {
  const label = document.getElementById("week-range");
  if (start.getMonth() === end.getMonth()) {
    label.textContent =
      `${MONTH_NAMES[start.getMonth()]} ${start.getDate()} – ${end.getDate()}, ${start.getFullYear()}`;
  } else {
    label.textContent =
      `${MONTH_NAMES[start.getMonth()]} ${start.getDate()} – ${MONTH_NAMES[end.getMonth()]} ${end.getDate()}, ${end.getFullYear()}`;
  }
}

function escapeHtml(str) {
  const div = document.createElement("div");
  div.textContent = str;
  return div.innerHTML;
}
