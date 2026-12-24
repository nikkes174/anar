(() => {
  const find = (selector, root = document) => root.querySelector(selector);
  const dialogs = new WeakMap();
  const monthFormat = new Intl.DateTimeFormat("ru-RU", { month: "long", year: "numeric", timeZone: "UTC" });
  const dateFormat = new Intl.DateTimeFormat("ru-RU", { day: "numeric", month: "long", year: "numeric", timeZone: "UTC" });
  const dateKey = date => date.toISOString().slice(0, 10);
  const utcDate = value => new Date(`${value}T12:00:00Z`);
  const monthStart = value => { const date = utcDate(value); date.setUTCDate(1); return date; };
  const shiftMonth = (date, amount) => new Date(Date.UTC(date.getUTCFullYear(), date.getUTCMonth() + amount, 1, 12));

  function openDialog(dialog) {
    if (dialog.open) return;
    const content = find(".admin-content");
    dialogs.set(dialog, { focus: document.activeElement, scroll: content?.scrollTop || 0 });
    dialog.showModal();
    document.body.classList.add("has-admin-dialog");
  }

  for (const dialog of document.querySelectorAll(".admin-dialog")) {
    dialog.addEventListener("close", () => {
      const saved = dialogs.get(dialog);
      document.body.classList.toggle("has-admin-dialog", Boolean(document.querySelector(".admin-dialog[open]")));
      if (!saved) return;
      const content = find(".admin-content");
      if (content) content.scrollTop = saved.scroll;
      if (saved.focus?.isConnected && !saved.focus.disabled) saved.focus.focus({ preventScroll: true });
      dialogs.delete(dialog);
    });
  }

  const calendar = find("[data-calendar-dialog]");
  let calendarState = null;

  function renderCalendar() {
    if (!calendarState) return;
    const { month, selected, min } = calendarState;
    find("[data-calendar-month]", calendar).textContent = monthFormat.format(month);
    const grid = find("[data-calendar-grid]", calendar);
    grid.replaceChildren();
    for (const day of ["Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс"]) {
      const label = document.createElement("span");
      label.className = "admin-calendar-weekday";
      label.textContent = day;
      grid.append(label);
    }
    const offset = (month.getUTCDay() + 6) % 7;
    for (let index = 0; index < offset; index++) grid.append(document.createElement("span"));
    const last = new Date(Date.UTC(month.getUTCFullYear(), month.getUTCMonth() + 1, 0)).getUTCDate();
    for (let day = 1; day <= last; day++) {
      const value = dateKey(new Date(Date.UTC(month.getUTCFullYear(), month.getUTCMonth(), day, 12)));
      const button = document.createElement("button");
      button.type = "button";
      button.className = "admin-calendar-day";
      button.dataset.calendarDay = value;
      button.textContent = String(day);
      button.setAttribute("aria-label", dateFormat.format(utcDate(value)));
      button.setAttribute("aria-pressed", String(selected.includes(value)));
      if (value === localToday()) {
        button.classList.add("is-today");
        button.setAttribute("aria-current", "date");
      }
      button.disabled = Boolean(min && value < min);
      button.addEventListener("click", () => {
        if (calendarState.multiple) {
          const values = calendarState.selected;
          calendarState.selected = values.includes(value) ? values.filter(item => item !== value) : [...values, value].sort();
          calendarState.onChange([...calendarState.selected]);
          renderCalendar();
          find(`[data-calendar-day="${value}"]`, calendar)?.focus({ preventScroll: true });
        } else {
          calendarState.onChange([value]);
          calendar.close();
        }
      });
      grid.append(button);
    }
  }

  function openCalendar({ selected = [], multiple = false, initial, min = "", onChange }) {
    const anchor = selected[0] || initial || min || dateKey(new Date());
    calendarState = { selected: [...selected], multiple, min, onChange, month: monthStart(anchor) };
    find("[data-calendar-title]", calendar).textContent = multiple ? "Выберите даты" : "Выберите дату";
    find("[data-dialog-actions]", calendar).hidden = !multiple;
    renderCalendar();
    openDialog(calendar);
  }

  find("[data-calendar-prev]", calendar).addEventListener("click", () => {
    calendarState.month = shiftMonth(calendarState.month, -1); renderCalendar();
  });
  find("[data-calendar-next]", calendar).addEventListener("click", () => {
    calendarState.month = shiftMonth(calendarState.month, 1); renderCalendar();
  });
  for (const selector of ["[data-calendar-close]", "[data-calendar-done]"]) {
    find(selector, calendar).addEventListener("click", () => calendar.close());
  }
  calendar.addEventListener("close", () => { calendarState = null; });

  const confirmation = find("[data-confirm-dialog]");
  for (const selector of ["[data-confirm-close]", "[data-confirm-cancel]"]) {
    find(selector, confirmation).addEventListener("click", () => confirmation.close("cancelled"));
  }
  find("[data-confirm-accept]", confirmation).addEventListener("click", () => confirmation.close("accepted"));

  function confirmAction(message, { title = "Подтверждение", accept = "Подтвердить", danger = false } = {}) {
    if (confirmation.open) return Promise.resolve(false);
    find("[data-confirm-title]", confirmation).textContent = title;
    find("[data-confirm-message]", confirmation).textContent = message;
    const button = find("[data-confirm-accept]", confirmation);
    button.textContent = accept;
    button.classList.toggle("admin-button--danger", danger);
    button.classList.toggle("admin-button--primary", !danger);
    confirmation.returnValue = "";
    return new Promise(resolve => {
      confirmation.addEventListener("close", () => resolve(confirmation.returnValue === "accepted"), { once: true });
      openDialog(confirmation);
    });
  }

  function bindTimePicker(root, onChange) {
    const hour = find("[data-time-hour]", root), minute = find("[data-time-minute]", root);
    for (const [select, count, placeholder] of [[hour, 24, "Часы"], [minute, 60, "Минуты"]]) {
      select.replaceChildren(new Option(placeholder, ""));
      for (let value = 0; value < count; value++) {
        const padded = String(value).padStart(2, "0");
        select.append(new Option(padded, padded));
      }
      select.addEventListener("change", () => onChange({ hour: hour.value, minute: minute.value }));
    }
    return {
      set(value = {}) { hour.value = value.hour || ""; minute.value = value.minute || ""; },
      disable(disabled) { hour.disabled = disabled; minute.disabled = disabled; }
    };
  }

  window.AdminUI = { openDialog, openCalendar, confirmAction, bindTimePicker, dateLabel: value => value ? dateFormat.format(utcDate(value)) : "Выбрать дату" };
})();
