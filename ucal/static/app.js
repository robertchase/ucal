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

/** Current week start (Monday at midnight, local time). */
let currentWeekStart = getMondayOfWeek(new Date());

/* ── Bootstrap ─────────────────────────────────────────────── */

document.addEventListener("DOMContentLoaded", async () => {
  setupNavigation();
  buildGridShell();
  const authed = await checkAuth();
  if (authed) {
    await loadWeek();
  }
  updateNowLine();
  setInterval(updateNowLine, 60_000);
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
    loadWeek();
  });
  document.getElementById("btn-next").addEventListener("click", () => {
    currentWeekStart = addDays(currentWeekStart, 7);
    loadWeek();
  });
  document.getElementById("btn-today").addEventListener("click", () => {
    currentWeekStart = getMondayOfWeek(new Date());
    loadWeek();
  });
}

/* ── Data loading ──────────────────────────────────────────── */

async function loadWeek() {
  const weekEnd = addDays(currentWeekStart, 7);
  updateWeekRangeLabel(currentWeekStart, addDays(currentWeekStart, 6));
  buildGridShell();

  try {
    const params = new URLSearchParams({
      start: toISOLocal(currentWeekStart),
      end: toISOLocal(weekEnd),
    });
    const resp = await fetch(`/api/events?${params}`);
    if (!resp.ok) return;
    const events = await resp.json();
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
  const alldayEvents = events.filter((e) => e.all_day);
  const timedEvents = events.filter((e) => !e.all_day);

  renderAllDayEvents(alldayEvents);
  renderTimedEvents(timedEvents);
  updateNowLine();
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
