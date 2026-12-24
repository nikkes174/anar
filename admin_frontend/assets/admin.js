const API = "/api/admin";
const state = {
  csrf: "",
  timezone: "",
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
    let response;
    try {
      response = await fetch(`${API}${path}`, { credentials: "same-origin", cache: "no-store", ...options, headers });
    } catch (_error) {
      throw new Error("Не удалось подключиться к панели. Проверьте соединение и повторите попытку.");
    }
    let data = {};
    try { data = await response.json(); } catch (_error) { /* Service errors use a generic message below. */ }
    if (response.status === 401) {
      window.location.assign("/miniapp/");
      throw new Error("Требуется повторный вход");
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
    row.append(make("strong", "", item.patient_name));
    row.append(make("span", "", item.patient_phone));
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
  container.replaceChildren();
  const range = periodRange();
  const { year, month } = dateParts(range.from);
  $("[data-schedule-period-label]").textContent = new Intl.DateTimeFormat("ru-RU", {
    month: "long", year: "numeric", timeZone: "UTC"
  }).format(new Date(Date.UTC(year, month - 1, 1)));
  for (const weekday of ["Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс"]) {
    container.append(make("div", "calendar-month__weekday", weekday));
  }
  const firstWeekday = (new Date(Date.UTC(year, month - 1, 1)).getUTCDay() + 6) % 7;
  for (let blank = 0; blank < firstWeekday; blank += 1) container.append(make("span", "calendar-month__day is-empty", ""));
  const days = new Date(Date.UTC(year, month, 0)).getUTCDate();
  const today = localToday();
  for (let day = 1; day <= days; day += 1) {
    const date = new Date(Date.UTC(year, month - 1, day)).toISOString().slice(0, 10);
    const items = state.slots.filter(slot => slot.date === date);
    const free = items.filter(slot => !slot.is_past && slot.is_available && !slot.appointments.some(a => a.status === "booked")).length;
    const booked = items.filter(slot => slot.appointments.some(a => a.status === "booked")).length;
    const button = make("button", `calendar-month__day${date === today ? " is-today" : ""}`);
    button.type = "button";
    button.append(make("strong", "", String(day)));
    button.append(make("span", "", `${free} свободно · ${booked} занято`));
    button.addEventListener("click", () => {
      state.selectedDate = date;
      state.mode = "day";
      updateScheduleControls();
      void loadSchedule();
    });
    container.append(button);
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

function renderTimeGrid() {
  const container = $("[data-schedule-view]");
  container.replaceChildren();
  const range = periodRange();
  const days = [];
  for (let date = range.from; date <= range.to; date = addDays(date, 1)) days.push(date);
  const slots = state.slots.filter(slot => days.includes(slot.date));
  $("[data-schedule-period-label]").textContent = state.mode === "day"
    ? dateLabel(state.selectedDate, { weekday: "long", day: "numeric", month: "long", year: "numeric" })
    : `${dateLabel(range.from, { day: "numeric", month: "short" })} — ${dateLabel(range.to, { day: "numeric", month: "short", year: "numeric" })}`;
  if (!slots.length) {
    container.append(make("p", "admin-empty", "На выбранный период интервалы ещё не добавлены."));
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
  const calendar = make("div", "calendar-week");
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
    track.style.height = `${hourCount * 120}px`;
    for (const slot of slots.filter(item => item.date === date)) {
      const details = slotState(slot);
      const card = make("div", `calendar-slot-wrap${details.isPast ? " calendar-slot-wrap--past" : ""}`);
      const [startHourValue, startMinute] = slot.start.split(":").map(Number);
      const top = ((startHourValue * 60 + startMinute) - startHour * 60) * 2;
      card.style.top = `${Math.max(0, top)}px`;
      card.style.height = `${slot.duration_minutes * 2}px`;
      const button = make("button", `calendar-slot calendar-slot--${details.kind}${details.cancelled ? " calendar-slot--has-history" : ""}`);
      button.type = "button";
      button.title = details.cancelled && slot.is_available
        ? `Отменённая запись ${details.cancelled.patient_name}; интервал снова открыт`
        : `${slot.start}–${slot.end}${details.cancelledCount ? `; отменённых записей: ${details.cancelledCount}` : ""}${details.isPast ? ", прошедшее время" : ""}`;
      button.append(make("strong", "", `${slot.start}–${slot.end}`));
      if (details.active) {
        button.append(make("span", "", details.active.patient_name));
        if (details.cancelledCount) button.append(make("span", "", `Отменено ранее: ${details.cancelledCount}`));
      }
      else if (details.cancelled && slot.is_available && !details.isPast) {
        button.append(make("span", "", "Свободно"));
      } else if (details.cancelled) button.append(make("span", "", `Отменено: ${details.cancelled.patient_name}`));
      else button.append(make("span", "", details.kind === "free" ? "Свободно" : details.kind === "past" ? "Прошло" : "Закрыто"));
      button.setAttribute("aria-label", details.active
        ? `${slot.start}–${slot.end}, запись ${details.active.patient_name}`
        : details.cancelled
          ? `${slot.start}–${slot.end}, отменённая запись ${details.cancelled.patient_name}`
          : `${slot.start}–${slot.end}, ${details.kind === "free" ? "свободно" : details.kind === "past" ? "прошедшее время" : "закрыто"}`);
      button.addEventListener("click", () => {
        if (details.active) void showAppointment(details.active.id);
        else if (details.cancelled) void showAppointment(details.cancelled.id);
        else if (!details.isPast) openEditSlot(slot);
      });
      if (details.isPast && !details.active && !details.cancelled) button.disabled = true;
      card.append(button);
      if (details.cancelled && details.active) {
        const history = make("button", "calendar-slot__history", "↶");
        history.type = "button";
        history.title = `Открыть отменённую запись ${details.cancelled.patient_name}`;
        history.setAttribute("aria-label", `Открыть отменённую запись ${details.cancelled.patient_name}`);
        history.addEventListener("click", event => {
          event.stopPropagation();
          void showAppointment(details.cancelled.id);
        });
        card.append(history);
      }
      if (details.cancelled && !details.active && !details.isPast) {
        const edit = make("button", "calendar-slot__edit", "⚙");
        edit.type = "button";
        edit.title = "Изменить доступность интервала";
        edit.setAttribute("aria-label", `Изменить доступность интервала ${slot.date} ${slot.start}–${slot.end}`);
        edit.addEventListener("click", event => {
          event.stopPropagation();
          openEditSlot(slot);
        });
        card.append(edit);
      }
      track.append(card);
    }
    column.append(track);
    columns.append(column);
  }
  calendar.append(axis, columns);
  container.append(calendar);
}

function updateScheduleControls() {
  $("[data-date-picker]").value = state.selectedDate;
  for (const button of $$("[data-mode]")) button.classList.toggle("is-active", button.dataset.mode === state.mode);
}

async function loadSchedule() {
  const requestId = ++state.scheduleRequestId;
  updateScheduleControls();
  const range = periodRange();
  try {
    const data = await api(`/schedule?from=${range.from}&to=${range.to}`);
    if (requestId !== state.scheduleRequestId) return;
    state.slots = data.slots;
    if (state.mode === "month") renderMonth();
    else renderTimeGrid();
  } catch (error) {
    if (requestId !== state.scheduleRequestId) return;
    const container = $("[data-schedule-view]");
    container.replaceChildren(make("p", "admin-empty", error.message));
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

function renderDateChips() {
  const chips = $("[data-date-chips]");
  chips.replaceChildren();
  for (const date of state.createDates) {
    const chip = make("span", "admin-date-chip", dateLabel(date, { day: "numeric", month: "short", year: "numeric" }));
    const remove = make("button", "", "×");
    remove.type = "button";
    remove.setAttribute("aria-label", `Убрать дату ${date}`);
    remove.addEventListener("click", () => {
      state.createDates = state.createDates.filter(item => item !== date);
      renderDateChips();
      previewSlots();
    });
    chip.append(remove);
    chips.append(chip);
  }
}

function previewSlots() {
  const preview = $("[data-slot-preview]");
  preview.replaceChildren();
  const saveButton = $("[data-save-slot]");
  saveButton.disabled = true;
  const mode = $("[data-slot-mode]").value;
  const durationInput = $("[data-slot-form] [name='duration_minutes']");
  durationInput.required = mode === "series";
  $("[data-duration-field]").hidden = mode !== "series";
  if (!["single", "series"].includes(mode)) {
    preview.append(make("li", "admin-preview__error", "Выберите поддерживаемый режим."));
    return false;
  }
  if (!state.createDates.length) {
    preview.append(make("li", "", "Добавьте одну или несколько дат."));
    return false;
  }
  if (state.createDates.length > 90 || new Set(state.createDates).size !== state.createDates.length || !state.createDates.every(validSlotDate)) {
    preview.append(make("li", "admin-preview__error", "Укажите от одной до 90 разных корректных дат."));
    return false;
  }
  const start = $("[data-slot-form] [name='start']").value;
  const end = $("[data-slot-form] [name='end']").value;
  const duration = Number(durationInput.value);
  if (!/^([01]\d|2[0-3]):[0-5]\d$/.test(start) || !/^([01]\d|2[0-3]):[0-5]\d$/.test(end) || end <= start ||
      (mode === "series" && (!Number.isInteger(duration) || duration < 1 || duration > 1440))) {
    preview.append(make("li", "", "Укажите начало, окончание и продолжительность для серии."));
    return false;
  }
  const [startHour, startMinute] = start.split(":").map(Number);
  const [endHour, endMinute] = end.split(":").map(Number);
  const startMinutes = startHour * 60 + startMinute;
  const endMinutes = endHour * 60 + endMinute;
  const durationMinutes = mode === "series" ? duration : endMinutes - startMinutes;
  let count = 0;
  for (const date of state.createDates) {
    for (let minute = startMinutes; minute + durationMinutes <= endMinutes; minute += durationMinutes) {
      const from = `${String(Math.floor(minute / 60)).padStart(2, "0")}:${String(minute % 60).padStart(2, "0")}`;
      const endMinuteValue = minute + durationMinutes;
      const to = `${String(Math.floor(endMinuteValue / 60)).padStart(2, "0")}:${String(endMinuteValue % 60).padStart(2, "0")}`;
      preview.append(make("li", "", `${date} · ${from}–${to}`));
      count += 1;
      if (count > 1000) {
        preview.append(make("li", "admin-preview__error", "За одну операцию можно создать не более 1000 интервалов."));
        return false;
      }
    }
  }
  if (!count) {
    preview.append(make("li", "", "Интервалы не помещаются в указанный рабочий период."));
    return false;
  }
  saveButton.disabled = false;
  return true;
}

function clearSlotError() { $("[data-slot-error]").textContent = ""; }

function validSlotDate(value) {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(value)) return false;
  const date = new Date(`${value}T00:00:00Z`);
  return Number.isFinite(date.getTime()) && date.toISOString().slice(0, 10) === value && date.getUTCFullYear() >= 1970 && date.getUTCFullYear() <= 2100;
}

function addSelectedSlotDate(input) {
  const date = input.value;
  if (!date || !validSlotDate(date) || state.createDates.includes(date)) return;
  state.createDates.push(date);
  state.createDates.sort();
  renderDateChips();
  previewSlots();
  clearSlotError();
}

function setSlotSectionEnabled(selector, enabled) {
  for (const control of $$(`${selector} input, ${selector} select, ${selector} textarea, ${selector} button`)) {
    control.disabled = !enabled;
  }
}

function setSlotFormMode(editing) {
  setSlotSectionEnabled("[data-add-slot-fields]", !editing);
  setSlotSectionEnabled("[data-edit-slot-fields]", editing);
  if (editing && state.editingSlot?.appointments.length) {
    for (const input of [$("[data-edit-date]"), $("[data-edit-start]"), $("[data-edit-end]")]) input.disabled = true;
  }
}

function validEditSlot() {
  const date = $("[data-edit-date]").value;
  const start = $("[data-edit-start]").value;
  const end = $("[data-edit-end]").value;
  return validSlotDate(date) &&
    /^([01]\d|2[0-3]):[0-5]\d$/.test(start) &&
    /^([01]\d|2[0-3]):[0-5]\d$/.test(end) && start < end;
}

function openAddSlots() {
  if (state.slotFormSubmitting) return;
  state.editingSlot = null;
  $("[data-slot-form]").reset();
  setSlotFormMode(false);
  state.createDates = state.selectedDate ? [state.selectedDate] : [];
  $("[data-slot-title]").textContent = "Добавить время";
  $("[data-slot-eyebrow]").textContent = "НОВОЕ РАСПИСАНИЕ";
  $("[data-add-slot-fields]").hidden = false;
  $("[data-edit-slot-fields]").hidden = true;
  $("[data-save-slot]").hidden = false;
  renderDateChips();
  previewSlots();
  clearSlotError();
  $("[data-slot-dialog]").showModal();
}

function openEditSlot(slot) {
  if (state.slotFormSubmitting) return;
  state.editingSlot = slot;
  state.createDates = [];
  $("[data-slot-form]").reset();
  setSlotFormMode(true);
  $("[data-slot-title]").textContent = `${slot.start}–${slot.end}`;
  $("[data-slot-eyebrow]").textContent = "УПРАВЛЕНИЕ ИНТЕРВАЛОМ";
  $("[data-add-slot-fields]").hidden = true;
  $("[data-edit-slot-fields]").hidden = false;
  $("[data-save-slot]").hidden = false;
  $("[data-edit-date]").value = slot.date;
  $("[data-edit-start]").value = slot.start;
  $("[data-edit-end]").value = slot.end;
  $("[data-edit-available]").checked = slot.is_available;
  const hasHistory = slot.appointments.length > 0;
  for (const input of [$("[data-edit-date]"), $("[data-edit-start]"), $("[data-edit-end]")]) input.disabled = hasHistory;
  $("[data-edit-history]").textContent = hasHistory ? "У интервала есть история записей. Дату и время менять нельзя; можно изменить доступность." : "Для интервала без истории можно изменить дату и время.";
  $("[data-delete-slot]").disabled = hasHistory;
  $("[data-save-slot]").disabled = !validEditSlot();
  clearSlotError();
  $("[data-slot-dialog]").showModal();
}

for (const input of [$("[data-edit-date]"), $("[data-edit-start]"), $("[data-edit-end]")]) {
  input.addEventListener("input", () => {
    if (state.editingSlot) $("[data-save-slot]").disabled = !validEditSlot();
  });
}

async function refreshAfterScheduleChange() {
  await Promise.all([loadSchedule(), loadDashboard()]);
  if (state.view === "appointments") await loadAppointments();
}

function setSlotFormBusy(busy) {
  state.slotFormSubmitting = busy;
  const saveButton = $("[data-save-slot]");
  if (busy && window.DNALoader) window.DNALoader.setButton(saveButton, "Сохранить");
  else if (!busy && window.DNALoader) window.DNALoader.restoreButton(saveButton);
  for (const control of $$('[data-slot-form] input, [data-slot-form] select, [data-slot-form] button')) {
    if (control !== saveButton) control.disabled = busy;
  }
  if (!busy) {
    const editing = Boolean(state.editingSlot);
    setSlotFormMode(editing);
    for (const button of $$('[data-close-slot]')) button.disabled = false;
    if (editing) {
      const hasHistory = state.editingSlot.appointments.length > 0;
      $('[data-delete-slot]').disabled = hasHistory;
      $('[data-save-slot]').disabled = !validEditSlot();
    } else previewSlots();
  }
}

$("[data-slot-form]").addEventListener("submit", async event => {
  event.preventDefault();
  if (state.slotFormSubmitting) return;
  clearSlotError();
  const submit = $("[data-save-slot]");
  const editing = Boolean(state.editingSlot);
  const valid = editing ? validEditSlot() : previewSlots();
  if (!valid || !$("[data-slot-form]").checkValidity()) {
    $("[data-slot-form]").reportValidity();
    if (!valid) $("[data-slot-error]").textContent = editing
      ? "Укажите корректные дату и время интервала."
      : "Проверьте даты, рабочее время и продолжительность интервалов.";
    return;
  }
  setSlotFormBusy(true);
  let saved = false;
  try {
    if (state.editingSlot) {
      const patch = { is_available: $("[data-edit-available]").checked };
      if (!state.editingSlot.appointments.length) {
        patch.date = $("[data-edit-date]").value;
        patch.start = $("[data-edit-start]").value;
        patch.end = $("[data-edit-end]").value;
      }
      await api(`/slots/${state.editingSlot.id}`, { method: "PATCH", headers: { "Content-Type": "application/json" }, body: JSON.stringify(patch) });
    } else {
      if (!state.createDates.length) throw new Error("Добавьте хотя бы одну дату.");
      const mode = $("[data-slot-mode]").value;
      const payload = {
        mode,
        dates: state.createDates,
        start: $("[data-slot-form] [name='start']").value,
        end: $("[data-slot-form] [name='end']").value
      };
      if (mode === "series") payload.duration_minutes = Number($("[data-slot-form] [name='duration_minutes']").value);
      await api("/slots/bulk", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(payload) });
    }
    announceScheduleChange(state.editingSlot ? "Изменения сохранены." : "Свободное время добавлено.");
    $("[data-slot-dialog]").close();
    saved = true;
  } catch (error) {
    $("[data-slot-error]").textContent = error.message;
  } finally {
    setSlotFormBusy(false);
  }
  if (saved) await refreshAfterScheduleChange();
});

const addDateInput = $("[data-add-date-input]");
function commitSelectedSlotDate() {
  addSelectedSlotDate(addDateInput);
  if (validSlotDate(addDateInput.value)) addDateInput.value = "";
}
addDateInput.addEventListener("change", commitSelectedSlotDate);
addDateInput.addEventListener("blur", commitSelectedSlotDate);

$("[data-slot-mode]").addEventListener("change", previewSlots);
for (const input of $$("[data-add-slot-fields] input")) input.addEventListener("input", previewSlots);
for (const button of $$("[data-close-slot]")) button.addEventListener("click", () => $("[data-slot-dialog]").close());
$("[data-delete-slot]").addEventListener("click", async () => {
  if (!state.editingSlot || state.editingSlot.appointments.length) return;
  if (!window.confirm("Удалить этот интервал? Это действие нельзя отменить.")) return;
  try {
    await api(`/slots/${state.editingSlot.id}`, { method: "DELETE" });
    announceScheduleChange("Интервал удалён.");
    $("[data-slot-dialog]").close();
    await refreshAfterScheduleChange();
  } catch (error) {
    $("[data-slot-error]").textContent = error.message;
  }
});

async function showAppointment(id) {
  if (state.cancelSubmitting) return;
  const requestId = ++state.appointmentDetailRequestId;
  state.activeAppointmentId = id;
  state.confirmedAppointmentId = null;
  for (const selector of ["[data-detail-id]", "[data-detail-name]", "[data-detail-phone]", "[data-detail-time]", "[data-detail-created]", "[data-detail-duration]"]) {
    $(selector).textContent = "";
  }
  $("[data-detail-status]").textContent = "";
  $("[data-appointment-error]").textContent = "";
  $("[data-cancel-panel]").hidden = true;
  $("[data-start-cancel]").hidden = true;
  const dialog = $("[data-appointment-dialog]");
  if (!dialog.open) dialog.showModal();
  try {
    const item = await api(`/appointments/${id}`);
    if (requestId !== state.appointmentDetailRequestId || state.activeAppointmentId !== id) return;
    if (item.id !== id) throw new Error("Не удалось подтвердить актуальную запись.");
    state.confirmedAppointmentId = item.id;
    $("[data-detail-id]").textContent = item.booking_id;
    $("[data-detail-name]").textContent = item.patient_name;
    $("[data-detail-phone]").textContent = item.patient_phone;
    $("[data-detail-time]").textContent = `${dateLabel(item.date, { weekday: "long", day: "numeric", month: "long", year: "numeric" })}, ${item.start}–${item.end}`;
    $("[data-detail-created]").textContent = item.created_at;
    $("[data-detail-duration]").textContent = `${item.duration_minutes} мин.`;
    $("[data-detail-status]").textContent = item.status === "booked" ? "Активна" : "Отменена";
    $("[data-start-cancel]").hidden = item.status !== "booked";
    $("[data-reopen-slot]").checked = false;
  } catch (error) {
    if (requestId !== state.appointmentDetailRequestId || state.activeAppointmentId !== id) return;
    state.activeAppointmentId = null;
    state.confirmedAppointmentId = null;
    for (const selector of ["[data-detail-id]", "[data-detail-name]", "[data-detail-phone]", "[data-detail-time]", "[data-detail-created]", "[data-detail-duration]", "[data-detail-status]"]) {
      $(selector).textContent = "";
    }
    $("[data-appointment-error]").textContent = error.message;
  }
}

for (const button of $$("[data-close-appointment]")) button.addEventListener("click", () => $("[data-appointment-dialog]").close());
$("[data-appointment-dialog]").addEventListener("close", () => {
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
    await api(`/appointments/${appointmentId}/cancel`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ reopen_slot: $("[data-reopen-slot]").checked })
    });
    $("[data-appointment-dialog]").close();
    await refreshAfterScheduleChange();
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
    cell.colSpan = 8;
    row.append(cell);
    body.append(row);
  }
  for (const item of data.items) {
    const row = make("tr");
    row.classList.add("is-clickable");
    row.tabIndex = 0;
    row.setAttribute("aria-label", `Открыть запись ${item.booking_id.slice(0, 8)} от ${item.patient_name}`);
    row.addEventListener("click", () => void showAppointment(item.id));
    row.addEventListener("keydown", event => {
      if (event.key === "Enter" || event.key === " ") {
        event.preventDefault();
        void showAppointment(item.id);
      }
    });
    const values = [item.booking_id.slice(0, 8), dateLabel(item.date, { day: "numeric", month: "short", year: "numeric" }), `${item.start}–${item.end}`, item.patient_name, item.patient_phone, `${item.duration_minutes} мин.`];
    const labels = ["Номер", "Дата", "Время", "Пациент", "Телефон", "Длительность"];
    for (const [index, value] of values.entries()) {
      const cell = make("td", "", value);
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
$("[data-open-add]").addEventListener("click", openAddSlots);
for (const button of $$("[data-mode]")) button.addEventListener("click", () => {
  state.mode = button.dataset.mode;
  updateScheduleControls();
  void loadSchedule();
});
$("[data-period-prev]").addEventListener("click", () => shiftPeriod(-1));
$("[data-period-next]").addEventListener("click", () => shiftPeriod(1));
$("[data-period-today]").addEventListener("click", () => { state.selectedDate = localToday(); void loadSchedule(); });
$("[data-date-picker]").addEventListener("change", event => {
  if (!event.target.value) return;
  state.selectedDate = event.target.value;
  if (state.mode === "month") state.mode = "day";
  void loadSchedule();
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

async function initialize() {
  try {
    const me = await api("/auth/me");
    state.csrf = me.csrf_token;
    state.timezone = me.timezone;
    state.selectedDate = localToday();
    $("[data-admin-timezone]").textContent = state.timezone;
    $("[data-date-picker]").value = state.selectedDate;
    setView("overview");
  } catch (error) {
    if (error.status !== 401) window.DNALoader?.announce(error.message, { error: true });
  }
}

void initialize();
