const API_ROOT = "/api/booking";

export function initBookingPage(root) {
  const state = {
    timezone: null,
    bookingEnabled: false,
    privacyUrl: null,
    privacyPolicyVersion: null,
    month: null,
    availableDates: new Map(),
    selectedDate: null,
    selectedSlot: null,
    idempotencyKey: null,
    requestFingerprint: null,
    isSubmitting: false,
    monthRequestId: 0,
    slotsRequestId: 0
  };
  const status = root.querySelector("[data-booking-status]");
  const calendar = root.querySelector("[data-calendar-grid]");
  const slotsList = root.querySelector("[data-slots-list]");
  const continueButton = root.querySelector("[data-continue]");
  const dateStep = root.querySelector("[data-date-step]");
  const contactStep = root.querySelector("[data-contact-step]");
  const successPanel = root.querySelector("[data-booking-success]");
  const form = root.querySelector("[data-booking-form]");
  const submitButton = root.querySelector("[data-submit-booking]");
  const formError = root.querySelector("[data-form-error]");
  const monthLabel = root.querySelector("[data-month-label]");
  const timeZoneLabel = root.querySelector("[data-timezone]");
  const dateSummary = root.querySelector("[data-summary-date]");
  const timeSummary = root.querySelector("[data-summary-time]");
  const durationSummary = root.querySelector("[data-summary-duration]");

  function setStatus(message, isError = false) {
    status.textContent = message;
    status.dataset.state = isError ? "error" : "info";
  }

  function setSubmissionLock(locked) {
    state.isSubmitting = locked;
    dateStep.inert = locked;
    contactStep.inert = locked;
    submitButton.disabled = locked;
    form.setAttribute("aria-busy", String(locked));
  }

  function applyConfig(config) {
    state.timezone = config.timezone;
    state.bookingEnabled = config.booking_enabled === true;
    state.privacyUrl = config.privacy_policy_url;
    state.privacyPolicyVersion = config.privacy_policy_version;
    timeZoneLabel.textContent = state.timezone || "не настроен";
    const privacy = root.querySelector("[data-privacy-link]");
    if (state.privacyUrl) {
      privacy.href = state.privacyUrl;
      privacy.hidden = false;
    } else {
      privacy.removeAttribute("href");
      privacy.hidden = true;
    }
  }

  async function request(url, options = {}) {
    let response;
    try {
      response = await fetch(url, { credentials: "same-origin", cache: "no-store", ...options });
    } catch (error) {
      if (error.name === "AbortError") throw error;
      throw Object.assign(new Error("Нет соединения с сервисом записи. Проверьте соединение и повторите попытку."), { code: "network_error" });
    }
    let data = {};
    try { data = await response.json(); } catch (_error) { /* A non-JSON response is shown as a generic failure. */ }
    if (!response.ok) throw Object.assign(new Error(data.error || "Сервис временно недоступен"), { status: response.status, code: data.code });
    return data;
  }

  function clinicToday() {
    const parts = new Intl.DateTimeFormat("en-CA", {
      timeZone: state.timezone,
      year: "numeric",
      month: "2-digit",
      day: "2-digit"
    }).formatToParts(new Date());
    const part = Object.fromEntries(parts.map(item => [item.type, item.value]));
    return `${part.year}-${part.month}-${part.day}`;
  }

  function dateText(value, options = {}) {
    const date = new Date(`${value}T12:00:00Z`);
    return new Intl.DateTimeFormat("ru-RU", { timeZone: "UTC", ...options }).format(date);
  }

  function monthBounds() {
    const year = state.month.getUTCFullYear();
    const month = state.month.getUTCMonth();
    return {
      start: new Date(Date.UTC(year, month, 1)).toISOString().slice(0, 10),
      end: new Date(Date.UTC(year, month + 1, 0)).toISOString().slice(0, 10)
    };
  }

  function renderCalendar() {
    const year = state.month.getUTCFullYear();
    const month = state.month.getUTCMonth();
    const bounds = monthBounds();
    monthLabel.textContent = new Intl.DateTimeFormat("ru-RU", { month: "long", year: "numeric", timeZone: "UTC" })
      .format(state.month);
    calendar.replaceChildren();
    const firstWeekday = (new Date(Date.UTC(year, month, 1)).getUTCDay() + 6) % 7;
    for (let empty = 0; empty < firstWeekday; empty += 1) {
      const spacer = document.createElement("span");
      spacer.setAttribute("aria-hidden", "true");
      calendar.append(spacer);
    }
    const daysInMonth = new Date(Date.UTC(year, month + 1, 0)).getUTCDate();
    const today = clinicToday();
    for (let day = 1; day <= daysInMonth; day += 1) {
      const date = new Date(Date.UTC(year, month, day)).toISOString().slice(0, 10);
      const count = state.availableDates.get(date) || 0;
      const button = document.createElement("button");
      button.type = "button";
      button.className = "booking-date";
      button.textContent = String(day);
      button.setAttribute("aria-label", `${dateText(date, { day: "numeric", month: "long" })}${count ? `, свободно интервалов: ${count}` : ", нет свободного времени"}`);
      button.disabled = !state.bookingEnabled || date < today || count === 0;
      if (count) button.classList.add("is-available");
      if (state.selectedDate === date) {
        button.classList.add("is-selected");
        button.setAttribute("aria-pressed", "true");
      } else {
        button.setAttribute("aria-pressed", "false");
      }
      button.addEventListener("click", () => selectDate(date));
      calendar.append(button);
    }
    const previous = new Date(Date.UTC(year, month - 1, 1));
    const current = new Date(Date.UTC(new Date(today).getUTCFullYear(), new Date(today).getUTCMonth(), 1));
    root.querySelector("[data-month-prev]").disabled = previous < current;
    root.querySelector("[data-month-next]").disabled = false;
    void bounds;
  }

  async function loadMonth({ showStatus = true } = {}) {
    const bounds = monthBounds();
    const requestId = ++state.monthRequestId;
    state.availableDates.clear();
    renderCalendar();
    if (showStatus && state.bookingEnabled) setStatus("Загружаем доступные даты…");
    try {
      const data = await request(`${API_ROOT}/availability?from=${bounds.start}&to=${bounds.end}`);
      if (requestId !== state.monthRequestId || monthBounds().start !== bounds.start) return false;
      for (const item of data.dates) state.availableDates.set(item.date, item.available_count);
      renderCalendar();
      if (state.selectedDate && !state.availableDates.has(state.selectedDate)) {
        state.selectedDate = null;
        state.selectedSlot = null;
        dateSummary.textContent = "Выберите дату";
        timeSummary.textContent = "Время не выбрано";
        durationSummary.textContent = "Продолжительность будет указана после выбора времени";
        renderSlots([]);
        renderCalendar();
      }
      if (showStatus && state.bookingEnabled) {
        setStatus(data.dates.length ? "Выберите дату для просмотра свободного времени." : "В этом месяце нет свободного времени.");
      }
      return true;
    } catch (error) {
      if (requestId !== state.monthRequestId) return false;
      setStatus(error.status === 503 ? "Сервис временно недоступен. Попробуйте позже." : error.message, true);
      return false;
    }
  }

  async function selectDate(date, { showStatus = true, allowWhileSubmitting = false } = {}) {
    if (state.isSubmitting && !allowWhileSubmitting) return false;
    const requestId = ++state.slotsRequestId;
    state.selectedDate = date;
    state.selectedSlot = null;
    state.idempotencyKey = null;
    state.requestFingerprint = null;
    dateSummary.textContent = dateText(date, { weekday: "long", day: "numeric", month: "long" });
    timeSummary.textContent = "Загружаем время…";
    durationSummary.textContent = "";
    renderCalendar();
    if (showStatus) setStatus("Загружаем свободное время…");
    continueButton.disabled = true;
    slotsList.replaceChildren();
    const loading = document.createElement("p");
    loading.className = "booking-times__empty";
    loading.textContent = "Загружаем свободное время…";
    slotsList.append(loading);
    try {
      const data = await request(`${API_ROOT}/slots?date=${date}`);
      if (requestId !== state.slotsRequestId || state.selectedDate !== date) return false;
      if (data.date !== date || !Array.isArray(data.slots)) {
        renderSlots([]);
        setStatus("Не удалось загрузить актуальное расписание. Выберите дату ещё раз.", true);
        return false;
      }
      renderSlots(data.slots, date);
      if (data.slots.length) {
        if (showStatus) setStatus("Выберите свободное время для консультации.");
      } else {
        if (showStatus) setStatus("На эту дату свободного времени больше нет.");
      }
      return true;
    } catch (error) {
      if (requestId !== state.slotsRequestId || state.selectedDate !== date) return false;
      renderSlots([]);
      setStatus(error.status === 503 ? "Сервис временно недоступен. Попробуйте позже." : error.message, true);
      return false;
    }
  }

  function renderSlots(slots, date = null) {
    slotsList.replaceChildren();
    if (!slots.length) {
      const empty = document.createElement("p");
      empty.className = "booking-times__empty";
      empty.textContent = date ? "На выбранную дату свободного времени нет." : "Выберите дату со свободным временем.";
      slotsList.append(empty);
      return;
    }
    for (const slot of slots) {
      const button = document.createElement("button");
      button.type = "button";
      button.className = "booking-time";
      button.textContent = slot.start;
      button.setAttribute("aria-label", `${slot.start}–${slot.end}, ${slot.duration_minutes} мин.`);
      button.setAttribute("aria-pressed", "false");
      button.addEventListener("click", () => {
        if (state.isSubmitting || state.selectedDate !== date) return;
        state.selectedSlot = { ...slot, date };
        state.idempotencyKey = null;
        state.requestFingerprint = null;
        for (const item of slotsList.querySelectorAll(".booking-time")) {
          const selected = item === button;
          item.classList.toggle("is-selected", selected);
          item.setAttribute("aria-pressed", String(selected));
        }
        timeSummary.textContent = `${slot.start}–${slot.end}`;
        durationSummary.textContent = `Продолжительность: ${slot.duration_minutes} мин.`;
        continueButton.disabled = false;
      });
      slotsList.append(button);
    }
  }

  function moveMonth(amount) {
    if (state.isSubmitting) return;
    state.slotsRequestId += 1;
    state.month = new Date(Date.UTC(state.month.getUTCFullYear(), state.month.getUTCMonth() + amount, 1));
    state.selectedDate = null;
    state.selectedSlot = null;
    state.idempotencyKey = null;
    dateSummary.textContent = "Выберите дату";
    timeSummary.textContent = "Время не выбрано";
    durationSummary.textContent = "Продолжительность будет указана после выбора времени";
    continueButton.disabled = true;
    renderSlots([]);
    renderCalendar();
    void loadMonth();
  }

  root.querySelector("[data-month-prev]").addEventListener("click", () => moveMonth(-1));
  root.querySelector("[data-month-next]").addEventListener("click", () => moveMonth(1));
  continueButton.addEventListener("click", () => {
    if (!state.selectedSlot || state.selectedSlot.date !== state.selectedDate || !state.bookingEnabled || state.isSubmitting) return;
    dateStep.hidden = true;
    contactStep.hidden = false;
    formError.textContent = "";
    form.scrollIntoView({ behavior: "smooth", block: "start" });
  });
  root.querySelector("[data-back-to-dates]").addEventListener("click", () => {
    if (state.isSubmitting) return;
    contactStep.hidden = true;
    dateStep.hidden = false;
    continueButton.focus();
  });

  form.addEventListener("submit", async event => {
    event.preventDefault();
    formError.textContent = "";
    if (state.isSubmitting) return;
    if (!state.bookingEnabled || !state.selectedSlot || state.selectedSlot.date !== state.selectedDate) {
      formError.textContent = "Выберите доступное время и проверьте настройки согласия.";
      return;
    }
    const nameInput = form.elements.namedItem("patient_name");
    const phoneInput = form.elements.namedItem("patient_phone");
    const consentInput = form.elements.namedItem("consent");
    const name = nameInput.value.trim().replace(/\s+/g, " ");
    const phone = phoneInput.value.trim();
    if (name.length < 2 || name.length > 100) {
      formError.textContent = "Имя должно содержать от 2 до 100 символов.";
      nameInput.focus();
      return;
    }
    if (!/^[0-9+()\s.-]{7,30}$/.test(phone)) {
      formError.textContent = "Укажите корректный номер телефона с кодом страны.";
      phoneInput.focus();
      return;
    }
    if (!consentInput.checked) {
      formError.textContent = "Отметьте согласие на обработку персональных данных.";
      consentInput.focus();
      return;
    }
    const normalizedPhone = phone.replace(/[\s().-]/g, "").replace(/^00/, "+");
    const requestBody = {
      slot_id: state.selectedSlot.id,
      patient_name: name,
      patient_phone: normalizedPhone,
      consent: true,
      slot_starts_at: state.selectedSlot.starts_at,
      slot_ends_at: state.selectedSlot.ends_at,
      privacy_policy_version: state.privacyPolicyVersion
    };
    const fingerprint = JSON.stringify(requestBody);
    if (!state.idempotencyKey || state.requestFingerprint !== fingerprint) {
      state.idempotencyKey = crypto.randomUUID();
      state.requestFingerprint = fingerprint;
    }
    requestBody.idempotency_key = state.idempotencyKey;
    setSubmissionLock(true);
    submitButton.textContent = "Отправляем…";
    try {
      const result = await request(`${API_ROOT}/appointments`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(requestBody)
      });
      root.querySelector("[data-success-datetime]").textContent = `${dateText(result.date, { weekday: "long", day: "numeric", month: "long", year: "numeric" })}, ${result.start}–${result.end}`;
      root.querySelector("[data-success-duration]").textContent = `${result.duration_minutes} мин.`;
      root.querySelector("[data-success-id]").textContent = result.booking_id;
      contactStep.hidden = true;
      dateStep.hidden = true;
      successPanel.hidden = false;
      setStatus("Запись успешно подтверждена.");
      successPanel.scrollIntoView({ behavior: "smooth", block: "start" });
    } catch (error) {
      if (error.code === "policy_changed") {
        try {
          applyConfig(await request(`${API_ROOT}/config`));
          consentInput.checked = false;
          state.idempotencyKey = null;
          state.requestFingerprint = null;
          formError.textContent = "Политика обработки данных обновилась. Ознакомьтесь с актуальной версией и подтвердите согласие заново.";
          setStatus("Требуется повторное согласие с актуальной политикой.", true);
        } catch (refreshError) {
          formError.textContent = refreshError.status === 503
            ? "Сервис временно недоступен. Попробуйте позже."
            : refreshError.message;
          setStatus(formError.textContent, true);
        }
      } else if (error.status === 409 && ["slot_unavailable", "slot_changed", "appointment_cancelled"].includes(error.code)) {
        const requestedDate = state.selectedDate;
        state.selectedSlot = null;
        state.idempotencyKey = null;
        state.requestFingerprint = null;
        contactStep.hidden = true;
        dateStep.hidden = false;
        formError.textContent = "";
        continueButton.disabled = true;
        timeSummary.textContent = "Время не выбрано";
        durationSummary.textContent = "Продолжительность будет указана после выбора времени";
        renderSlots([]);
        const monthLoaded = await loadMonth({ showStatus: false });
        const slotsLoaded = monthLoaded && requestedDate
          ? await selectDate(requestedDate, { showStatus: false, allowWhileSubmitting: true })
          : false;
        if (monthLoaded && slotsLoaded) {
          const messages = {
            slot_unavailable: "Это время уже занято. Пожалуйста, выберите другое.",
            slot_changed: "Время консультации изменилось. Пожалуйста, выберите удобное время заново",
            appointment_cancelled: "Эта запись отменена. Выберите время заново и подтвердите запись новым запросом."
          };
          setStatus(messages[error.code], true);
        }
      } else {
        formError.textContent = error.status === 503
          ? "Сервис временно недоступен. Попробуйте позже."
          : error.message;
        if (error.status === 503 || error.code === "network_error") {
          setStatus(formError.textContent, true);
        }
      }
    } finally {
      setSubmissionLock(false);
      submitButton.textContent = "Подтвердить запись";
    }
  });

  async function initialize() {
    try {
      const config = await request(`${API_ROOT}/config`);
      applyConfig(config);
      if (!state.timezone) {
        setStatus(config.message || "Онлайн-запись временно недоступна", true);
        renderSlots([]);
        return;
      }
      const today = clinicToday();
      const [year, month] = today.split("-").map(Number);
      state.month = new Date(Date.UTC(year, month - 1, 1));
      renderCalendar();
      if (!state.bookingEnabled) {
        setStatus("Онлайн-запись временно недоступна. Форма не принимает персональные данные.", true);
      } else {
        setStatus("Загружаем доступные даты…");
      }
      await loadMonth({ showStatus: state.bookingEnabled });
    } catch (error) {
      setStatus(error.status === 503 ? "Сервис временно недоступен. Попробуйте позже." : error.message, true);
      renderSlots([]);
    }
  }

  void initialize();
}
