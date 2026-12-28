const API = "/api/admin";
const state = {
  csrf: "",
  timezone: "Europe/Moscow",
  view: "overview",
  mode: window.matchMedia("(max-width: 600px)").matches ? "day" : "week",
  selectedDate: "",
  slots: [],
  page: 1,
  totalPages: 1,
  editingSlot: null,
  activeAppointmentId: null,
  createDates: [],
  dashboardRequestId: 0,
  scheduleRequestId: 0,
  appointmentListRequestId: 0,
  appointmentDetailRequestId: 0,
  confirmedAppointmentId: null,
  cancelSubmitting: false,
  slotFormSubmitting: false
};

const $ = selector => document.querySelector(selector);
const $$ = selector => [...document.querySelectorAll(selector)];
let scheduleNoticeTimer;

function announceScheduleChange(message) {
  const notice = $("[data-schedule-notice]");
  notice.textContent = message;
  notice.hidden = false;
  clearTimeout(scheduleNoticeTimer);
  scheduleNoticeTimer = setTimeout(() => {
    notice.hidden = true;
    notice.textContent = "";
  }, 4000);
}

function make(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined) node.textContent = text;
  return node;
}

function localToday() {
  const parts = new Intl.DateTimeFormat("en-CA", {
    timeZone: state.timezone,
    year: "numeric",
    month: "2-digit",
    day: "2-digit"
  }).formatToParts(new Date());
  const values = Object.fromEntries(parts.map(part => [part.type, part.value]));
  return `${values.year}-${values.month}-${values.day}`;
}

function addDays(date, amount) {
  const [year, month, day] = date.split("-").map(Number);
  return new Date(Date.UTC(year, month - 1, day + amount)).toISOString().slice(0, 10);
}

function dateParts(date) {
  const [year, month, day] = date.split("-").map(Number);
  return { year, month, day };
}

function dateLabel(date, options = {}) {
  const { year, month, day } = dateParts(date);
  return new Intl.DateTimeFormat("ru-RU", {
    timeZone: "UTC",
    day: "numeric",
    month: "short",
    ...options
  }).format(new Date(Date.UTC(year, month - 1, day, 12)));
}

function periodRange() {
  if (state.mode === "day") return { from: state.selectedDate, to: state.selectedDate };
  const { year, month, day } = dateParts(state.selectedDate);
  if (state.mode === "month") {
    return {
      from: new Date(Date.UTC(year, month - 1, 1)).toISOString().slice(0, 10),
      to: new Date(Date.UTC(year, month, 0)).toISOString().slice(0, 10)
    };
  }
  const weekday = (new Date(Date.UTC(year, month - 1, day)).getUTCDay() + 6) % 7;
  const from = addDays(state.selectedDate, -weekday);
  return { from, to: addDays(from, 6) };
}

function messageFrom(data) {
  const detail = data.detail || data.error;
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail)) return detail.map(item => item.msg || "Проверьте поля формы").join(". ");
  if (detail && Array.isArray(detail.conflicts)) {
    return "Время пересекается с существующим интервалом: " + detail.conflicts.map(item => `${item.date} ${item.start}–${item.end}`).join(", ");
  }
  return detail && typeof detail.message === "string" ? detail.message : "Не удалось выполнить операцию. Повторите попытку.";
}

async function api(path, options = {}) {
  const method = (options.method || "GET").toUpperCase();
  const headers = { ...(options.headers || {}) };
  if (["POST", "PATCH", "DELETE", "PUT"].includes(method) && state.csrf) headers["X-CSRF-Token"] = state.csrf;
  const stopLoading = window.DNALoader?.begin({ surface: "admin", size: method === "GET" ? "medium" : "compact", label: "Загрузка" });
  try {
    const { noRedirect = false, ...requestOptions } = options;
    const { response, data: result } = await window.DNALoader.requestJSON(`${API}${path}`, { credentials: "same-origin", cache: "no-store", ...requestOptions, headers });
    const data = result || {};
    if (response.status === 401) {
      if (!noRedirect) window.location.assign("/miniapp/");
      throw Object.assign(new Error("Требуется повторный вход"), { status: 401 });
    }
    if (!response.ok) throw Object.assign(new Error(messageFrom(data)), { status: response.status, code: data.code });
    return data;
  } finally {
    stopLoading?.();
  }
}

function setView(view) {
  state.view = view;
  const labels = { overview: "Обзор", schedule: "Расписание", appointments: "Записи" };
  $("[data-page-title]").textContent = labels[view];
  for (const section of $$("[data-view]")) section.hidden = section.dataset.view !== view;
  for (const button of $$("[data-view-link]")) button.classList.toggle("is-active", button.dataset.viewLink === view);
  $("[data-sidebar]").classList.remove("is-open");
  $("[data-sidebar-toggle]").setAttribute("aria-expanded", "false");
  if (view === "overview") void loadDashboard();
  if (view === "schedule") void loadSchedule();
  if (view === "appointments") void loadAppointments();
}

function renderUpcoming(items, target) {
  target.replaceChildren();
  if (!items.length) {
    target.append(make("p", "admin-empty", "Предстоящих записей пока нет."));
    return;
  }
  for (const item of items) {
    const row = make("article", "admin-upcoming__item");
    row.append(make("time", "", `${dateLabel(item.date, { weekday: "short" })}, ${item.start}–${item.end}`));
    const name = make("button", "admin-patient-link", item.patient_name);
    name.type = "button";
    name.addEventListener("click", () => void showAppointment(item.id));
    row.append(name);
    row.append(make("span", "", `${item.duration_minutes} мин.`));
    const open = make("button", "admin-table__open", "Открыть");
    open.type = "button";
    open.addEventListener("click", () => void showAppointment(item.id));
    row.append(open);
    target.append(row);
  }
}

async function loadDashboard() {
  const requestId = ++state.dashboardRequestId;
  try {
    const data = await api("/dashboard");
    if (requestId !== state.dashboardRequestId) return;
    $("[data-today-count]").textContent = String(data.today_appointments);
    $("[data-upcoming-count]").textContent = String(data.upcoming_appointments);
    $("[data-free-count]").textContent = String(data.free_slots_today);
    const deliveryNotice = $("[data-notification-errors]");
    deliveryNotice.hidden = !(data.notification_errors > 0);
    deliveryNotice.textContent = data.notification_errors > 0
      ? `Есть ${data.notification_errors} ошибок доставки уведомлений Telegram. Проверьте журнал и состояние бота.`
      : "";
    renderUpcoming(data.upcoming, $("[data-dashboard-list]"));
  } catch (error) {
    if (requestId !== state.dashboardRequestId) return;
    const target = $("[data-dashboard-list]");
    target.replaceChildren(make("p", "admin-empty", error.message));
  } finally {
    document.querySelector("dna-loader[data-initial-loader]")?.remove();
  }
}

function renderMonth() {
  const container = $("[data-schedule-view]");
  const calendar = make("div", "calendar-month");
  container.replaceChildren(calendar);
  const range = periodRange();
  const { year, month } = dateParts(range.from);
  for (const weekday of ["Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс"]) {
    calendar.append(make("div", "calendar-month__weekday", weekday));
  }
  const firstWeekday = (new Date(Date.UTC(year, month - 1, 1)).getUTCDay() + 6) % 7;
  for (let blank = 0; blank < firstWeekday; blank += 1) calendar.append(make("span", "calendar-month__day is-empty", ""));
  const days = new Date(Date.UTC(year, month, 0)).getUTCDate();
  const today = localToday();
  for (let day = 1; day <= days; day += 1) {
    const date = new Date(Date.UTC(year, month - 1, day)).toISOString().slice(0, 10);
    const items = state.slots.filter(slot => slot.date === date);
    const free = items.filter(slot => !slot.is_past && slot.is_available && !slot.appointments.some(a => a.status === "booked")).length;
    const booked = items.filter(slot => slot.appointments.some(a => a.status === "booked")).length;
    const button = make("button", `calendar-month__day${date === today ? " is-today" : ""}${date === state.selectedDate ? " is-selected" : ""}`);
    button.type = "button";
    if (date === today) button.setAttribute("aria-current", "date");
    button.append(make("strong", "", String(day)));
    button.setAttribute("aria-label", `${dateLabel(date, { month: "long", year: "numeric" })}, свободно: ${free}, записей: ${booked}`);
    const indicators = make("span", "calendar-month__indicators");
    if (free) indicators.append(make("span", "calendar-indicator calendar-indicator--free", String(free)));
    if (booked) indicators.append(make("span", "calendar-indicator calendar-indicator--booked", String(booked)));
    button.append(indicators);
    button.addEventListener("click", () => {
      state.selectedDate = date;
      state.mode = "day";
      updateScheduleControls();
      void loadSchedule();
    });
    calendar.append(button);
  }
}

function slotState(slot) {
  const active = slot.appointments.find(item => item.status === "booked");
  const cancelledHistory = slot.appointments.filter(item => item.status === "cancelled");
  const cancelled = [...slot.appointments].reverse().find(item => item.status === "cancelled");
  const isPast = slot.is_past === true;
  const kind = active ? "booked" : isPast ? "past" : slot.is_available ? "free" : cancelled ? "cancelled" : "closed";
  return { active, cancelled, cancelledCount: cancelledHistory.length, isPast, kind };
}

function slotButton(slot, list = false) {
  const details = slotState(slot);
  const button = make("button", `calendar-slot calendar-slot--${details.kind}${list ? " calendar-slot--list" : ""}${details.cancelled ? " calendar-slot--has-history" : ""}`);
  button.type = "button";
  const labels = { free: "Свободно", booked: "Запись подтверждена", closed: "Закрыто", cancelled: "Отменено", past: "Прошло" };
  button.append(make("strong", "", `${slot.start}–${slot.end}`));
  button.append(make("span", "calendar-slot__status", labels[details.kind]));
  if (details.active) button.append(make("span", "calendar-slot__name", details.active.patient_name));
  else if (details.kind === "cancelled" && details.cancelled) button.append(make("span", "calendar-slot__name", details.cancelled.patient_name));
  if (details.cancelledCount && details.kind !== "cancelled") button.append(make("span", "calendar-slot__history", `Отменено ранее: ${details.cancelledCount}`));
  button.setAttribute("aria-label", `${slot.start}–${slot.end}, ${labels[details.kind]}${details.active ? `, ${details.active.patient_name}` : ""}`);
  button.addEventListener("click", () => {
    const history = slot.appointments.filter(item => item.status === "cancelled");
    if (details.active) void showAppointment(details.active.id, { history });
    else if (details.cancelled) void showAppointment(details.cancelled.id, { history, slot: details.isPast ? null : slot });
    else if (!details.isPast) openEditSlot(slot);
  });
  if (details.isPast && !details.active && !details.cancelled) button.disabled = true;
  return button;
}

function compactSchedule() {
  return $("[data-schedule-view]").clientWidth < 900;
}

function renderCompactSchedule() {
  const container = $("[data-schedule-view]");
  container.replaceChildren();
  const range = periodRange();
  if (state.mode === "week") {
    const strip = make("div", "calendar-week-strip");
    strip.setAttribute("aria-label", "Дни недели");
    for (let date = range.from; date <= range.to; date = addDays(date, 1)) {
      const slots = state.slots.filter(slot => slot.date === date);
      const free = slots.filter(slot => slotState(slot).kind === "free").length;
      const booked = slots.filter(slot => slotState(slot).kind === "booked").length;
      const button = make("button", `calendar-week-strip__day${date === localToday() ? " is-today" : ""}`);
      button.type = "button";
      button.setAttribute("aria-pressed", String(date === state.selectedDate));
      button.setAttribute("aria-label", `${dateLabel(date, { weekday: "long" })}, свободно: ${free}, записей: ${booked}`);
      button.append(make("span", "", dateLabel(date, { weekday: "short", day: undefined, month: undefined })), make("strong", "", dateParts(date).day));
      const indicators = make("span", "calendar-month__indicators");
      if (free) indicators.append(make("span", "calendar-indicator calendar-indicator--free", String(free)));
      if (booked) indicators.append(make("span", "calendar-indicator calendar-indicator--booked", String(booked)));
      button.append(indicators);
      button.addEventListener("click", () => {
        state.selectedDate = date;
        updateScheduleControls();
        renderCompactSchedule();
        container.querySelector('[aria-pressed="true"]')?.focus({ preventScroll: true });
      });
      strip.append(button);
    }
    container.append(strip);
    container.append(make("h3", "calendar-list__heading", dateLabel(state.selectedDate, { weekday: "long", day: "numeric", month: "long" })));
  }
  const slots = state.slots.filter(slot => slot.date === state.selectedDate).sort((a, b) => a.start.localeCompare(b.start));
  if (!slots.length) {
    const empty = make("div", "calendar-empty");
    empty.append(make("p", "", "На этот день пока нет интервалов"));
    const add = make("button", "admin-button admin-button--quiet", "Добавить время");
    add.type = "button";
    add.addEventListener("click", () => openAddSlots(state.selectedDate));
    if (state.selectedDate >= localToday()) empty.append(add);
    container.append(empty);
    return;
  }
  const list = make("div", "calendar-day-list");
  for (const slot of slots) list.append(slotButton(slot, true));
  container.append(list);
}

function renderTimeGrid() {
  const container = $("[data-schedule-view]");
  state.compactSchedule = compactSchedule();
  if (state.compactSchedule) { renderCompactSchedule(); return; }
  container.replaceChildren();
  const range = periodRange();
  const days = [];
  for (let date = range.from; date <= range.to; date = addDays(date, 1)) days.push(date);
  const slots = state.slots.filter(slot => days.includes(slot.date));
  if (!slots.length) {
    renderCompactSchedule();
    return;
  }
  const minuteValue = (date, clock) => {
    const [hour, minute] = clock.split(":").map(Number);
    return { day: date, minute: hour * 60 + minute };
  };
  const starts = slots.map(slot => minuteValue(slot.date, slot.start).minute);
  const ends = slots.map(slot => minuteValue(slot.date, slot.end).minute);
  const startHour = Math.floor(Math.min(...starts) / 60);
  const endHour = Math.max(startHour + 1, Math.ceil(Math.max(...ends) / 60));
  const hourCount = Math.max(1, endHour - startHour);
  const pixelsPerMinute = Math.max(2, 44 / Math.min(...slots.map(slot => slot.duration_minutes)));
  const calendar = make("div", "calendar-week");
  calendar.style.setProperty("--hour-size", `${60 * pixelsPerMinute}px`);
  const axis = make("div", "calendar-time-axis");
  axis.style.setProperty("--hour-count", String(hourCount));
  for (let hour = startHour; hour < endHour; hour += 1) axis.append(make("div", "calendar-time-label", `${String(hour).padStart(2, "0")}:00`));
  const columns = make("div", "calendar-days");
  columns.style.setProperty("--day-count", String(days.length));
  for (const date of days) {
    const isToday = date === localToday();
    const column = make("section", `calendar-day${isToday ? " is-today" : ""}`);
    const heading = make("div", "calendar-day__heading");
    heading.append(make("span", "", dateLabel(date, { weekday: "short" })));
    heading.append(make("strong", "", dateLabel(date, { day: "numeric", month: "short" })));
    column.append(heading);
    const track = make("div", "calendar-day__track");
    track.style.height = `${hourCount * 60 * pixelsPerMinute}px`;
    for (const slot of slots.filter(item => item.date === date).sort((a, b) => a.start.localeCompare(b.start))) {
      const details = slotState(slot);
      const card = make("div", `calendar-slot-wrap${details.isPast ? " calendar-slot-wrap--past" : ""}`);
      const [startHourValue, startMinute] = slot.start.split(":").map(Number);
      const top = ((startHourValue * 60 + startMinute) - startHour * 60) * pixelsPerMinute;
      card.style.top = `${Math.max(0, top)}px`;
      card.style.height = `${slot.duration_minutes * pixelsPerMinute}px`;
      card.append(slotButton(slot));
      track.append(card);
    }
    column.append(track);
    columns.append(column);
  }
  calendar.append(axis, columns);
  container.append(calendar);
}

function updateScheduleControls() {
  const range = periodRange();
  const label = state.mode === "month"
    ? new Intl.DateTimeFormat("ru-RU", { month: "long", year: "numeric", timeZone: "UTC" }).format(new Date(`${range.from}T12:00:00Z`))
    : state.mode === "week" ? `${dateLabel(range.from)} — ${dateLabel(range.to, { year: "numeric" })}`
      : dateLabel(state.selectedDate, { weekday: "short", year: "numeric" });
  $("[data-schedule-period-label]").textContent = label;
  $("[data-date-picker]").setAttribute("aria-label", `Выбрать дату, ${label}`);
  for (const button of $$("[data-mode]")) {
    button.classList.toggle("is-active", button.dataset.mode === state.mode);
    button.setAttribute("aria-pressed", String(button.dataset.mode === state.mode));
  }
}

async function loadSchedule() {
  const requestId = ++state.scheduleRequestId;
  updateScheduleControls();
  const range = periodRange();
  const container = $("[data-schedule-view]");
  container.inert = true;
  container.setAttribute("aria-busy", "true");
  try {
    const data = await api(`/schedule?from=${range.from}&to=${range.to}`);
    if (requestId !== state.scheduleRequestId) return;
    state.slots = data.slots;
    if (state.mode === "month") renderMonth();
    else renderTimeGrid();
  } catch (error) {
    if (requestId !== state.scheduleRequestId) return;
    container.replaceChildren(make("p", "admin-empty", error.message));
  } finally {
    if (requestId === state.scheduleRequestId) {
      container.inert = false;
      container.setAttribute("aria-busy", "false");
    }
  }
}

function shiftPeriod(amount) {
  if (state.mode === "day") state.selectedDate = addDays(state.selectedDate, amount);
  else if (state.mode === "week") state.selectedDate = addDays(state.selectedDate, amount * 7);
  else {
    const { year, month } = dateParts(state.selectedDate);
    const next = new Date(Date.UTC(year, month - 1 + amount, 1));
    const day = Math.min(dateParts(state.selectedDate).day, new Date(Date.UTC(next.getUTCFullYear(), next.getUTCMonth() + 1, 0)).getUTCDate());
    state.selectedDate = new Date(Date.UTC(next.getUTCFullYear(), next.getUTCMonth(), day)).toISOString().slice(0, 10);
  }
  void loadSchedule();
}

async function refreshAfterScheduleChange() {
  await Promise.all([loadSchedule(), loadDashboard()]);
  if (state.view === "appointments") await loadAppointments();
}

let scheduleResizeFrame;
window.addEventListener("resize", () => {
  cancelAnimationFrame(scheduleResizeFrame);
  scheduleResizeFrame = requestAnimationFrame(() => {
    if (state.view === "schedule" && state.mode !== "month" && !$("[data-schedule-view]").inert &&
        state.compactSchedule !== compactSchedule()) renderTimeGrid();
  });
});

const scheduleForm = window.AdminSchedule({ state, $, $$, make, api, localToday, announceScheduleChange, refreshAfterScheduleChange });
function openAddSlots(date = null) { scheduleForm.openAdd(date); }
function openEditSlot(slot) { scheduleForm.openEdit(slot); }
async function showAppointment(id, context = {}) {
  if (state.cancelSubmitting) return;
  const requestId = ++state.appointmentDetailRequestId;
  state.activeAppointmentId = id;
  state.confirmedAppointmentId = null;
  for (const selector of ["[data-detail-time]", "[data-detail-service]", "[data-detail-price]"]) {
    $(selector).textContent = "";
  }
  $("[data-detail-status]").textContent = "";
  $("[data-appointment-error]").textContent = "";
  $("[data-cancel-panel]").hidden = true;
  $("[data-start-cancel]").hidden = true;
  $("[data-consultation-payment]").hidden = true;
  $("[data-consultation-payment-state]").disabled = false;
  $("[data-consultation-payment-error]").textContent = "";
  const related = $("[data-appointment-related]");
  related.replaceChildren();
  for (const item of context.history || []) {
    if (item.id === id) continue;
    const button = make("button", "admin-button admin-button--quiet", `Отменённая запись · ${item.patient_name}`);
    button.type = "button";
    button.addEventListener("click", () => void showAppointment(item.id, context));
    related.append(button);
  }
  if (context.slot) {
    const button = make("button", "admin-button admin-button--quiet", "Изменить интервал");
    button.type = "button";
    button.addEventListener("click", () => {
      $("[data-appointment-dialog]").close();
      openEditSlot(context.slot);
    });
    related.append(button);
  }
  const questionnaireFields = ["[data-patient-name]", "[data-patient-age]", "[data-patient-weight]", "[data-patient-topic]"];
  for (const selector of questionnaireFields) $(selector).textContent = "—";
  $("[data-patient-error]").textContent = "";
  const dialogLink = $("[data-patient-dialog]");
  dialogLink.hidden = true;
  dialogLink.removeAttribute("href");
  const dialog = $("[data-appointment-dialog]");
  window.AdminUI.openDialog(dialog);
  try {
    const item = await api(`/consultations/${id}`);
    if (requestId !== state.appointmentDetailRequestId || state.activeAppointmentId !== id) return;
    if (item.id !== id) throw new Error("Не удалось подтвердить актуальную запись.");
    state.confirmedAppointmentId = item.id;
    state.confirmedAppointmentStatus = item.status;
    const format = value => value ? new Intl.DateTimeFormat("ru-RU", { dateStyle: "medium", timeStyle: "short", timeZone: state.timezone }).format(new Date(value)) : "Не назначено";
    $("[data-detail-time]").textContent = format(item.starts_at) + (item.ends_at ? " – " + new Intl.DateTimeFormat("ru-RU", { timeStyle: "short", timeZone: state.timezone }).format(new Date(item.ends_at)) : "");
    $("[data-detail-service]").textContent = item.service_name || "—";
    $("[data-detail-price]").textContent = item.price_set === false || item.amount_cents == null ? "—" : new Intl.NumberFormat("ru-RU", { style: "currency", currency: item.currency || "RUB", minimumFractionDigits: 0, maximumFractionDigits: 2 }).format(item.amount_cents / 100);
    $("[data-detail-status]").textContent = ({ scheduled: "Запланирована", moved: "Перенесена", done: "Завершена", no_show: "Не состоялась", canceled: "Отменена", awaiting_booking: "Ожидает записи", time_review: "Время согласуется" })[item.status] || "Статус уточняется";
    const payment = $("[data-consultation-payment-state]");
    if (["paid", "unpaid", "partial_refund", "refunded"].includes(item.payment_state)) {
      payment.value = payment.dataset.saved = item.payment_state;
      $("[data-save-consultation-payment]").disabled = true;
      $("[data-consultation-payment]").hidden = false;
    }
    const active = ["scheduled", "moved", "awaiting_booking", "time_review"].includes(item.status);
    $("[data-start-cancel]").hidden = !active;
    $("[data-reopen-slot]").checked = false;
    $("[data-reopen-slot]").closest("label").hidden = !["scheduled", "moved"].includes(item.status);
    $("[data-patient-name]").textContent = item.patient_name || "—";
    $("[data-patient-age]").textContent = item.patient_age == null ? "Не указан" : item.patient_age + " лет";
    $("[data-patient-weight]").textContent = item.patient_weight_kg == null ? "Не указан" : item.patient_weight_kg + " кг";
    $("[data-patient-topic]").textContent = item.consultation_topic || "Не указана";
    if (item.dialog_url && /^(https:\/\/t\.me\/[A-Za-z0-9_]{1,32}|tg:\/\/user\?id=\d+)$/.test(item.dialog_url)) {
      dialogLink.href = item.dialog_url;
      dialogLink.hidden = false;
    }
    if (active) {
      const move = make("button", "admin-button admin-button--quiet", "Перенести запись");
      move.type = "button";
      move.addEventListener("click", () => { move.remove(); window.AdminConsole?.mountMove(related, id, async () => {
        dialog.close(); await refreshAfterScheduleChange(); await window.AdminConsole?.refreshCurrent();
      }); });
      related.append(move);
    }
  } catch (error) {
    if (requestId !== state.appointmentDetailRequestId || state.activeAppointmentId !== id) return;
    state.activeAppointmentId = null;
    state.confirmedAppointmentId = null;
    for (const selector of ["[data-detail-time]", "[data-detail-service]", "[data-detail-price]", "[data-detail-status]", ...questionnaireFields]) {
      $(selector).textContent = "";
    }
    $("[data-appointment-error]").textContent = error.message;
  }
}

$("[data-consultation-payment-state]").addEventListener("change", event => {
  $("[data-save-consultation-payment]").disabled = !["paid", "unpaid"].includes(event.target.value) || event.target.value === event.target.dataset.saved;
});
$("[data-save-consultation-payment]").addEventListener("click", async () => {
  const id = state.confirmedAppointmentId;
  if (!id || id !== state.activeAppointmentId) return;
  const requestId = state.appointmentDetailRequestId;
  const payment = $("[data-consultation-payment-state]");
  const save = $("[data-save-consultation-payment]");
  const error = $("[data-consultation-payment-error]");
  const value = payment.value;
  if (save.disabled || !["paid", "unpaid"].includes(value) || value === payment.dataset.saved) return;
  save.disabled = payment.disabled = true;
  error.textContent = "";
  try {
    const result = await api(`/consultations/${id}/payment`, {
      method: "PATCH", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ payment_state: value })
    });
    if (requestId === state.appointmentDetailRequestId && id === state.activeAppointmentId) {
      payment.value = payment.dataset.saved = result.payment_state;
    }
    await window.AdminConsole?.refreshCurrent();
  } catch (failure) {
    if (requestId === state.appointmentDetailRequestId && id === state.activeAppointmentId) error.textContent = failure.message;
  } finally {
    if (requestId === state.appointmentDetailRequestId && id === state.activeAppointmentId) {
      payment.disabled = false;
      save.disabled = payment.value === payment.dataset.saved;
    }
  }
});

for (const button of $$("[data-close-appointment]")) button.addEventListener("click", () => $("[data-appointment-dialog]").close());
$("[data-appointment-dialog]").addEventListener("close", () => {
  for (const selector of ["[data-patient-name]", "[data-patient-age]", "[data-patient-weight]", "[data-patient-topic]", "[data-detail-service]", "[data-detail-price]", "[data-detail-time]"]) {
    $(selector).textContent = "";
  }
  const link = $("[data-patient-dialog]");
  link.hidden = true;
  link.removeAttribute("href");
  $("[data-appointment-related]").replaceChildren();
  state.appointmentDetailRequestId += 1;
  state.activeAppointmentId = null;
  state.confirmedAppointmentId = null;
});
$("[data-appointment-dialog]").addEventListener("cancel", event => {
  if (state.cancelSubmitting) event.preventDefault();
});
function setCancelBusy(busy) {
  state.cancelSubmitting = busy;
  for (const selector of ["[data-close-appointment]", "[data-start-cancel]", "[data-cancel-back]", "[data-confirm-cancel]", "[data-reopen-slot]"]) {
    for (const control of $$(selector)) control.disabled = busy;
  }
}
$("[data-start-cancel]").addEventListener("click", () => {
  if (state.cancelSubmitting || !state.confirmedAppointmentId || state.confirmedAppointmentId !== state.activeAppointmentId) return;
  $("[data-cancel-panel]").hidden = false;
});
$("[data-cancel-back]").addEventListener("click", () => {
  if (!state.cancelSubmitting) $("[data-cancel-panel]").hidden = true;
});
$("[data-confirm-cancel]").addEventListener("click", async () => {
  const appointmentId = state.confirmedAppointmentId;
  if (state.cancelSubmitting || !appointmentId || appointmentId !== state.activeAppointmentId) return;
  setCancelBusy(true);
  try {
    const hasSlot = ["scheduled", "moved"].includes(state.confirmedAppointmentStatus);
    await api(hasSlot ? `/appointments/${appointmentId}/cancel` : `/consultations/${appointmentId}/status`, {
      method: hasSlot ? "POST" : "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(hasSlot ? { reopen_slot: $("[data-reopen-slot]").checked } : { status: "canceled" })
    });
    $("[data-appointment-dialog]").close();
    await refreshAfterScheduleChange();
    await window.AdminConsole?.refreshCurrent();
  } catch (error) {
    if (state.activeAppointmentId === appointmentId && state.confirmedAppointmentId === appointmentId) {
      $("[data-appointment-error]").textContent = error.message;
    }
  } finally {
    setCancelBusy(false);
  }
});

function renderAppointments(data) {
  const body = $("[data-appointments-body]");
  body.replaceChildren();
  if (!data.items.length) {
    const row = make("tr");
    const cell = make("td", "", "Записей не найдено.");
    cell.colSpan = 6;
    row.append(cell);
    body.append(row);
  }
  for (const item of data.items) {
    const row = make("tr");
    row.classList.add("is-clickable");
    row.tabIndex = 0;
    row.setAttribute("aria-label", `Открыть запись: ${item.patient_name}`);
    row.addEventListener("click", () => void showAppointment(item.id));
    row.addEventListener("keydown", event => {
      if (event.target !== row) return;
      if (event.key === "Enter" || event.key === " ") {
        event.preventDefault();
        void showAppointment(item.id);
      }
    });
    const values = [dateLabel(item.date, { day: "numeric", month: "short", year: "numeric" }), `${item.start}–${item.end}`, item.patient_name, `${item.duration_minutes} мин.`];
    const labels = ["Дата", "Время", "Пациент", "Длительность"];
    for (const [index, value] of values.entries()) {
      const cell = make("td", "", index === 2 ? "" : value);
      if (index === 2) {
        const name = make("button", "admin-patient-link", value);
        name.type = "button";
        name.addEventListener("click", event => { event.stopPropagation(); void showAppointment(item.id); });
        cell.append(name);
      }
      cell.dataset.label = labels[index];
      row.append(cell);
    }
    const statusCell = make("td");
    statusCell.dataset.label = "Статус";
    statusCell.append(make("span", `appointment-status${item.status === "cancelled" ? " is-cancelled" : ""}`, item.status === "booked" ? "Активна" : "Отменена"));
    row.append(statusCell);
    const actionCell = make("td");
    const open = make("button", "admin-table__open", "Открыть");
    open.type = "button";
    open.addEventListener("click", event => { event.stopPropagation(); void showAppointment(item.id); });
    actionCell.append(open);
    row.append(actionCell);
    body.append(row);
  }
  state.totalPages = data.pages;
  $("[data-pagination-label]").textContent = `Страница ${data.page} из ${data.pages} · найдено ${data.total}`;
  $("[data-page-prev]").disabled = data.page <= 1;
  $("[data-page-next]").disabled = data.page >= data.pages;
}

async function loadAppointments() {
  const requestId = ++state.appointmentListRequestId;
  const form = $("[data-appointment-filters]");
  const values = new FormData(form);
  const period = values.get("period");
  const params = new URLSearchParams({ period, page: String(state.page), per_page: "25", q: String(values.get("q") || "").trim() });
  if (period === "range") {
    params.set("from", String(values.get("from") || ""));
    params.set("to", String(values.get("to") || ""));
  }
  try {
    const data = await api(`/appointments?${params.toString()}`);
    if (requestId !== state.appointmentListRequestId) return;
    renderAppointments(data);
  } catch (error) {
    if (requestId !== state.appointmentListRequestId) return;
    const body = $("[data-appointments-body]");
    body.replaceChildren();
    const row = make("tr");
    const cell = make("td", "", error.message);
    cell.colSpan = 8;
    row.append(cell);
    body.append(row);
  }
}

$("[data-appointment-filters]").addEventListener("submit", event => {
  event.preventDefault();
  state.page = 1;
  void loadAppointments();
});
$("[name='period']").addEventListener("change", event => {
  const isRange = event.target.value === "range";
  $("[data-range-start]").hidden = !isRange;
  $("[data-range-end]").hidden = !isRange;
});
$("[data-page-prev]").addEventListener("click", () => { state.page = Math.max(1, state.page - 1); void loadAppointments(); });
$("[data-page-next]").addEventListener("click", () => { state.page = Math.min(state.totalPages, state.page + 1); void loadAppointments(); });

for (const button of $$("[data-view-link]")) button.addEventListener("click", () => setView(button.dataset.viewLink));
$("[data-go-schedule]").addEventListener("click", () => setView("schedule"));
$("[data-open-add-from-overview]").addEventListener("click", () => {
  setView("schedule");
  openAddSlots();
});
$("[data-open-add]").addEventListener("click", () => openAddSlots());
for (const button of $$("[data-mode]")) button.addEventListener("click", () => {
  state.mode = button.dataset.mode;
  updateScheduleControls();
  void loadSchedule();
});
$("[data-period-prev]").addEventListener("click", () => shiftPeriod(-1));
$("[data-period-next]").addEventListener("click", () => shiftPeriod(1));
$("[data-period-today]").addEventListener("click", () => { state.selectedDate = localToday(); void loadSchedule(); });
$("[data-date-picker]").addEventListener("click", () => {
  window.AdminUI.openCalendar({ selected: [state.selectedDate], onChange: ([date]) => {
    state.selectedDate = date;
    if (state.mode === "month") state.mode = "day";
    void loadSchedule();
  } });
});
$("[data-sidebar-toggle]").addEventListener("click", event => {
  const sidebar = $("[data-sidebar]");
  const open = !sidebar.classList.contains("is-open");
  sidebar.classList.toggle("is-open", open);
  event.currentTarget.setAttribute("aria-expanded", String(open));
});
$("[data-sidebar-close]").addEventListener("click", () => {
  $("[data-sidebar]").classList.remove("is-open");
  $("[data-sidebar-toggle]").setAttribute("aria-expanded", "false");
  $("[data-sidebar-toggle]").focus();
});
$("[data-logout]").addEventListener("click", async event => {
  event.currentTarget.disabled = true;
  try {
    await api("/auth/logout", { method: "POST" });
    window.location.assign("/admin/login");
  } catch (error) {
    event.currentTarget.disabled = false;
    window.DNALoader?.announce(error.message, { error: true });
  }
});

async function ensureTelegramAdminSession() {
  const initData = window.Telegram?.WebApp?.initData;
  const options = { credentials: "same-origin", cache: "no-store" };
  let result = await window.DNALoader.requestJSON("/api/miniapp/bootstrap", options);
  if (result.response.status === 401 && initData) {
    const login = await window.DNALoader.requestJSON("/api/miniapp/auth/telegram", {
      ...options, method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ init_data: initData })
    });
    if (!login.response.ok) throw Object.assign(new Error("Не удалось войти через Telegram"), { status: login.response.status });
    result = await window.DNALoader.requestJSON("/api/miniapp/bootstrap", options);
  }
  if (!result.response.ok || !result.data?.is_admin) {
    throw Object.assign(new Error("Требуется административный доступ"), { status: 403 });
  }
}

async function initialize() {
  const clientId = new URLSearchParams(window.location.search).get("client");
  const hasClientLink = Boolean(clientId && /^[1-9]\d{0,18}$/.test(clientId));
  try {
    let me;
    try { me = await api("/auth/me", { noRedirect: true }); }
    catch (error) {
      if (error.status !== 401 || !hasClientLink) throw error;
      await ensureTelegramAdminSession();
      me = await api("/auth/me", { noRedirect: true });
    }
    state.csrf = me.csrf_token;
    state.timezone = "Europe/Moscow";
    state.selectedDate = localToday();
    $("[data-admin-timezone]").textContent = state.timezone === "Europe/Moscow" ? "Московское время" : state.timezone;
    setView("overview");
    return true;
  } catch (error) {
    if (error.status === 401 || error.status === 403) window.location.assign("/miniapp/");
    else if (window.StartupGuard) window.StartupGuard.fail();
    else window.DNALoader?.announce(error.message, { error: true });
    document.querySelector("dna-loader[data-initial-loader]")?.remove();
    return false;
  }
}

window.StartupGuard?.started();
window.AdminReady = initialize().then(ready => {
  if (ready) window.StartupGuard?.ready();
  return ready;
});
