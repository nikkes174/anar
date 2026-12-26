(() => {
  window.AdminSchedule = function ({ state, $, $$, make, api, localToday, announceScheduleChange, refreshAfterScheduleChange }) {
    const form = $("[data-slot-form]");
    const dialog = $("[data-slot-dialog]");
    const save = $("[data-save-slot]");
    const error = $("[data-slot-error]");
    const validation = $("[data-slot-validation]");
    const mode = $("[data-slot-mode]");
    const duration = $("[name='duration_minutes']");
    const available = $("[data-edit-available]");
    const times = new Map();
    let value;
    const parts = (time = "") => { const [hour = "", minute = ""] = time.split(":"); return { hour, minute }; };
    const timeText = time => time.hour && time.minute ? `${time.hour}:${time.minute}` : "";
    const minutes = time => Number(time.hour) * 60 + Number(time.minute);
    const clock = minute => `${String(Math.floor(minute / 60)).padStart(2, "0")}:${String(minute % 60).padStart(2, "0")}`;
    const locked = () => Boolean(value?.editing?.appointments.length);

    function current() { return state.slotForm; }
    for (const root of $$('[data-slot-form] [data-time-picker]')) {
      const key = root.dataset.timePicker;
      times.set(root, window.AdminUI.bindTimePicker(root, time => {
        if (!value) return;
        value[key] = time;
        if (!value.editing && key === "end") value.endTouched = true;
        if (!value.editing && key === "start" && !value.endTouched && timeText(time)) {
          const end = minutes(time) + Number(value.duration || 60);
          value.end = parts(end < 1440 ? clock(end) : "");
          renderTimes();
        }
        changed();
      }));
    }

    function renderTimes() {
      for (const [root, control] of times) {
        const isEdit = Boolean(root.closest("[data-edit-slot-fields]"));
        control.set(value[root.dataset.timePicker]);
        control.disable(state.slotFormSubmitting || isEdit !== Boolean(value.editing) || (isEdit && locked()));
      }
    }

    function renderDates() {
      const chips = $("[data-date-chips]");
      chips.replaceChildren();
      $("#selected-dates-label").hidden = !value.dates.length;
      chips.hidden = !value.dates.length;
      $("[data-add-date-input]").textContent = value.dates.length ? "Изменить даты" : "Выбрать даты";
      $("[data-edit-date]").textContent = window.AdminUI.dateLabel(value.dates[0]);
      for (const date of value.dates) {
        const chip = make("span", "admin-date-chip", window.AdminUI.dateLabel(date));
        const remove = make("button", "", "×");
        remove.type = "button";
        remove.setAttribute("aria-label", `Убрать дату ${window.AdminUI.dateLabel(date)}`);
        remove.disabled = state.slotFormSubmitting;
        remove.addEventListener("click", () => { value.dates = value.dates.filter(item => item !== date); changed(); renderDates(); });
        chip.append(remove);
        chips.append(chip);
      }
    }

    function calculate() {
      if (!value.dates.length) return { reason: "Выберите хотя бы одну дату." };
      if (value.dates.length > 90) return { reason: "Можно выбрать не более 90 дат." };
      if (!timeText(value.start) || !timeText(value.end)) return { reason: "Укажите часы и минуты начала и окончания." };
      const start = minutes(value.start), end = minutes(value.end);
      if (end <= start) return { reason: "Окончание должно быть позже начала." };
      const durationMinutes = value.mode === "series" && !value.editing ? Number(value.duration) : end - start;
      if (!Number.isInteger(durationMinutes) || durationMinutes < 1 || durationMinutes > 1440) return { reason: "Укажите длительность от 1 до 1440 минут." };
      if (durationMinutes > end - start) return { reason: "Интервал не помещается в рабочее время." };
      const count = value.dates.length * Math.floor((end - start) / durationMinutes);
      if (count > 1000) return { reason: "За одну операцию можно создать не более 1000 интервалов." };
      const intervals = [];
      for (const date of value.dates) {
        for (let minute = start; minute + durationMinutes <= end; minute += durationMinutes) {
          if (intervals.length < 30) intervals.push(`${window.AdminUI.dateLabel(date)} · ${clock(minute)}–${clock(minute + durationMinutes)}`);
        }
      }
      return { intervals, count };
    }

    function renderPreview() {
      const result = calculate();
      const preview = $("[data-slot-preview]");
      preview.replaceChildren();
      if (!value.editing) {
        if (result.reason) preview.append(make("li", "", result.reason));
        else {
          for (const interval of result.intervals) preview.append(make("li", "", interval));
          if (result.count > result.intervals.length) preview.append(make("li", "", `Ещё ${result.count - result.intervals.length}`));
        }
      }
      const reason = locked() ? "" : result.reason || "";
      validation.textContent = value.editing ? reason : "";
      save.disabled = state.slotFormSubmitting;
      return !reason;
    }

    function changed() { error.textContent = ""; renderPreview(); }

    function render() {
      const editing = Boolean(value.editing);
      $("[data-add-slot-fields]").hidden = editing;
      $("[data-edit-slot-fields]").hidden = !editing;
      mode.value = value.mode;
      duration.value = value.duration;
      duration.required = !editing && value.mode === "series";
      $("[data-duration-field]").hidden = !duration.required;
      available.checked = value.available;
      available.disabled = state.slotFormSubmitting;
      $("[data-edit-date]").disabled = state.slotFormSubmitting || locked();
      $("[data-delete-slot]").disabled = state.slotFormSubmitting || locked();
      $("[data-add-date-input]").disabled = state.slotFormSubmitting;
      mode.disabled = state.slotFormSubmitting;
      duration.disabled = state.slotFormSubmitting;
      renderDates();
      renderTimes();
      renderPreview();
    }

    function open(slot = null, initialDate = null) {
      if (state.slotFormSubmitting) return;
      value = state.slotForm = {
        editing: slot, dates: slot ? [slot.date] : initialDate ? [initialDate] : [], start: parts(slot?.start), end: parts(slot?.end),
        mode: slot ? "single" : "series", duration: "60", endTouched: Boolean(slot), available: slot ? slot.is_available : true
      };
      $("[data-slot-title]").textContent = slot ? `${slot.start}–${slot.end}` : "Добавить время";
      $("[data-slot-eyebrow]").textContent = slot ? "УПРАВЛЕНИЕ ИНТЕРВАЛОМ" : "НОВОЕ РАСПИСАНИЕ";
      $("[data-edit-history]").textContent = locked() ? "Дата и время защищены историей записей." : "";
      error.textContent = "";
      render();
      window.AdminUI.openDialog(dialog);
    }

    $("[data-add-date-input]").addEventListener("click", () => {
      window.AdminUI.openCalendar({ selected: value.dates, multiple: true, initial: state.selectedDate, min: localToday(),
        onChange: dates => { value.dates = dates; renderDates(); changed(); } });
    });
    $("[data-edit-date]").addEventListener("click", () => {
      window.AdminUI.openCalendar({ selected: value.dates, initial: state.selectedDate,
        onChange: dates => { value.dates = dates; renderDates(); changed(); } });
    });
    mode.addEventListener("change", () => { value.mode = mode.value; render(); changed(); });
    duration.addEventListener("input", () => { value.duration = duration.value; changed(); });
    available.addEventListener("change", () => { value.available = available.checked; changed(); });
    for (const button of $$('[data-close-slot]')) button.addEventListener("click", () => dialog.close());
    dialog.addEventListener("cancel", event => { if (state.slotFormSubmitting) event.preventDefault(); });

    function busy(active) {
      state.slotFormSubmitting = active;
      if (active) window.DNALoader?.setButton(save, "Сохранить");
      else window.DNALoader?.restoreButton(save);
      for (const button of $$('[data-close-slot]')) button.disabled = active;
      render();
    }

    form.addEventListener("submit", async event => {
      event.preventDefault();
      if (state.slotFormSubmitting) return;
      if (!renderPreview()) {
        error.textContent = calculate().reason;
        return;
      }
      error.textContent = "";
      const snapshot = current();
      busy(true);
      let saved = false;
      try {
        if (snapshot.editing) {
          const patch = { is_available: snapshot.available };
          if (!locked()) Object.assign(patch, { date: snapshot.dates[0], start: timeText(snapshot.start), end: timeText(snapshot.end) });
          await api(`/slots/${snapshot.editing.id}`, { method: "PATCH", headers: { "Content-Type": "application/json" }, body: JSON.stringify(patch) });
        } else {
          const payload = { mode: snapshot.mode, dates: snapshot.dates, start: timeText(snapshot.start), end: timeText(snapshot.end) };
          if (snapshot.mode === "series") payload.duration_minutes = Number(snapshot.duration);
          await api("/slots/bulk", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(payload) });
        }
        announceScheduleChange(snapshot.editing ? "Изменения сохранены." : "Свободное время добавлено.");
        dialog.close();
        saved = true;
      } catch (failure) { error.textContent = failure.message; }
      finally { busy(false); }
      if (saved) await refreshAfterScheduleChange();
    });

    $("[data-delete-slot]").addEventListener("click", async () => {
      if (!value?.editing || locked() || state.slotFormSubmitting) return;
      if (!await window.AdminUI.confirmAction("Удалить этот интервал? Это действие нельзя отменить.", {
        title: "Удаление интервала", accept: "Удалить", danger: true
      })) return;
      busy(true);
      let deleted = false;
      try {
        await api(`/slots/${value.editing.id}`, { method: "DELETE" });
        announceScheduleChange("Интервал удалён.");
        dialog.close();
        deleted = true;
      } catch (failure) { error.textContent = failure.message; }
      finally { busy(false); }
      if (deleted) await refreshAfterScheduleChange();
    });
    return { openAdd: date => open(null, date), openEdit: slot => open(slot) };
  };
})();
