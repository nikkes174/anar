(() => {
  const API = "/api/admin";
  const titles = {
    clients: "Клиенты",
    habits: "Привычки",
    orders: "Заявки и заказы",
    consultations: "Консультации",
    services: "Услуги",
    programs: "Сопровождение",
    materials: "Материалы",
    payments: "Оплаты",
    settings: "Настройки",
    analytics: "Аналитика",
    audit: "Журнал действий"
  };
  let csrf = "";
  let timezone = "Europe/Moscow";
  let servicesCache = null;
  let availableSlotsCache = null;
  let clientDetailSequence = 0;

  const one = selector => document.querySelector(selector);
  const all = selector => [...document.querySelectorAll(selector)];
  const statusLabels = {
    request: { new: "Новая", review: "На согласовании", accepted: "Принята", rejected: "Отклонена", canceled: "Отменена" },
    payment: { creating: "Создаётся", unpaid: "Не оплачено", paid: "Оплачено", pending: "Ожидает оплаты", waiting_for_capture: "Ожидает подтверждения", succeeded: "Оплачено", canceled: "Отменено", reconciliation: "На сверке", partial_refund: "Частичный возврат", refunded: "Возврат выполнен" },
    service: { awaiting_booking: "Ожидает записи", scheduled: "Запланировано", done: "Завершено", moved: "Перенесено", canceled: "Отменено", no_show: "Не состоялось", time_review: "Согласуется время", awaiting_start: "Ожидает начала", active: "Активно", paused: "На паузе", completed: "Завершено", terminated: "Прекращено" },
    consultation: { awaiting_booking: "Ожидает записи", scheduled: "Запланирована", done: "Завершена", moved: "Перенесена", canceled: "Отменена", no_show: "Не состоялась", time_review: "Согласуется время" },
    program: { awaiting_start: "Ожидает начала", active: "Активно", paused: "На паузе", completed: "Завершено", terminated: "Прекращено" },
    task: { pending: "Ожидает выполнения", done: "Выполнено", not_done: "Не выполнено", skipped: "Пропущено", canceled: "Отменено" },
    grant: { active: "Действует", revoked: "Отозвано", expired: "Истекло" },
    refund: { creating: "Создаётся", pending: "Ожидает", succeeded: "Возврат выполнен", canceled: "Отменён", reconciliation: "На сверке" }
  };
  const statusLabel = (value, type) => statusLabels[type]?.[value] || "Неизвестный статус";
  const timezoneLabel = value => value === "Europe/Moscow" ? "Московское время" : value;
  const timezoneValue = value => value === "Московское время" ? "Europe/Moscow" : value;
  let notificationTimer;

  function notify(message, error = false) {
    let notice = one("[data-console-notification]");
    if (!notice) {
      notice = document.createElement("div");
      notice.dataset.consoleNotification = "";
      notice.className = "admin-notification";
      document.body.append(notice);
    }
    notice.setAttribute("role", error ? "alert" : "status");
    notice.classList.toggle("is-error", error);
    notice.textContent = message;
    notice.hidden = false;
    clearTimeout(notificationTimer);
    notificationTimer = setTimeout(() => { notice.hidden = true; }, 6000);
  }

  function make(tag, className, text) {
    const item = document.createElement(tag);
    if (className) item.className = className;
    if (text !== undefined && text !== null) item.textContent = String(text);
    return item;
  }

  function action(label, callback, quiet = true) {
    const item = make("button", "admin-button" + (quiet ? " admin-button--quiet" : " admin-button--primary"), label);
    item.type = "button";
    item.addEventListener("click", callback);
    return item;
  }

  function money(cents, currency = "RUB") {
    return new Intl.NumberFormat("ru-RU", { style: "currency", currency, minimumFractionDigits: 0, maximumFractionDigits: 2 }).format((cents || 0) / 100);
  }

  function localDate(date = new Date()) {
    const parts = new Intl.DateTimeFormat("en-CA", { timeZone: timezone, year: "numeric", month: "2-digit", day: "2-digit" }).formatToParts(date);
    const values = Object.fromEntries(parts.map(part => [part.type, part.value]));
    return values.year + "-" + values.month + "-" + values.day;
  }

  function shiftDate(value, amount) {
    const parts = value.split("-").map(Number);
    return new Date(Date.UTC(parts[0], parts[1] - 1, parts[2] + amount)).toISOString().slice(0, 10);
  }

  function displayDate(value) {
    if (!value) return "—";
    const date = new Date(value.length === 10 ? value + "T12:00:00Z" : value);
    if (Number.isNaN(date.getTime())) return "—";
    return new Intl.DateTimeFormat("ru-RU", { dateStyle: "medium", timeZone: value.length === 10 ? "UTC" : timezone }).format(date);
  }

  function displayDateTime(value) {
    if (!value) return "Не назначено";
    const date = new Date(value);
    if (Number.isNaN(date.getTime())) return "Не назначено";
    return new Intl.DateTimeFormat("ru-RU", { dateStyle: "medium", timeStyle: "short", timeZone: timezone }).format(date);
  }

  function dateTimeInput(value) {
    const date = new Date(value);
    if (Number.isNaN(date.getTime())) return "";
    const parts = new Intl.DateTimeFormat("en-CA", {
      timeZone: timezone, year: "numeric", month: "2-digit", day: "2-digit",
      hour: "2-digit", minute: "2-digit", hourCycle: "h23"
    }).formatToParts(date);
    const values = Object.fromEntries(parts.map(part => [part.type, part.value]));
    return `${values.year}-${values.month}-${values.day}T${values.hour}:${values.minute}`;
  }

  function dateTimeToISO(value) {
    const match = /^(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2})$/.exec(value || "");
    if (!match) throw new Error("Укажите корректную дату и время.");
    const wanted = match.slice(1).map(Number);
    const target = Date.UTC(wanted[0], wanted[1] - 1, wanted[2], wanted[3], wanted[4]);
    let timestamp = target;
    for (let index = 0; index < 4; index += 1) {
      const parts = new Intl.DateTimeFormat("en-CA", {
        timeZone: timezone, year: "numeric", month: "2-digit", day: "2-digit",
        hour: "2-digit", minute: "2-digit", hourCycle: "h23"
      }).formatToParts(new Date(timestamp));
      const values = Object.fromEntries(parts.map(part => [part.type, Number(part.value)]));
      const represented = Date.UTC(values.year, values.month - 1, values.day, values.hour, values.minute);
      const difference = target - represented;
      timestamp += difference;
      if (difference === 0) break;
    }
    if (dateTimeInput(new Date(timestamp).toISOString()) !== value) {
      throw new Error("Это локальное время отсутствует из-за перехода часового пояса.");
    }
    return new Date(timestamp).toISOString();
  }

  async function api(path, options = {}) {
    const method = (options.method || "GET").toUpperCase();
    const headers = new Headers(options.headers || {});
    let body = options.body;
    if (!["GET", "HEAD"].includes(method) && csrf) headers.set("X-CSRF-Token", csrf);
    if (body && typeof body === "object" && !(body instanceof Blob) && !(body instanceof FormData)) {
      headers.set("Content-Type", "application/json");
      body = JSON.stringify(body);
    }
    const stopLoading = window.DNALoader?.begin({ surface: "admin", size: method === "GET" ? "medium" : "compact", label: "Загрузка" });
    try {
      const { response, data } = await window.DNALoader.requestJSON(API + path, { method, credentials: "same-origin", cache: "no-store", headers, body });
      if (response.status === 401) {
        window.location.assign("/miniapp/");
        throw Object.assign(new Error("Сессия завершена. Войдите снова."), { status: 401 });
      }
      if (!response.ok) {
        const detail = data && (data.detail || data.error);
        const message = typeof detail === "string" ? detail : Array.isArray(detail)
          ? detail.map(item => item.msg || "Проверьте поля формы").join(". ")
          : detail && typeof detail.message === "string" ? detail.message : "Не удалось выполнить операцию. Повторите попытку.";
        throw Object.assign(new Error(message), { status: response.status });
      }
      return data;
    } finally {
      stopLoading?.();
    }
  }

  function errorBox(container, error) {
    container.replaceChildren(make("p", "admin-form-error", error.message));
  }

  function table(headers, rows) {
    if (!rows.length) return make("p", "admin-empty", "Данных пока нет.");
    const wrap = make("div", "admin-table-wrap");
    const element = make("table", "admin-table" + (headers.length > 2 ? " admin-table--stack" : ""));
    const head = make("thead");
    const headRow = make("tr");
    for (const label of headers) headRow.append(make("th", "", label));
    head.append(headRow);
    const body = make("tbody");
    for (const cells of rows) {
      const row = make("tr");
      for (const [index, value] of cells.entries()) {
        const cell = make("td");
        cell.dataset.label = headers[index] || "";
        if (value instanceof Node) cell.append(value);
        else cell.textContent = value === null || value === undefined ? "—" : String(value);
        row.append(cell);
      }
      body.append(row);
    }
    element.append(head, body);
    wrap.append(element);
    return wrap;
  }

  function formField(form, labelText, name, type, value, options = {}) {
    const label = make("label", options.wide ? "admin-console-wide" : "");
    label.append(make("span", "", labelText));
    let control;
    if (type === "textarea") {
      control = make("textarea");
      control.value = value === null || value === undefined ? "" : String(value);
    } else if (type === "select") {
      control = make("select");
      for (const [key, text] of options.choices || []) {
        const option = make("option", "", text);
        option.value = key;
        option.selected = String(value) === String(key);
        control.append(option);
      }
    } else {
      control = make("input");
      control.type = type;
      if (value !== null && value !== undefined) control.value = String(value);
    }
    control.name = name;
    if (options.required) control.required = true;
    if (options.min !== undefined) control.min = String(options.min);
    if (options.max !== undefined) control.max = String(options.max);
    if (options.step !== undefined) control.step = String(options.step);
    if (options.maxlength !== undefined) control.maxLength = options.maxlength;
    if (options.rows !== undefined) control.rows = options.rows;
    label.append(control);
    form.append(label);
    return control;
  }

  function checkField(form, labelText, name, checked) {
    const label = make("label", "admin-console-check");
    const input = make("input");
    input.type = "checkbox";
    input.name = name;
    input.checked = Boolean(checked);
    label.append(input, make("span", "", labelText));
    form.append(label);
    return input;
  }

  function submitButton(form, label) {
    const item = make("button", "admin-button admin-button--primary", label);
    item.type = "submit";
    form.append(item);
    return item;
  }

  function setView(view) {
    if (!titles[view]) return;
    for (const section of all("[data-view]")) section.hidden = section.dataset.view !== view;
    for (const button of all(".admin-navigation button")) {
      button.classList.toggle("is-active", button.dataset.consoleView === view || button.dataset.viewLink === view);
    }
    one("[data-page-title]").textContent = titles[view];
    one("[data-sidebar]").classList.remove("is-open");
    one("[data-sidebar-toggle]").setAttribute("aria-expanded", "false");
    void loadView(view);
  }

  async function ensureServices() {
    if (servicesCache) return servicesCache;
    const result = await api("/services");
    servicesCache = result.services || [];
    return servicesCache;
  }

  async function getAvailableSlots() {
    if (availableSlotsCache) return availableSlotsCache;
    const start = localDate();
    const end = shiftDate(start, 60);
    const result = await api("/schedule?from=" + encodeURIComponent(start) + "&to=" + encodeURIComponent(end) + "&timezone=" + encodeURIComponent(timezone));
    availableSlotsCache = (result.slots || []).filter(slot => slot.is_available);
    return availableSlotsCache;
  }

  function selectSlots(select, slots) {
    select.replaceChildren();
    const first = make("option", "", slots.length ? "Выберите время" : "Свободных интервалов нет");
    first.value = "";
    select.append(first);
    for (const slot of slots) {
      const option = make("option", "", slot.date + ", " + slot.start + "–" + slot.end);
      option.value = String(slot.id);
      select.append(option);
    }
    select.disabled = !slots.length;
  }

  async function loadClients() {
    const searchSequence = ++clientDetailSequence;
    const form = one("[data-client-search]");
    const target = one("[data-client-list]");
    const detail = one("[data-client-detail]");
    const params = new URLSearchParams({ q: String(new FormData(form).get("q") || ""), limit: "100" });
    try {
      const result = await api("/clients?" + params);
      if (searchSequence !== clientDetailSequence) return;
      const rows = (result.clients || []).map(client => [
        client.id,
        [client.first_name, client.last_name].filter(Boolean).join(" ") || "Без имени",
        client.username ? "@" + client.username : "—",
        client.telegram_user_id || "—",
        action("Открыть", async () => {
          const detailSequence = ++clientDetailSequence;
          detail.hidden = true;
          try {
            const data = await api("/clients/" + encodeURIComponent(client.id));
            if (detailSequence !== clientDetailSequence) return;
            detail.hidden = false;
            detail.replaceChildren(make("h3", "", "Карточка клиента · " + ([data.client.first_name, data.client.last_name].filter(Boolean).join(" ") || "Без имени")));
            detail.append(make("p", "", "Telegram ID: " + (data.client.telegram_user_id || "—") + " · Часовой пояс: " + timezoneLabel(data.client.timezone)));
            detail.append(make("h3", "", "Заказы"));
            detail.append(table(["ID", "Услуга", "Сумма", "Заявка", "Оплата", "Услуга"], (data.orders || []).map(order => [
              order.id, order.service_id, money(order.amount_cents, order.currency), statusLabel(order.request_status, "request"), statusLabel(order.payment_status, "payment"), statusLabel(order.service_status, "service")
            ])));
            detail.append(make("h3", "", "Права доступа"));
            detail.append(table(["Тип", "Статус", "Начало", "Окончание"], (data.grants || []).map(grant => [
              ({ cabinet: "Кабинет", consultation: "Консультация", accompaniment: "Сопровождение" })[grant.type] || "Доступ", statusLabel(grant.status, "grant"), displayDateTime(grant.starts_at), displayDateTime(grant.ends_at)
            ])));
            detail.append(make("h3", "", "Оплаты и возвраты"));
            detail.append(table(["Заказ", "Сумма", "Статус", "Дата"], (data.payments || []).map(payment => [
              payment.order_id, money(payment.amount_cents, payment.currency), statusLabel(payment.status, "payment"), displayDateTime(payment.created_at)
            ])));
            detail.append(table(["Возврат", "Заказ", "Сумма", "Статус", "Дата"], (data.refunds || []).map(refund => [
              refund.id, refund.order_id, money(refund.amount_cents, refund.currency), statusLabel(refund.status, "refund"), displayDateTime(refund.created_at)
            ])));
            detail.append(make("h3", "", "Записи"));
            detail.append(table(["Статус", "Начало", "Имя", "Телефон"], (data.consultations || []).map(consultation => [
              statusLabel(consultation.status, "consultation"), displayDateTime(consultation.starts_at), consultation.patient_name || "—", consultation.contact_phone || "—"
            ])));
            detail.append(make("h3", "", "Сопровождение"));
            detail.append(table(["Статус", "Начало", "Окончание"], (data.programs || []).map(program => [
              statusLabel(program.status, "program"), displayDate(program.starts_on), displayDate(program.ends_on)
            ])));
            detail.append(make("h3", "", "Задачи"));
            detail.append(table(["Задача", "Статус", "Срок"], (data.tasks || []).map(task => [
              task.title, statusLabel(task.status, "task"), displayDateTime(task.due_at)
            ])));
            window.AdminHabits.attachClient(detail, client.id);
          } catch (error) {
            if (detailSequence === clientDetailSequence) { errorBox(detail, error); detail.hidden = false; }
          }
        })
      ]);
      target.replaceChildren(table(["ID", "Клиент", "Username", "Telegram ID", ""], rows));
      detail.hidden = true;
    } catch (error) { if (searchSequence === clientDetailSequence) errorBox(target, error); }
  }

  async function loadOrders() {
    const form = one("[data-order-search]");
    const target = one("[data-order-list]");
    try {
      const services = await ensureServices();
      const serviceSelect = one("[data-order-services]");
      const selected = serviceSelect.value;
      serviceSelect.replaceChildren();
      for (const service of services) {
        const option = make("option", "", service.title);
        option.value = String(service.id);
        option.selected = String(service.id) === selected;
        serviceSelect.append(option);
      }
      const data = new FormData(form);
      const params = new URLSearchParams();
      if (data.get("q")) params.set("q", data.get("q"));
      if (data.get("status")) params.set("status", data.get("status"));
      const query = params.toString();
      const result = await api("/orders" + (query ? "?" + query : ""));
      const orders = result.orders || [];
      const rows = [];
      for (const order of orders) {
        const service = services.find(item => item.id === order.service_id);
        const actions = make("div", "admin-console-row-actions");
        const status = make("select");
        for (const [value, label] of [["new", "Новая"], ["review", "На согласовании"], ["accepted", "Принята"], ["rejected", "Отклонена"], ["canceled", "Отменена"]]) {
          const option = make("option", "", label);
          option.value = value;
          option.selected = value === order.request_status;
          status.append(option);
        }
        actions.append(status, action("Сохранить статус", async () => {
          try {
            await api("/orders/" + encodeURIComponent(order.id) + "/status", { method: "PATCH", body: { status: status.value } });
            await loadOrders();
          } catch (error) { notify(error.message, true); }
        }));
        if (order.payment_status === "paid" && service && service.type === "consultation" && order.service_status !== "scheduled") {
          const details = make("details");
          details.append(make("summary", "", "Назначить время"));
          const slotSelect = make("select");
          const slotLabel = make("label", "admin-console-inline");
          slotLabel.append(make("span", "", "Свободный интервал"), slotSelect);
          details.append(slotLabel);
          const schedule = action("Подтвердить время", async () => {
            if (!slotSelect.value) return;
            try {
              await api("/orders/" + encodeURIComponent(order.id) + "/schedule", {
                method: "POST", body: { slot_id: Number(slotSelect.value), meeting_instructions: "" }
              });
              availableSlotsCache = null;
              await loadOrders();
            } catch (error) { notify(error.message, true); }
          }, false);
          details.append(schedule);
          actions.append(details);
          void getAvailableSlots().then(slots => selectSlots(slotSelect, slots)).catch(error => {
            slotSelect.replaceChildren(make("option", "", error.message));
          });
        }
        rows.push([
          order.id,
          order.client_id || "—",
          service ? service.title : "Услуга " + order.service_id,
          money(order.amount_cents, order.currency),
          statusLabel(order.request_status, "request"),
          statusLabel(order.payment_status, "payment"),
          statusLabel(order.service_status, "service"),
          actions
        ]);
      }
      target.replaceChildren(table(["ID заказа", "Клиент ID", "Услуга", "Сумма", "Заявка", "Платёж", "Оказание", "Действия"], rows));
    } catch (error) { errorBox(target, error); }
  }

  async function loadConsultations() {
    const form = one("[data-consultation-search]");
    const data = new FormData(form);
    const params = new URLSearchParams();
    if (data.get("start")) params.set("start", data.get("start"));
    if (data.get("end")) params.set("end", data.get("end"));
    const target = one("[data-consultation-list]");
    try {
      const query = params.toString();
      const result = await api("/consultations" + (query ? "?" + query : ""));
      await loadConsultationChangeRequests();
      const slots = await getAvailableSlots().catch(() => []);
      const rows = (result.consultations || []).map(item => {
        const actions = make("div", "admin-console-row-actions");
        const statuses = make("select");
        for (const [value, label] of [["done", "Проведена"], ["no_show", "Неявка"], ["canceled", "Отменена"]]) {
          const option = make("option", "", label);
          option.value = value;
          statuses.append(option);
        }
        actions.append(statuses, action("Обновить статус", async () => {
          try {
            await api("/consultations/" + encodeURIComponent(item.id) + "/status", { method: "PATCH", body: { status: statuses.value } });
            await loadConsultations();
          } catch (error) { notify(error.message, true); }
        }));
        if (item.status === "scheduled" || item.status === "moved") {
          const details = make("details");
          details.append(make("summary", "", "Перенести"));
          const select = make("select");
          selectSlots(select, slots);
          details.append(select, action("Сохранить перенос", async () => {
            if (!select.value) return;
            try {
              await api("/consultations/" + encodeURIComponent(item.id) + "/move", {
                method: "POST", body: { slot_id: Number(select.value), meeting_instructions: item.instructions || "" }
              });
              availableSlotsCache = null;
              await loadConsultations();
            } catch (error) { notify(error.message, true); }
          }, false));
          actions.append(details);
        }
        return [item.id, item.client_name || "—", item.phone || "—", displayDateTime(item.starts_at), statusLabel(item.status, "consultation"), actions];
      });
      target.replaceChildren(table(["ID", "Клиент", "Телефон", "Время", "Статус", "Действия"], rows));
    } catch (error) { errorBox(target, error); }
  }

  async function loadConsultationChangeRequests() {
    const target = one("[data-consultation-change-requests]");
    try {
      const result = await api("/consultation-change-requests");
      const rows = (result.requests || []).map(item => {
        const reject = action("Отклонить", async () => {
          try {
            await api("/consultation-change-requests/" + encodeURIComponent(item.id), {
              method: "PATCH", body: { status: "rejected" }
            });
            await loadConsultationChangeRequests();
          } catch (error) { notify(error.message, true); }
        });
        return [item.client_name || ("Клиент " + item.client_id), item.consultation_id,
          item.request_type === "reschedule" ? "Перенос" : "Отмена", displayDateTime(item.created_at), reject];
      });
      target.replaceChildren(rows.length ? table(["Клиент", "Запись", "Запрос", "Создан", "Действия"], rows) : make("p", "admin-form-hint", "Новых запросов нет."));
    } catch (error) { errorBox(target, error); }
  }

  function rublesValue(cents) {
    const whole = Math.floor(cents / 100);
    const fraction = cents % 100;
    return fraction ? `${whole},${String(fraction).padStart(2, "0")}` : String(whole);
  }

  function rublesToCents(value) {
    const match = /^(\d+)(?:[.,](\d{1,2}))?$/.exec(value.trim());
    if (!match) return null;
    const cents = Number(match[1]) * 100 + Number((match[2] || "").padEnd(2, "0"));
    return Number.isSafeInteger(cents) && cents <= 100000000 ? cents : null;
  }

  async function loadServices() {
    const target = one("[data-service-list]");
    try {
      const services = await ensureServices();
      target.replaceChildren();
      for (const item of services) {
        const form = make("form", "admin-console-card admin-console-form admin-service-card");
        form.append(make("h3", "", item.title));
        formField(form, "Название", "title", "text", item.title, { wide: true, required: true, maxlength: 160 });
        formField(form, "Описание", "description", "textarea", item.description, { wide: true, maxlength: 10000, rows: 4 });
        const price = formField(form, "Стоимость, ₽", "price_rubles", "text", rublesValue(item.price_cents), { required: true, maxlength: 12 });
        price.inputMode = "decimal";
        price.addEventListener("input", () => price.setCustomValidity(""));
        let capacity;
        if (item.type === "consultation") {
          formField(form, "Продолжительность, минут", "consultation_minutes", "number", item.consultation_minutes, { min: 15, max: 240, step: 1, required: true });
        } else if (item.type === "accompaniment") {
          formField(form, "Продолжительность, дней", "duration_days", "number", item.duration_days, { min: 1, max: 365, step: 1, required: true });
          capacity = formField(form, "Максимальное количество клиентов", "capacity", "number", item.capacity, { min: 1, max: 5000, step: 1 });
          capacity.placeholder = "Без ограничений";
        }
        const publish = checkField(form, "Услуга доступна для записи", "published", item.published);
        const feedback = make("p", "admin-service-feedback");
        feedback.setAttribute("role", "status");
        feedback.hidden = true;
        const reload = make("button", "admin-button admin-button--quiet", "Загрузить актуальные условия");
        reload.type = "button";
        reload.hidden = true;
        form.append(feedback, reload);
        const save = submitButton(form, "Сохранить");
        let saving = false;
        let needsReload = false;
        reload.addEventListener("click", async () => {
          if (saving) return;
          saving = true;
          save.disabled = true;
          window.DNALoader?.setButton(reload, "Загрузка условий");
          try {
            const result = await api("/services");
            const latest = (result.services || []).find(service => service.id === item.id);
            if (!latest) throw new Error("Услуга больше недоступна.");
            Object.assign(item, latest);
            servicesCache = result.services;
            needsReload = false;
            reload.hidden = true;
            feedback.textContent = "Актуальные условия загружены. Проверьте введённые данные перед сохранением.";
          } catch (error) {
            feedback.textContent = error.message;
          } finally {
            saving = false;
            window.DNALoader?.restoreButton(reload);
            save.disabled = needsReload;
          }
        });
        form.addEventListener("submit", async event => {
          event.preventDefault();
          if (saving || needsReload) return;
          const cents = rublesToCents(price.value);
          if (cents === null) {
            price.setCustomValidity("Укажите стоимость от 0 до 1 000 000 ₽, не более двух знаков после запятой.");
            price.reportValidity();
            return;
          }
          const data = new FormData(form);
          const optionalNumber = name => data.get(name) ? Number(data.get(name)) : null;
          const payload = {
            title: data.get("title"),
            description: data.get("description"),
            price_cents: cents,
            terms_version: item.terms_version,
            ...(item.type === "accompaniment" ? { duration_days: optionalNumber("duration_days"), capacity: optionalNumber("capacity") } : {}),
            ...(item.type === "consultation" ? { consultation_minutes: optionalNumber("consultation_minutes") } : {}),
            published: publish.checked
          };
          saving = true;
          feedback.hidden = true;
          window.DNALoader?.setButton(save, "Сохранить");
          try {
            const result = await api("/services/" + encodeURIComponent(item.id), { method: "PUT", body: payload });
            Object.assign(item, payload, { version: result.version, title: result.title });
            form.querySelector("h3").textContent = result.title;
            if (price.value === data.get("price_rubles")) price.value = rublesValue(cents);
            notify("Изменения сохранены");
            servicesCache = null;
          } catch (error) {
            needsReload = error.status === 409;
            feedback.textContent = needsReload
              ? "Условия изменились. Загрузите актуальные условия и проверьте введённые данные."
              : error.message;
            feedback.hidden = false;
            reload.hidden = !needsReload;
          }
          finally {
            saving = false;
            window.DNALoader?.restoreButton(save);
            save.disabled = needsReload;
          }
        });
        target.append(form);
      }
    } catch (error) { errorBox(target, error); }
  }

  async function showProgramTasks(programId, container) {
    container.replaceChildren();
    try {
      const result = await api("/programs/" + encodeURIComponent(programId) + "/tasks");
      for (const task of result.tasks || []) {
        const form = make("form", "admin-console-inline");
        formField(form, "Задача", "title", "text", task.title, { required: true, maxlength: 200 });
        formField(form, "Срок (" + timezoneLabel(timezone) + ")", "due_at", "datetime-local", task.due_at ? dateTimeInput(task.due_at) : "");
        formField(form, "Статус", "status", "select", task.status, { choices: [["pending", "Ожидает"], ["done", "Выполнена"], ["not_done", "Не выполнена"], ["skipped", "Пропущена"], ["canceled", "Отменена"]] });
        form.append(action("Сохранить задачу", async () => {
          const data = new FormData(form);
          const due = data.get("due_at");
          try {
            await api("/tasks/" + encodeURIComponent(task.id), {
              method: "PATCH",
              body: { title: data.get("title"), due_at: due ? dateTimeToISO(due) : undefined, status: data.get("status") }
            });
            await showProgramTasks(programId, container);
          } catch (error) { notify(error.message, true); }
        }, false));
        container.append(form);
      }
      const create = make("form", "admin-console-form");
      create.append(make("h3", "", "Добавить индивидуальную задачу"));
      formField(create, "Название", "title", "text", "", { required: true, maxlength: 200 });
      formField(create, "Описание", "description", "textarea", "", { wide: true, maxlength: 3000 });
      formField(create, "Срок (" + timezoneLabel(timezone) + ")", "due_at", "datetime-local", "", { required: true });
      submitButton(create, "Добавить задачу");
      create.addEventListener("submit", async event => {
        event.preventDefault();
        const data = new FormData(create);
        try {
          await api("/programs/" + encodeURIComponent(programId) + "/tasks", {
            method: "POST",
            body: { title: data.get("title"), description: data.get("description"), due_at: dateTimeToISO(data.get("due_at")) }
          });
          await showProgramTasks(programId, container);
        } catch (error) { notify(error.message, true); }
      });
      container.append(create);
    } catch (error) { errorBox(container, error); }
  }

  async function showProgramCheckins(programId, container) {
    try {
      const result = await api("/programs/" + encodeURIComponent(programId) + "/check-ins");
      container.replaceChildren(table(["Неделя", "Выполнение", "Препятствия", "Разговор", "Материалы", "Создан"], (result.check_ins || []).map(item => [
        item.week_number, item.completion_note || "—", item.obstacles || "—", item.needs_discussion ? "Да" : "Нет", item.needs_materials ? "Да" : "Нет", displayDateTime(item.created_at)
      ])));
    } catch (error) { errorBox(container, error); }
  }

  async function loadTemplates() {
    const target = one("[data-template-list]");
    const create = one("[data-template-create]");
    create.replaceChildren();
    create.append(make("h3", "", "Добавить шаблон"));
    formField(create, "Название", "title", "text", "", { required: true, maxlength: 200 });
    formField(create, "Описание", "description", "textarea", "", { wide: true, maxlength: 3000 });
    formField(create, "Срок после старта, дней", "due_offset_days", "number", 0, { min: 0, max: 365, required: true });
    formField(create, "Повторять каждые, дней", "recurrence_days", "number", "", { min: 1, max: 365 });
    const active = checkField(create, "Использовать при запуске новых периодов", "active", true);
    submitButton(create, "Добавить шаблон");
    create.onsubmit = async event => {
      event.preventDefault();
      const data = new FormData(create);
      try {
        await api("/task-templates", {
          method: "POST",
          body: {
            title: data.get("title"), description: data.get("description"),
            due_offset_days: Number(data.get("due_offset_days")),
            recurrence_days: data.get("recurrence_days") ? Number(data.get("recurrence_days")) : null,
            active: active.checked
          }
        });
        await loadTemplates();
      } catch (error) { notify(error.message, true); }
    };
    try {
      const result = await api("/task-templates");
      target.replaceChildren();
      for (const template of result.templates || []) {
        const form = make("form", "admin-console-card admin-console-form");
        form.append(make("h3", "", template.title + " · v" + template.version));
        formField(form, "Название", "title", "text", template.title, { required: true, maxlength: 200 });
        formField(form, "Описание", "description", "textarea", template.description, { wide: true, maxlength: 3000 });
        formField(form, "Срок после старта, дней", "due_offset_days", "number", template.due_offset_days, { min: 0, max: 365, required: true });
        formField(form, "Повторять каждые, дней", "recurrence_days", "number", template.recurrence_days, { min: 1, max: 365 });
        const enabled = checkField(form, "Использовать для новых периодов", "active", template.active);
        submitButton(form, "Сохранить новую версию");
        form.addEventListener("submit", async event => {
          event.preventDefault();
          const data = new FormData(form);
          try {
            await api("/task-templates/" + encodeURIComponent(template.id), {
              method: "PUT",
              body: {
                title: data.get("title"), description: data.get("description"),
                due_offset_days: Number(data.get("due_offset_days")),
                recurrence_days: data.get("recurrence_days") ? Number(data.get("recurrence_days")) : null,
                active: enabled.checked
              }
            });
            await loadTemplates();
          } catch (error) { notify(error.message, true); }
        });
        target.append(form);
      }
    } catch (error) { errorBox(target, error); }
  }

  async function loadPrograms() {
    const target = one("[data-program-list]");
    try {
      const result = await api("/programs");
      target.replaceChildren();
      for (const program of result.programs || []) {
        const card = make("article", "admin-console-card");
        card.append(make("h3", "", "Клиент #" + program.client_id + " · " + statusLabel(program.status, "program")));
        card.append(make("p", "", "Период: " + displayDate(program.starts_on) + " — " + displayDate(program.ends_on) + " · " + program.duration_days + " дней"));
        const controls = make("div", "admin-console-row-actions");
        if (["active", "paused"].includes(program.status)) {
          const review = make("input");
          review.type = "datetime-local";
          review.value = program.next_review_at ? dateTimeInput(program.next_review_at) : "";
          review.setAttribute("aria-label", "Следующий разбор, " + timezoneLabel(timezone));
          controls.append(review, action("Отметить разбор", async () => {
            try {
              await api("/programs/" + encodeURIComponent(program.id) + "/review", {
                method: "PATCH", body: { next_review_at: review.value ? dateTimeToISO(review.value) : null }
              });
              await loadPrograms();
            } catch (error) { notify(error.message, true); }
          }, false));
        }
        if (program.status === "awaiting_start") {
          const start = make("input");
          start.type = "date";
          start.value = localDate();
          controls.append(start, action("Запустить период", async () => {
            if (!start.value) return;
            try {
              await api("/programs/" + encodeURIComponent(program.id) + "/start", { method: "POST", body: { starts_on: start.value } });
              await loadPrograms();
            } catch (error) { notify(error.message, true); }
          }, false));
        }
        if (program.status === "active") {
          controls.append(action("Поставить на паузу", async () => {
            if (!await window.AdminUI.confirmAction("Приостановить сопровождение?", { accept: "Приостановить" })) return;
            try { await api("/programs/" + encodeURIComponent(program.id) + "/pause", { method: "POST" }); await loadPrograms(); }
            catch (error) { notify(error.message, true); }
          }));
        }
        if (program.status === "paused") {
          controls.append(action("Возобновить", async () => {
            try { await api("/programs/" + encodeURIComponent(program.id) + "/resume", { method: "POST" }); await loadPrograms(); }
            catch (error) { notify(error.message, true); }
          }, false));
        }
        if (["active", "paused", "awaiting_start"].includes(program.status)) {
          controls.append(action("Завершить", async () => {
            if (!await window.AdminUI.confirmAction("Завершить период сопровождения?", { accept: "Завершить" })) return;
            try { await api("/programs/" + encodeURIComponent(program.id) + "/finish", { method: "POST" }); await loadPrograms(); }
            catch (error) { notify(error.message, true); }
          }));
        }
        const tasks = make("div", "admin-console-detail");
        const checkins = make("div", "admin-console-detail");
        controls.append(action("Задачи", () => void showProgramTasks(program.id, tasks)));
        controls.append(action("Чек-ины", () => void showProgramCheckins(program.id, checkins)));
        card.append(controls, tasks, checkins);
        target.append(card);
      }
    } catch (error) { errorBox(target, error); }
  }

  async function loadMaterials() {
    const target = one("[data-material-list]");
    const form = one("[data-material-create]");
    form.replaceChildren();
    form.append(make("h3", "", "Добавить материал"));
    formField(form, "Название", "title", "text", "", { required: true, maxlength: 200 });
    formField(form, "Тип", "resource_type", "select", "text", { choices: [["text", "Текст"], ["link", "Ссылка"], ["pdf", "PDF"]] });
    formField(form, "Текст или ссылка", "content", "textarea", "", { wide: true, maxlength: 30000 });
    const published = checkField(form, "Опубликовать материал", "published", false);
    formField(form, "PDF файл", "file", "file", "", { wide: true });
    submitButton(form, "Создать материал");
    form.onsubmit = async event => {
      event.preventDefault();
      const data = new FormData(form);
      const type = String(data.get("resource_type"));
      const file = data.get("file");
      try {
        const created = await api("/materials", {
          method: "POST",
          body: {
            title: data.get("title"),
            resource_type: type,
            content: data.get("content") || "",
            private_storage_key: null,
            published: type === "pdf" ? false : published.checked
          }
        });
        if (type === "pdf" && file && file.size) {
          await api("/materials/" + encodeURIComponent(created.id) + "/file?publish=" + String(published.checked), {
            method: "PUT",
            headers: { "Content-Type": "application/pdf" },
            body: file
          });
        }
        form.reset();
        await loadMaterials();
      } catch (error) { notify(error.message, true); }
    };
    try {
      const result = await api("/materials");
      target.replaceChildren();
      for (const item of result.materials || []) {
        const card = make("form", "admin-console-card admin-console-form");
        card.append(make("h3", "", item.title + " · " + item.type + " · v" + item.version));
        formField(card, "Название", "title", "text", item.title, { required: true, maxlength: 200 });
        formField(card, "Тип", "resource_type", "select", item.type, { choices: [["text", "Текст"], ["link", "Ссылка"], ["pdf", "PDF"]] });
        formField(card, "Текст или ссылка", "content", "textarea", item.content, { wide: true, maxlength: 30000 });
        const publishedField = checkField(card, "Опубликован", "published", item.published);
        formField(card, "Заменить PDF", "file", "file", "", { wide: true });
        const clientId = formField(card, "Выдать клиенту ID", "client_id", "number", "", { min: 1 });
        const controls = make("div", "admin-console-row-actions");
        submitButton(card, "Сохранить материал");
        controls.append(action("Выдать клиенту", async () => {
          if (!clientId.value) return;
          try {
            await api("/materials/" + encodeURIComponent(item.id) + "/assign/" + encodeURIComponent(clientId.value), { method: "POST" });
            notify("Материал выдан.");
          } catch (error) { notify(error.message, true); }
        }));
        card.append(controls);
        card.addEventListener("submit", async event => {
          event.preventDefault();
          const data = new FormData(card);
          try {
            const file = data.get("file");
            await api("/materials/" + encodeURIComponent(item.id), {
              method: "PUT",
              body: {
                title: data.get("title"), resource_type: data.get("resource_type"),
                content: data.get("content") || "", private_storage_key: item.private_storage_key || null,
                published: data.get("resource_type") === "pdf" && !item.private_storage_key && file && file.size ? false : publishedField.checked
              }
            });
            if (file && file.size) {
              await api("/materials/" + encodeURIComponent(item.id) + "/file?publish=" + String(publishedField.checked), {
                method: "PUT", headers: { "Content-Type": "application/pdf" }, body: file
              });
            }
            await loadMaterials();
          } catch (error) { notify(error.message, true); }
        });
        target.append(card);
      }
    } catch (error) { errorBox(target, error); }
  }

  async function loadPayments() {
    const target = one("[data-payment-list]");
    const refunds = one("[data-refund-list]");
    try {
      const filter = new FormData(one("[data-payment-search]"));
      const params = new URLSearchParams();
      if (filter.get("q")) params.set("q", filter.get("q"));
      if (filter.get("status")) params.set("status", filter.get("status"));
      const query = params.toString();
      const results = await Promise.all([api("/payments" + (query ? "?" + query : "")), api("/refunds")]);
      const rows = (results[0].payments || []).map(payment => {
        const actions = make("div", "admin-console-row-actions");
        actions.append(action("Сверить", async () => {
          try { await api("/payments/" + encodeURIComponent(payment.id) + "/reconcile", { method: "POST" }); await loadPayments(); }
          catch (error) { notify(error.message, true); }
        }));
        if (payment.status === "succeeded") {
          const amount = make("input");
          amount.type = "number";
          amount.min = "0.01";
          amount.step = "0.01";
          amount.placeholder = "Сумма возврата, ₽";
          const refund = action("Оформить возврат", async () => {
            const cents = Math.round(Number(amount.value) * 100);
            if (!cents || !await window.AdminUI.confirmAction("Создать возврат " + money(cents, payment.currency) + " через ЮKassa?", {
              title: "Возврат платежа", accept: "Оформить возврат", danger: true
            })) return;
            try {
              await api("/orders/" + encodeURIComponent(payment.order.id) + "/refunds", { method: "POST", body: { amount_cents: cents } });
              await loadPayments();
            } catch (error) { notify(error.message, true); }
          }, false);
          actions.append(amount, refund);
        }
        return [payment.order.id, payment.provider_payment_id || "—", statusLabel(payment.status, "payment"), money(payment.amount_cents, payment.currency), displayDateTime(payment.created_at), actions];
      });
      target.replaceChildren(table(["Заказ", "ID ЮKassa", "Статус", "Сумма", "Создан", "Действия"], rows));
      refunds.replaceChildren(table(["ID", "Заказ", "Статус", "Сумма", "Создан"], (results[1].refunds || []).map(item => [
        item.id, item.order_id, statusLabel(item.status, "refund"), money(item.amount_cents, item.currency), displayDateTime(item.created_at)
      ])));
    } catch (error) { errorBox(target, error); }
  }

  async function loadSettings() {
    const form = one("[data-settings-form]");
    const documents = one("[data-document-list]");
    const documentForm = one("[data-document-create]");
    try {
      const result = await api("/settings");
      form.replaceChildren();
      formField(form, "Часовой пояс клиники", "clinic_timezone", "text", timezoneLabel(result.clinic_timezone), { required: true, maxlength: 100 });
      formField(form, "Время резерва, секунд", "reservation_ttl_seconds", "number", result.reservation_ttl_seconds, { min: 60, max: 3600, required: true });
      checkField(form, "Разрешить заявку на консультацию без выбранного слота", "booking_allow_without_slot", result.booking_allow_without_slot);
      formField(form, "Контактный телефон", "contact_phone", "tel", result.clinic_contacts?.phone || "", { maxlength: 100 });
      formField(form, "Контактная почта", "contact_email", "email", result.clinic_contacts?.email || "", { maxlength: 254 });
      formField(form, "Сайт", "contact_website", "url", result.clinic_contacts?.website || "", { maxlength: 500 });
      formField(form, "Шаблон напоминания о консультации", "template_consultation_reminder", "textarea", result.notification_templates?.consultation_reminder || "", { wide: true, maxlength: 500, rows: 3 });
      formField(form, "Шаблон напоминания о задаче", "template_task_reminder", "textarea", result.notification_templates?.task_reminder || "", { wide: true, maxlength: 500, rows: 3 });
      formField(form, "Шаблон недельного чек-ина", "template_weekly_checkin", "textarea", result.notification_templates?.weekly_checkin || "", { wide: true, maxlength: 500, rows: 3 });
      formField(form, "Шаблон окончания сопровождения", "template_program_ending", "textarea", result.notification_templates?.program_ending || "", { wide: true, maxlength: 500, rows: 3 });
      submitButton(form, "Сохранить настройки");
      form.onsubmit = async event => {
        event.preventDefault();
        const data = new FormData(form);
        try {
          await api("/settings", {
            method: "PATCH",
            body: {
              clinic_timezone: timezoneValue(String(data.get("clinic_timezone") || "").trim()),
              reservation_ttl_seconds: Number(data.get("reservation_ttl_seconds")),
              booking_allow_without_slot: data.has("booking_allow_without_slot"),
              clinic_contacts: { phone: data.get("contact_phone"), email: data.get("contact_email"), website: data.get("contact_website") },
              notification_templates: {
                consultation_reminder: data.get("template_consultation_reminder"),
                task_reminder: data.get("template_task_reminder"),
                weekly_checkin: data.get("template_weekly_checkin"),
                program_ending: data.get("template_program_ending")
              }
            }
          });
          availableSlotsCache = null;
          notify("Настройки сохранены.");
        } catch (error) { notify(error.message, true); }
      };
      const resultDocs = await api("/documents");
      documents.replaceChildren(table(["Ключ", "Версия", "Название", "URL", "Опубликован"], (resultDocs.documents || []).map(doc => [
        doc.key, doc.version, doc.title, doc.url, doc.published ? "Да" : "Нет"
      ])));
      documentForm.replaceChildren();
      formField(documentForm, "Ключ", "document_key", "text", "", { required: true, maxlength: 100 });
      formField(documentForm, "Версия", "version", "text", "", { required: true, maxlength: 100 });
      formField(documentForm, "Название", "title", "text", "", { required: true, maxlength: 200 });
      formField(documentForm, "HTTPS URL", "url", "url", "", { required: true, maxlength: 2000 });
      const publishDoc = checkField(documentForm, "Опубликовать эту версию", "published", false);
      submitButton(documentForm, "Добавить версию");
      documentForm.onsubmit = async event => {
        event.preventDefault();
        const data = new FormData(documentForm);
        try {
          await api("/documents", {
            method: "POST",
            body: {
              document_key: data.get("document_key"), version: data.get("version"),
              title: data.get("title"), url: data.get("url"), published: publishDoc.checked
            }
          });
          await loadSettings();
        } catch (error) { notify(error.message, true); }
      };
    } catch (error) { errorBox(form, error); }
  }

  async function loadAnalytics() {
    const form = one("[data-financials-form]");
    const startInput = form.elements.start;
    const endInput = form.elements.end;
    if (!startInput.value) startInput.value = localDate(new Date(new Date().getFullYear(), new Date().getMonth(), 1));
    if (!endInput.value) endInput.value = localDate();
    const target = one("[data-financials-summary]");
    try {
      const params = new URLSearchParams({ start: startInput.value, end: endInput.value });
      const result = await api("/financials?" + params);
      const tableRows = [
        ["Поступления", money(result.confirmed_receipts_cents)],
        ["Возвраты", money(result.confirmed_refunds_cents)],
        ["Денежный поток", money(result.cash_flow_cents)],
        ["Заявки", result.requests || 0], ["Оплаченные заказы", result.paid_orders || 0],
        ["Консультации", result.consultations || 0], ["Активные периоды", result.active_programs || 0],
        ["Завершённые периоды", result.completed_programs || 0], ["Продления", result.renewals || 0],
        ["Конверсия заявки в оплату", (result.conversion_percent || 0) + "%"]
      ];
      const exportLink = make("a", "admin-button admin-button--quiet", "Скачать CSV заказов");
      exportLink.href = API + "/orders/export.csv?" + params;
      const kindLabel = { consultation: "Консультации", program: "Сопровождение" };
      target.replaceChildren(
        table(["Показатель", "Значение"], tableRows),
        make("h3", "admin-console-subtitle", "Поступления по услугам"),
        table(["Тип услуги", "Сумма"], (result.service_receipts || []).map(row => [kindLabel[row.service_type] || row.service_type, money(row.amount_cents)])),
        make("h3", "admin-console-subtitle", "Источники заказов"),
        table(["Источник", "Заказы", "Сумма заказов"], (result.attribution || []).map(row => [row.source, row.orders, money(row.amount_cents)])),
        exportLink
      );
    } catch (error) { errorBox(target, error); }
  }

  async function loadAudit() {
    const target = one("[data-audit-list]");
    try {
      const result = await api("/audit-log?limit=200");
      target.replaceChildren(table(["Дата", "Администратор", "Действие", "Объект", "Детали"], (result.events || []).map(item => [
        displayDateTime(item.created_at), item.admin_id, item.action, item.object_type + " " + item.object_id, JSON.stringify(item.detail || {})
      ])));
    } catch (error) { errorBox(target, error); }
  }

  async function loadView(view) {
    const loaders = {
      clients: loadClients,
      habits: () => window.AdminHabits.loadList(),
      orders: loadOrders,
      consultations: loadConsultations,
      services: loadServices,
      programs: async () => { await Promise.all([loadPrograms(), loadTemplates()]); },
      materials: loadMaterials,
      payments: loadPayments,
      settings: loadSettings,
      analytics: loadAnalytics,
      audit: loadAudit
    };
    if (loaders[view]) await loaders[view]();
  }

  one("[data-client-search]").addEventListener("submit", event => { event.preventDefault(); void loadClients(); });
  one("[data-order-search]").addEventListener("submit", event => { event.preventDefault(); void loadOrders(); });
  one("[data-consultation-search]").addEventListener("submit", event => { event.preventDefault(); void loadConsultations(); });
  one("[data-payment-search]").addEventListener("submit", event => { event.preventDefault(); void loadPayments(); });
  one("[data-financials-form]").addEventListener("submit", event => { event.preventDefault(); void loadAnalytics(); });
  one("[data-manual-order]").addEventListener("submit", async event => {
    event.preventDefault();
    const form = event.currentTarget;
    const data = new FormData(form);
    try {
      await api("/orders", { method: "POST", body: { client_id: Number(data.get("client_id")), service_id: Number(data.get("service_id")) } });
      one("[data-order-error]").textContent = "Заявка создана.";
      await loadOrders();
    } catch (error) { one("[data-order-error]").textContent = error.message; }
  });
  for (const button of all("[data-console-view]")) {
    button.addEventListener("click", () => setView(button.dataset.consoleView));
  }

  async function initializeConsole() {
    try {
      const me = await api("/auth/me");
      csrf = me.csrf_token || "";
      const settings = await api("/settings");
      timezone = settings.clinic_timezone || me.timezone || timezone;
      if (!csrf) {
        const token = await api("/auth/csrf");
        csrf = token.csrf_token || token.token || "";
      }
    } catch (_error) {
      return;
    }
  }

  window.AdminHabits.init({ api });
  void initializeConsole();
})();
