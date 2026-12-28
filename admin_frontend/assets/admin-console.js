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
    settings: "Настройки",
    analytics: "Аналитика"
  };
  let csrf = "";
  let timezone = "Europe/Moscow";
  let servicesCache = null;
  let availableSlotsCache = null;
  let clientDetailSequence = 0;
  let openClientId = null;

  const one = selector => document.querySelector(selector);
  const all = selector => [...document.querySelectorAll(selector)];
  const statusLabels = {
    request: { new: "Новая", review: "На согласовании", accepted: "Принята", rejected: "Отклонена", canceled: "Отменена" },
    service: { awaiting_booking: "Ожидает записи", scheduled: "Запланировано", done: "Завершено", moved: "Перенесено", canceled: "Отменено", no_show: "Не состоялось", time_review: "Согласуется время", awaiting_start: "Ожидает начала", active: "Активно", paused: "На паузе", completed: "Завершено", terminated: "Прекращено" },
    consultation: { awaiting_booking: "Ожидает записи", scheduled: "Запланирована", done: "Завершена", moved: "Перенесена", canceled: "Отменена", no_show: "Не состоялась", time_review: "Согласуется время" },
    program: { awaiting_start: "Ожидает начала", awaiting_payment: "Ожидает оплаты", active: "Активно", paused: "На паузе", completed: "Завершено", terminated: "Прекращено" },
    task: { pending: "Ожидает выполнения", done: "Выполнено", not_done: "Не выполнено", skipped: "Пропущено", canceled: "Отменено" },
    grant: { active: "Действует", revoked: "Отозвано", expired: "Истекло" }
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

  function patientLink(id, label) {
    if (!id) return label || "—";
    const button = make("button", "admin-patient-link", label || "Пациент");
    button.type = "button";
    button.addEventListener("click", () => void window.showAppointment(id));
    return button;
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

  function clientPicker(parent, name = "client_id", required = true) {
    const root = make("div", "admin-client-picker");
    const search = formField(root, "Найти клиента", "client_search", "search", "", { maxlength: 100 });
    search.placeholder = "Имя или username";
    const select = formField(root, "Клиент", name, "select", "", { required, choices: [["", "Выберите клиента"]] });
    const message = make("small", "admin-form-hint");
    message.setAttribute("role", "status"); root.append(message); parent.append(root);
    let sequence = 0, timer;
    async function load() {
      const current = ++sequence;
      message.textContent = "Поиск…";
      try {
        const result = await api("/clients?" + new URLSearchParams({ q: search.value.trim(), limit: "30" }));
        if (current !== sequence || !root.isConnected) return;
        select.replaceChildren(new Option("Выберите клиента", ""));
        for (const client of result.clients || []) {
          const label = [client.first_name, client.last_name].filter(Boolean).join(" ") || "Без имени";
          select.append(new Option(label + (client.username ? " · @" + client.username : ""), client.id));
        }
        message.textContent = select.options.length === 1 ? "Клиенты не найдены." : "";
      } catch (error) { if (current === sequence) message.textContent = error.message; }
    }
    search.addEventListener("input", () => {
      ++sequence; clearTimeout(timer);
      select.replaceChildren(new Option("Выберите клиента", ""));
      select.dispatchEvent(new Event("change"));
      timer = setTimeout(() => void load(), 250);
    });
    search.addEventListener("focus", () => { if (select.options.length === 1) void load(); });
    select.addEventListener("focus", () => { if (select.options.length === 1) void load(); });
    return select;
  }

  function materialRecipientPicker(parent) {
    const root = make("div", "admin-client-picker");
    const search = formField(root, "Найти клиента", "material_client_search", "search", "", { maxlength: 100 });
    search.placeholder = "Имя или имя пользователя";
    const client = formField(root, "Клиент", "client_id", "select", "", { choices: [["", "Выберите клиента"]] });
    const order = formField(root, "Заявка клиента", "material_order", "select", "", { choices: [["", "Выберите заявку"]] });
    const message = make("small", "admin-form-hint");
    message.setAttribute("role", "status");
    const retry = action("Повторить", () => void load());
    retry.hidden = true;
    root.append(message, retry);
    parent.append(root);
    let sequence = 0, timer, loadedQuery = null, pendingQuery = null;
    let clients = new Map();

    function resetOrders() {
      order.replaceChildren(new Option("Выберите заявку", ""));
    }
    function resetClients() {
      clients = new Map();
      client.replaceChildren(new Option("Выберите клиента", ""));
      resetOrders();
    }
    async function load() {
      const query = search.value.trim();
      if (pendingQuery === query || loadedQuery === query) return;
      const current = ++sequence;
      pendingQuery = query;
      retry.hidden = true;
      message.textContent = "Поиск…";
      try {
        const result = await api("/material-recipients?" + new URLSearchParams({ q: query, limit: "30" }));
        if (current !== sequence || !root.isConnected) return;
        resetClients();
        for (const entry of result.clients || []) {
          clients.set(String(entry.id), entry);
          const label = [entry.first_name, entry.last_name].filter(Boolean).join(" ") || "Без имени";
          client.append(new Option(label + (entry.username ? " · @" + entry.username : ""), entry.id));
        }
        loadedQuery = query;
        message.textContent = clients.size ? "" : "Подходящие клиенты не найдены.";
      } catch (error) {
        if (current !== sequence || !root.isConnected) return;
        message.textContent = error.message;
        retry.hidden = false;
      } finally {
        if (current === sequence) pendingQuery = null;
      }
    }
    search.addEventListener("input", () => {
      ++sequence;
      clearTimeout(timer);
      loadedQuery = pendingQuery = null;
      retry.hidden = true;
      message.textContent = "";
      resetClients();
      timer = setTimeout(() => void load(), 250);
    });
    search.addEventListener("focus", () => void load());
    client.addEventListener("focus", () => void load());
    client.addEventListener("change", () => {
      resetOrders();
      for (const entry of clients.get(client.value)?.orders || []) {
        const date = entry.starts_at ? displayDateTime(entry.starts_at) : displayDate(entry.created_at);
        const status = statusLabels.consultation[entry.status] || statusLabels.request[entry.status] || "Неизвестный статус";
        order.append(new Option((entry.service_name || "Услуга") + " · " + date + " · " + status, entry.id));
      }
    });
    return { client, order };
  }

  function money(cents, currency = "RUB") {
    return new Intl.NumberFormat("ru-RU", { style: "currency", currency, minimumFractionDigits: 0, maximumFractionDigits: 2 }).format((cents || 0) / 100);
  }

  function recordMoney(record) {
    return record.price_set === false ? "" : money(record.amount_cents, record.currency);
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
    const stopLoading = options.silent ? null : window.DNALoader?.begin({ surface: "admin", size: method === "GET" ? "medium" : "compact", label: "Загрузка" });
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

  function setView(view, load = true) {
    if (!titles[view]) return;
    for (const section of all("[data-view]")) section.hidden = section.dataset.view !== view;
    for (const button of all(".admin-navigation button")) {
      button.classList.toggle("is-active", button.dataset.consoleView === view || button.dataset.viewLink === view);
    }
    one("[data-page-title]").textContent = titles[view];
    one("[data-sidebar]").classList.remove("is-open");
    one("[data-sidebar-toggle]").setAttribute("aria-expanded", "false");
    if (load) void loadView(view);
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

  window.AdminConsole = {
    mountMove(target, id, onSaved) {
      const form = make("form", "admin-console-form");
      const label = make("label", "", "Новое время");
      const select = make("select");
      select.required = true;
      select.disabled = true;
      label.append(select);
      const error = make("p", "admin-form-error");
      const save = make("button", "admin-button admin-button--primary", "Сохранить перенос");
      save.type = "submit";
      save.disabled = true;
      form.append(label, error, save);
      target.append(form);
      void Promise.all([getAvailableSlots(), api("/consultations/" + encodeURIComponent(id))]).then(([slots, consultation]) => {
        const matching = slots.filter(slot => slot.duration_minutes === (consultation.consultation_minutes || 60));
        selectSlots(select, matching); save.disabled = !matching.length;
      })
        .catch(reason => { error.textContent = reason.message; });
      form.addEventListener("submit", async event => {
        event.preventDefault();
        if (!select.value || save.disabled) return;
        save.disabled = true;
        try {
          await api("/consultations/" + encodeURIComponent(id) + "/move", {
            method: "POST", body: { slot_id: Number(select.value) }
          });
          availableSlotsCache = null;
          await onSaved();
        } catch (reason) { error.textContent = reason.message; save.disabled = false; }
      });
    },
    async refreshCurrent() {
      if (!one('[data-view="consultations"]').hidden) await loadConsultations();
      if (!one('[data-view="clients"]').hidden) {
        const selected = openClientId;
        await loadClients();
        if (selected) await openClient(selected);
      }
    },
    async openClient(id) {
      setView("clients", false);
      await loadClients();
      await openClient(id);
    }
  };

  async function openClient(id) {
    const detail = one("[data-client-detail]");
    const detailSequence = ++clientDetailSequence;
    openClientId = id;
    detail.hidden = true;
    try {
      const data = await api("/clients/" + encodeURIComponent(id));
      if (detailSequence !== clientDetailSequence) return;
      detail.hidden = false;
      detail.replaceChildren(make("h3", "", "Карточка клиента · " + ([data.client.first_name, data.client.last_name].filter(Boolean).join(" ") || "Без имени")));
      if (data.client.username) detail.append(make("p", "", "@" + data.client.username));
      detail.append(make("h3", "", "Заказы"));
      detail.append(table(["Услуга", "Стоимость", "Заявка", "Оказание"], (data.orders || []).map(order => [
        order.service_name || "Услуга", recordMoney(order), statusLabel(order.request_status, "request"), statusLabel(order.service_status, "service")
      ])));
      detail.append(make("h3", "", "Права доступа"));
      detail.append(table(["Тип", "Статус", "Начало", "Окончание"], (data.grants || []).map(grant => [
        ({ cabinet: "Кабинет", consultation: "Консультация", accompaniment: "Сопровождение" })[grant.type] || "Доступ", statusLabel(grant.status, "grant"), displayDateTime(grant.starts_at), displayDateTime(grant.ends_at)
      ])));
      detail.append(make("h3", "", "Записи"));
      detail.append(table(["Статус", "Начало", "Имя"], (data.consultations || []).map(consultation => [
        statusLabel(consultation.status, "consultation"), displayDateTime(consultation.starts_at), patientLink(consultation.id, consultation.patient_name)
      ])));
      detail.append(make("h3", "", "Сопровождение"));
      detail.append(table(["Статус", "Начало", "Окончание"], (data.programs || []).map(program => [
        statusLabel(program.status, "program"), displayDate(program.starts_on), displayDate(program.ends_on)
      ])));
      detail.append(make("h3", "", "Задачи"));
      detail.append(table(["Задача", "Статус", "Срок"], (data.tasks || []).map(task => [
        task.title, statusLabel(task.status, "task"), displayDateTime(task.due_at)
      ])));
      if (data.has_habit_access) window.AdminHabits.attachClient(detail, id);
    } catch (error) {
      if (detailSequence === clientDetailSequence) { errorBox(detail, error); detail.hidden = false; }
    }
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
      const rows = (result.clients || []).map(client => {
        const name = make("button", "admin-patient-link", [client.first_name, client.last_name].filter(Boolean).join(" ") || "Без имени");
        name.type = "button";
        name.addEventListener("click", () => void openClient(client.id));
        return [name, client.username ? "@" + client.username : "—", action("Открыть", () => void openClient(client.id))];
      });
      target.replaceChildren(table(["Клиент", "Telegram", ""], rows));
      openClientId = null;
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
      for (const service of services.filter(item => item.published)) {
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
        if ((order.service_type || service?.type) === "consultation" && !["scheduled", "moved", "done", "canceled", "no_show"].includes(order.service_status) && !["rejected", "canceled"].includes(order.request_status)) {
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
          void getAvailableSlots().then(slots => selectSlots(slotSelect,
            slots.filter(slot => slot.duration_minutes === (order.consultation_minutes || 60)))).catch(error => {
            slotSelect.replaceChildren(make("option", "", error.message));
          });
        }
        rows.push([
          (() => {
            const name = make("button", "admin-patient-link", order.client_name || "Клиент");
            name.type = "button";
            name.addEventListener("click", () => void window.AdminConsole.openClient(order.client_id));
            return name;
          })(),
          order.client_username ? "@" + order.client_username : "—",
          order.service_name || service?.title || "Услуга недоступна",
          displayDateTime(order.created_at),
          recordMoney(order),
          statusLabel(order.request_status, "request"),
          statusLabel(order.service_status, "service"),
          actions
        ]);
      }
      target.replaceChildren(table(["Клиент", "Telegram", "Услуга", "Создана", "Стоимость", "Заявка", "Оказание", "Действия"], rows));
    } catch (error) { errorBox(target, error); }
  }

  async function loadConsultations() {
    const form = one("[data-consultation-search]");
    const data = new FormData(form);
    const params = new URLSearchParams();
    if (data.get("start")) params.set("start", data.get("start"));
    if (data.get("end")) params.set("end", data.get("end"));
    if (data.get("q")) params.set("q", data.get("q"));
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
          selectSlots(select, slots.filter(slot => slot.duration_minutes === (item.consultation_minutes || 60)));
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
        const name = patientLink(item.id, item.patient_name || item.client_name);
        return [name, displayDateTime(item.starts_at), statusLabel(item.status, "consultation"), actions];
      });
      target.replaceChildren(table(["Клиент", "Время", "Статус", "Действия"], rows));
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
        return [item.client_name || "Клиент",
          item.request_type === "reschedule" ? "Перенос" : "Отмена", displayDateTime(item.created_at), reject];
      });
      target.replaceChildren(rows.length ? table(["Клиент", "Запрос", "Создан", "Действия"], rows) : make("p", "admin-form-hint", "Новых запросов нет."));
    } catch (error) { errorBox(target, error); }
  }

  function rublesValue(cents) {
    if (cents === null || cents === undefined) return "";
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

  function serviceAttachmentField(form, existing = {}) {
    let attachment = existing.attachment_id || null;
    let filename = existing.attachment_filename || "";
    let selected = null, uploaded = null;
    const input = formField(form, "Прикрепить файл", "service_attachment", "file", null, { wide: true });
    input.accept = ".pdf,.docx,.xlsx,.txt,.zip,.jpg,.jpeg,.png";
    const status = make("span", "admin-form-hint");
    status.setAttribute("aria-live", "polite");
    const remove = action("Удалить файл", () => {
      attachment = null; filename = ""; selected = uploaded = null; input.value = "";
      input.setCustomValidity(""); refresh();
    });
    form.append(status, remove);
    function refresh() {
      status.textContent = selected ? selected.name : filename;
      status.hidden = !status.textContent;
      remove.hidden = !attachment && !selected;
    }
    input.addEventListener("change", () => {
      selected = input.files?.[0] || null; uploaded = null;
      const valid = !selected || (/\.(pdf|docx|xlsx|txt|zip|jpe?g|png)$/i.test(selected.name)
        && selected.size > 0 && selected.size <= 15 * 1024 * 1024);
      input.setCustomValidity(valid ? "" : "Выберите файл разрешённого формата размером до 15 МБ.");
      refresh();
      if (!valid) input.reportValidity();
    });
    refresh();
    return {
      async resolve() {
        if (selected && !uploaded) {
          uploaded = await api("/service-attachments", { method: "POST", body: selected,
            headers: { "Content-Type": "application/octet-stream", "X-File-Name": encodeURIComponent(selected.name) } });
        }
        return uploaded?.id || attachment;
      },
      lock(locked) { input.disabled = locked; remove.disabled = locked; },
      commit(id) {
        attachment = id; filename = uploaded?.filename || (id ? filename : "");
        selected = uploaded = null; input.value = ""; refresh();
        return filename;
      }
    };
  }

  async function loadServices() {
    const target = one("[data-service-list]");
    try {
      const services = await ensureServices();
      target.replaceChildren();
      const serviceForms = new Map();
      function reorderServiceForms() {
        [...services].sort((a, b) => a.sort_order - b.sort_order || a.id - b.id)
          .forEach(item => target.append(serviceForms.get(item.id)));
      }
      const create = make("form", "admin-console-card admin-console-form admin-service-card");
      create.hidden = true;
      create.append(make("h3", "", "Новая услуга"));
      formField(create, "Название", "title", "text", "", { wide: true, required: true, maxlength: 160 });
      const newSortOrder = formField(create, "Порядок отображения", "sort_order", "number", "", { min: 1, max: 2147483647, step: 1 });
      newSortOrder.placeholder = "Автоматически";
      formField(create, "Описание", "description", "textarea", "", { wide: true, maxlength: 10000, rows: 4 });
      const newPrice = formField(create, "Стоимость, ₽", "price_rubles", "text", "", { maxlength: 12 });
      newPrice.inputMode = "decimal";
      newPrice.addEventListener("input", () => newPrice.setCustomValidity(""));
      const type = formField(create, "Тип услуги", "service_type", "select", "consultation", {
        choices: [["consultation", "Консультация"], ["accompaniment", "Персональное сопровождение"]]
      });
      const minutes = formField(create, "Продолжительность, минут", "consultation_minutes", "number", 60, { min: 15, max: 240, step: 1, required: true });
      const days = formField(create, "Продолжительность, дней", "duration_days", "number", 30, { min: 1, max: 365, step: 1, required: true });
      const capacity = formField(create, "Максимальное количество клиентов", "capacity", "number", "", { min: 1, max: 5000, step: 1 });
      capacity.placeholder = "Без ограничений";
      const published = checkField(create, "Услуга доступна для записи", "published", true);
      const managerRequest = checkField(create, "Отправлять заявку менеджеру", "manager_request_enabled", false);
      const newAttachment = serviceAttachmentField(create);
      function updateType() {
        const consultation = type.value === "consultation";
        minutes.parentElement.hidden = !consultation; minutes.disabled = !consultation;
        days.parentElement.hidden = consultation; days.disabled = consultation;
        capacity.parentElement.hidden = consultation; capacity.disabled = consultation;
      }
      type.addEventListener("change", updateType); updateType();
      const saveNew = submitButton(create, "Сохранить");
      create.addEventListener("submit", async event => {
        event.preventDefault();
        if (saveNew.disabled) return;
        const cents = newPrice.value.trim() ? rublesToCents(newPrice.value) : null;
        if (newPrice.value.trim() && cents === null) { newPrice.setCustomValidity("Укажите стоимость с точностью до двух знаков."); newPrice.reportValidity(); return; }
        const data = new FormData(create);
        const payload = { title: data.get("title"), description: data.get("description"), price_cents: cents,
          sort_order: newSortOrder.value ? Number(newSortOrder.value) : null,
          service_type: type.value, published: published.checked, manager_request_enabled: managerRequest.checked,
          ...(type.value === "consultation" ? { consultation_minutes: Number(minutes.value) }
            : { duration_days: Number(days.value), capacity: capacity.value ? Number(capacity.value) : null }) };
        window.DNALoader?.setButton(saveNew, "Сохранить");
        newAttachment.lock(true);
        try {
          payload.attachment_id = await newAttachment.resolve();
          await api("/services", { method: "POST", body: payload });
          servicesCache = null; notify("Изменения сохранены"); await loadServices();
        } catch (error) { notify(error.message, true); }
        finally { newAttachment.lock(false); window.DNALoader?.restoreButton(saveNew); }
      });
      const add = action("Добавить услугу", () => { create.hidden = !create.hidden; if (!create.hidden) create.querySelector("input").focus(); }, false);
      target.append(add, create);
      for (const item of services) {
        const form = make("form", "admin-console-card admin-console-form admin-service-card");
        form.append(make("h3", "", item.title));
        formField(form, "Название", "title", "text", item.title, { wide: true, required: true, maxlength: 160 });
        formField(form, "Порядок отображения", "sort_order", "number", item.sort_order, { min: 1, max: 2147483647, step: 1, required: true });
        formField(form, "Описание", "description", "textarea", item.description, { wide: true, maxlength: 10000, rows: 4 });
        const price = formField(form, "Стоимость, ₽", "price_rubles", "text", rublesValue(item.price_cents), { maxlength: 12 });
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
        const managerRequest = checkField(form, "Отправлять заявку менеджеру", "manager_request_enabled", item.manager_request_enabled === true);
        const attachment = serviceAttachmentField(form, item);
        const feedback = make("p", "admin-service-feedback");
        feedback.setAttribute("role", "status");
        feedback.hidden = true;
        const reload = make("button", "admin-button admin-button--quiet", "Загрузить актуальные условия");
        reload.type = "button";
        reload.hidden = true;
        form.append(feedback, reload);
        const save = submitButton(form, "Сохранить");
        form.append(action("Удалить услугу", async () => {
          if (!await window.AdminUI.confirmAction("Услуга исчезнет из списка доступных. Существующие записи и история сохранятся.",
            { title: "Удалить услугу?", accept: "Удалить", danger: true })) return;
          try {
            await api("/services/" + encodeURIComponent(item.id), { method: "DELETE" });
            servicesCache = null; notify("Услуга удалена"); await loadServices();
          } catch (error) { notify(error.message, true); }
        }));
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
          const cents = price.value.trim() ? rublesToCents(price.value) : null;
          if (price.value.trim() && cents === null) {
            price.setCustomValidity("Укажите стоимость от 0 до 1 000 000 ₽, не более двух знаков после запятой.");
            price.reportValidity();
            return;
          }
          const data = new FormData(form);
          const optionalNumber = name => data.get(name) ? Number(data.get(name)) : null;
          const payload = {
            title: data.get("title"),
            sort_order: Number(data.get("sort_order")),
            description: data.get("description"),
            price_cents: cents,
            terms_version: item.terms_version,
            ...(item.type === "accompaniment" ? { duration_days: optionalNumber("duration_days"), capacity: optionalNumber("capacity") } : {}),
            ...(item.type === "consultation" ? { consultation_minutes: optionalNumber("consultation_minutes") } : {}),
            published: publish.checked,
            manager_request_enabled: managerRequest.checked
          };
          saving = true;
          feedback.hidden = true;
          window.DNALoader?.setButton(save, "Сохранить");
          attachment.lock(true);
          try {
            payload.attachment_id = await attachment.resolve();
            const result = await api("/services/" + encodeURIComponent(item.id), { method: "PUT", body: payload });
            const previousOrder = item.sort_order;
            Object.assign(item, payload, { version: result.version, title: result.title,
              attachment_filename: attachment.commit(payload.attachment_id) });
            if (previousOrder !== item.sort_order) reorderServiceForms();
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
            attachment.lock(false);
            window.DNALoader?.restoreButton(save);
            save.disabled = needsReload;
          }
        });
        serviceForms.set(item.id, form);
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

  let programTab = "active";
  let programRequest = 0;
  let programDialogSubmit = null;
  let programDialogBusy = false;

  const paymentLabel = value => value === "paid" ? "Оплачено" : value === "unpaid" ? "Не оплачено" : "Не указано";

  async function loadPrograms() {
    const target = one("[data-program-list]");
    const form = one("[data-program-filters]");
    const filters = new FormData(form);
    const params = new URLSearchParams({ status: programTab });
    if (filters.get("q")) params.set("q", String(filters.get("q")).trim());
    if (filters.get("payment_status")) params.set("payment_status", filters.get("payment_status"));
    if (filters.get("ending_soon")) params.set("ending_soon", "true");
    const requestId = ++programRequest;
    try {
      const result = await api("/programs?" + params);
      if (requestId !== programRequest) return;
      const counts = result.counts || {};
      one("[data-program-counts]").replaceChildren(...[
        ["Активные", counts.active], ["Новые", counts.new], ["Не оплачено", counts.unpaid], ["Скоро заканчиваются", counts.ending_soon]
      ].map(([label, count]) => make("span", "", label + ": " + (count ?? 0))));
      target.replaceChildren();
      if (!result.programs?.length) {
        target.append(make("p", "admin-empty", "Сопровождений в этом разделе пока нет."));
        return;
      }
      for (const program of result.programs) target.append(programCard(program));
    } catch (error) { if (requestId === programRequest) errorBox(target, error); }
  }

  function programCard(program) {
    const lifecycle = program.lifecycle_status || program.status;
    const card = make("article", "admin-console-card admin-program-card");
    const heading = make("div", "admin-program-card__heading");
    const name = make("button", "admin-patient-link", program.client_name || "Без имени");
    name.type = "button";
    name.addEventListener("click", () => void window.AdminConsole.openClient(program.client_id));
    const identity = make("div");
    identity.append(name);
    if (program.username) identity.append(make("p", "admin-form-hint", "@" + program.username));
    heading.append(identity, make("span", "admin-program-badge", statusLabel(program.effective_status || program.status, "program")));
    card.append(heading);
    const details = make("dl", "admin-program-details");
    for (const [label, value] of [
      ["Плановый период", program.starts_on ? displayDate(program.starts_on) + " — " + displayDate(program.ends_on) : "Не начат"],
      ["Оплачено до", program.paid_ends_on ? displayDate(program.paid_ends_on) : "—"],
      ["Плановая длительность", program.duration_days + " дн."],
      ["Оплаченных дней осталось", program.remaining_days == null ? "—" : program.remaining_days + " дн."],
      ...(program.price_set === false ? [] : [["Стоимость", recordMoney(program)]]),
      ["Оплата текущего периода", program.payment_status === "paid" && !program.payment_confirmed_by_admin ? "Требует подтверждения" : paymentLabel(program.payment_status)],
      ["Следующий разбор", displayDateTime(program.next_review_at)]
    ]) {
      const row = make("div");
      const content = make("dd", label === "Оплата текущего периода" ? "admin-program-payment " + (program.payment_status === "paid" ? "is-paid" : "is-unpaid") : "", value);
      row.append(make("dt", "", label), content);
      details.append(row);
    }
    card.append(details);
    if (Number(program.upcoming_unpaid_periods) > 0) {
      card.append(make("p", "admin-program-payment is-unpaid", "Следующие неоплаченные периоды: " + program.upcoming_unpaid_periods));
    }
    const progress = make("progress");
    progress.max = 100;
    progress.value = Math.max(0, Math.min(100, Number(program.progress) || 0));
    progress.setAttribute("aria-label", "Прогресс периода");
    card.append(progress, make("p", "admin-form-hint", "Прогресс: " + Math.round(progress.value) + "%"));
    const controls = make("div", "admin-console-row-actions");
    const more = make("details", "admin-program-more");
    more.append(make("summary", "", "Другие действия"));
    const secondary = make("div", "admin-console-row-actions");
    more.append(secondary);
    if (lifecycle === "awaiting_start") controls.append(action(program.starts_on ? "Изменить период" : "Назначить период", () => openProgramForm(program, "start"), false));
    if (["active", "paused", "completed"].includes(lifecycle)) {
      controls.append(action("Продлить ведение", () => openProgramForm(program, "extend")));
    }
    if (program.current_period_id && ["paid", "unpaid"].includes(program.payment_status)) {
      const next = program.payment_status === "paid" ? "unpaid" : "paid";
      const label = next === "paid" ? "Отметить оплату" : "Отметить как неоплаченное";
      secondary.append(action(label, async () => {
        if (!await window.AdminUI.confirmAction("Изменить статус оплаты текущего периода?", { accept: "Изменить" })) return;
        try {
          await api("/programs/" + encodeURIComponent(program.id) + "/periods/" + encodeURIComponent(program.current_period_id) + "/payment", {
            method: "PATCH", body: { payment_status: next }
          });
          notify("Статус оплаты изменён.");
          await loadPrograms();
        } catch (error) { notify(error.message, true); }
      }));
    }
    const url = program.dialog_url;
    if (url && /^(https:\/\/t\.me\/[A-Za-z0-9_]{1,32}|tg:\/\/user\?id=\d+)$/.test(url)) {
      const chat = make("a", "admin-button admin-button--quiet", "Открыть диалог");
      chat.href = url;
      chat.target = "_blank";
      chat.rel = "noopener noreferrer";
      secondary.append(chat);
    }
    if (lifecycle === "active") secondary.append(action("Поставить на паузу", () => void programAction(program, "pause", "Приостановить сопровождение?")));
    if (lifecycle === "paused") secondary.append(action("Возобновить", () => void programAction(program, "resume", "Возобновить сопровождение?")));
    if (["active", "paused", "awaiting_start"].includes(lifecycle)) {
      secondary.append(action("Завершить", () => void programAction(program, "finish", "Завершить сопровождение?")));
    }
    const tasks = make("div", "admin-console-detail");
    const checkins = make("div", "admin-console-detail");
    secondary.append(action("История периодов", () => void showProgramPeriods(program)));
    secondary.append(action("Задачи", () => void showProgramTasks(program.id, tasks)));
    secondary.append(action("Чек-ины", () => void showProgramCheckins(program.id, checkins)));
    card.append(controls);
    card.append(more);
    if (["active", "paused"].includes(lifecycle)) {
      const review = make("input");
      review.type = "datetime-local";
      review.value = program.next_review_at ? dateTimeInput(program.next_review_at) : "";
      review.setAttribute("aria-label", "Следующий разбор, " + timezoneLabel(timezone));
      const reviewRow = make("div", "admin-console-row-actions");
      reviewRow.append(review, action("Отметить разбор", async () => {
        try {
          await api("/programs/" + encodeURIComponent(program.id) + "/review", {
            method: "PATCH", body: { next_review_at: review.value ? dateTimeToISO(review.value) : null }
          });
          await loadPrograms();
        } catch (error) { notify(error.message, true); }
      }));
      card.append(reviewRow);
    }
    card.append(tasks, checkins);
    return card;
  }

  async function programAction(program, operation, question) {
    if (!await window.AdminUI.confirmAction(question, { accept: "Подтвердить" })) return;
    try {
      await api("/programs/" + encodeURIComponent(program.id) + "/" + operation, { method: "POST" });
      await loadPrograms();
    } catch (error) { notify(error.message, true); }
  }

  function openProgramForm(program, mode) {
    const dialog = one("[data-program-dialog]");
    const body = one("[data-program-body]");
    const form = one("[data-program-form]");
    const submit = one("[data-program-submit]");
    const startMode = mode === "start";
    one("[data-program-title]").textContent = startMode ? "Запустить сопровождение" : "Продлить сопровождение";
    submit.hidden = false;
    submit.textContent = startMode ? "Запустить" : "Продлить";
    body.replaceChildren();
    body.classList.add("admin-program-form");
    body.append(make("p", "", program.client_name || "Без имени"));
    function dateField(label, initial, minimum) {
      let value = initial;
      const row = make("div", "admin-program-date-field");
      const trigger = action(window.AdminUI.dateLabel(value), () => {
        window.AdminUI.openCalendar({ selected: value ? [value] : [], initial: value || minimum(), min: minimum(), onChange: dates => {
          value = dates[0] || "";
          trigger.textContent = window.AdminUI.dateLabel(value);
          form.dispatchEvent(new Event("input", { bubbles: true }));
        } });
      });
      row.append(make("span", "", label), trigger);
      body.append(row);
      return { get value() { return value; } };
    }
    const clinicToday = () => program.clinic_today || localDate();
    const start = startMode ? dateField("Дата начала", program.starts_on || clinicToday(), clinicToday) : null;
    const presets = formField(body, "Срок", "period_choice", "select", "custom", { choices: [
      ["7", "7 дней"], ["14", "14 дней"], ["30", "30 дней"], ["60", "60 дней"], ["90", "90 дней"],
      ["custom", "Произвольный срок"], ["date", "Дата окончания"]
    ] });
    const duration = formField(body, "Продолжительность, дней", "duration_days", "number", program.service_duration_days || 30, { required: true, min: 1, step: 1 });
    const firstDay = () => startMode ? start.value : ["completed", "terminated"].includes(program.status) ? clinicToday() : shiftDate(program.ends_on, 1);
    const end = dateField("Дата окончания", shiftDate(firstDay(), (Number(duration.value) || 1) - 1), firstDay);
    const amount = formField(body, "Стоимость, ₽", "amount", "text", program.price_set === false ? "" : rublesValue(program.amount_cents));
    amount.inputMode = "decimal";
    const payment = formField(body, "Оплата", "payment_status", "select", startMode ? (program.payment_status || "unpaid") : "unpaid", {
      choices: [["unpaid", "Не оплачено"], ["paid", "Оплачено"]]
    });
    const preview = make("p", "admin-form-hint");
    const error = make("p", "admin-form-error");
    error.setAttribute("role", "alert");
    body.append(preview, error);
    let amountEdited = false;
    amount.addEventListener("input", () => { amountEdited = true; });
    function period() {
      const from = firstDay();
      const days = presets.value === "date" ? Math.round((Date.parse(end.value) - Date.parse(from)) / 86400000) + 1 : Number(duration.value);
      if (!from || !Number.isInteger(days) || days < 1 || days > 3650) return null;
      return { from, to: shiftDate(from, days - 1), days };
    }
    function update() {
      if (/^\d+$/.test(presets.value)) duration.value = presets.value;
      duration.closest("label").hidden = presets.value !== "custom";
      duration.disabled = presets.value !== "custom";
      endRow.hidden = presets.value !== "date";
      const dates = period();
      const baseCents = Object.prototype.hasOwnProperty.call(program, "service_price_cents")
        ? program.service_price_cents : (program.price_set === false ? null : program.amount_cents);
      const basePrice = baseCents === null || baseCents === undefined ? null : Number(baseCents);
      const baseDays = Number(program.service_duration_days ?? 30);
      if (!startMode && !amountEdited && dates && baseDays > 0) {
        amount.value = basePrice !== null && Number.isFinite(basePrice)
          ? rublesValue(Math.round(basePrice * dates.days / baseDays)) : "";
      }
      preview.textContent = dates ? (startMode ? "Период: " : "Прежнее окончание: " + displayDate(program.ends_on) + ". Новое окончание: ") + (startMode ? displayDate(dates.from) + " — " : "") + displayDate(dates.to) : "Укажите корректный период.";
      submit.disabled = programDialogBusy || !dates || (Boolean(amount.value.trim()) && rublesToCents(amount.value) === null);
    }
    const endRow = body.querySelector(".admin-program-date-field:last-of-type");
    let key = "";
    let fingerprint = "";
    form.oninput = update;
    form.onchange = update;
    form.onsubmit = async event => {
      event.preventDefault();
      const dates = period();
      const cents = amount.value.trim() ? rublesToCents(amount.value) : null;
      if (programDialogBusy || !dates || (amount.value.trim() && cents === null)) return;
      const payload = { duration_days: dates.days, amount_cents: cents, payment_status: payment.value };
      if (startMode) payload.starts_on = start.value;
      if (!await window.AdminUI.confirmAction((startMode ? "Запустить" : "Продлить") + " период с " + displayDate(dates.from) + " по " + displayDate(dates.to) + (cents === null ? "" : " за " + money(cents)) + "?", { accept: "Подтвердить" })) return;
      if (programDialogBusy) return;
      const signature = JSON.stringify(payload);
      if (!key || fingerprint !== signature) {
        key = crypto.randomUUID ? crypto.randomUUID() : Array.from(crypto.getRandomValues(new Uint8Array(16)), byte => byte.toString(16).padStart(2, "0")).join("");
        fingerprint = signature;
      }
      programDialogBusy = true;
      update();
      error.textContent = "";
      try {
        await api("/programs/" + encodeURIComponent(program.id) + "/" + (startMode ? "start" : "extend"), {
          method: "POST", body: payload, headers: startMode ? {} : { "Idempotency-Key": key }
        });
        dialog.close();
        notify(startMode ? "Сопровождение запущено." : "Период продлён.");
        await loadPrograms();
      } catch (reason) { error.textContent = reason.message; }
      finally { programDialogBusy = false; update(); }
    };
    update();
    window.AdminUI.openDialog(dialog);
  }

  async function showProgramPeriods(program) {
    const dialog = one("[data-program-dialog]");
    const body = one("[data-program-body]");
    const form = one("[data-program-form]");
    one("[data-program-title]").textContent = "История периодов";
    one("[data-program-submit]").hidden = true;
    form.onsubmit = event => event.preventDefault();
    form.oninput = null;
    form.onchange = null;
    body.replaceChildren(make("p", "", "Загрузка…"));
    window.AdminUI.openDialog(dialog);
    try {
      const result = await api("/programs/" + encodeURIComponent(program.id) + "/periods");
      if (!dialog.open || one("[data-program-title]").textContent !== "История периодов") return;
      body.replaceChildren();
      if (!result.periods?.length) body.append(make("p", "admin-empty", "Периодов пока нет."));
      for (const item of result.periods || []) {
        const row = make("div", "admin-program-period");
        const needsConfirmation = item.payment_status === "paid" && !item.payment_confirmed_by_admin;
        row.append(make("strong", "", displayDate(item.starts_on) + " — " + displayDate(item.ends_on)),
          make("p", "", (item.price_set === false ? "" : recordMoney(item) + " · ") + (needsConfirmation ? "Требует подтверждения" : paymentLabel(item.payment_status))));
        if (item.payment_status === "paid" && item.paid_at) row.append(make("p", "admin-form-hint", "Оплачено: " + displayDateTime(item.paid_at)));
        if (item.status_changed_at) row.append(make("p", "admin-form-hint", "Статус изменён: " + displayDateTime(item.status_changed_at)));
        if (["paid", "unpaid"].includes(item.payment_status)) row.append(action(needsConfirmation ? "Подтвердить оплату" : item.payment_status === "paid" ? "Отметить как неоплаченное" : "Отметить оплату", async () => {
          if (!await window.AdminUI.confirmAction("Изменить статус оплаты периода?", { accept: "Изменить" })) return;
          try {
            await api("/programs/" + encodeURIComponent(program.id) + "/periods/" + encodeURIComponent(item.id) + "/payment", {
              method: "PATCH", body: { payment_status: item.payment_status === "paid" && !needsConfirmation ? "unpaid" : "paid" }
            });
            dialog.close();
            await loadPrograms();
            await showProgramPeriods(program);
          } catch (error) { notify(error.message, true); }
        }));
        body.append(row);
      }
    } catch (error) { if (dialog.open) errorBox(body, error); }
  }

  async function loadMaterials() {
    const target = one("[data-material-list]");
    const form = one("[data-material-create]");
    form.replaceChildren();
    form.append(make("h3", "", "Добавить материал"));
    formField(form, "Название", "title", "text", "", { required: true, maxlength: 200 });
    const createType = formField(form, "Тип", "resource_type", "select", "text", { choices: [["text", "Текст"], ["link", "Ссылка"], ["pdf", "PDF"]] });
    const createContent = formField(form, "Текст или ссылка", "content", "textarea", "", { wide: true, maxlength: 30000 });
    materialPreview(form, createType, createContent);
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
        card.append(make("h3", "", item.title));
        formField(card, "Название", "title", "text", item.title, { required: true, maxlength: 200 });
        const type = formField(card, "Тип", "resource_type", "select", item.type, { choices: [["text", "Текст"], ["link", "Ссылка"], ["pdf", "PDF"]] });
        const content = formField(card, "Текст или ссылка", "content", "textarea", item.content, { wide: true, maxlength: 30000 });
        materialPreview(card, type, content);
        const publishedField = checkField(card, "Опубликован", "published", item.published);
        formField(card, "Заменить PDF", "file", "file", "", { wide: true });
        const { client: clientId, order } = materialRecipientPicker(card);
        if (item.unscoped_client_ids?.length) {
          card.append(make("p", "admin-form-hint", "Есть выдачи без заявки. Для восстановления доступа выберите клиента и его заявку."));
        }
        const controls = make("div", "admin-console-row-actions");
        submitButton(card, "Сохранить материал");
        controls.append(action("Выдать клиенту", async () => {
          if (!clientId.value || !order.value) { notify("Выберите заявку клиента.", true); return; }
          try {
            await api("/materials/" + encodeURIComponent(item.id) + "/assign/" + encodeURIComponent(clientId.value) + "?order_id=" + encodeURIComponent(order.value), { method: "POST" });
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

  function materialPreview(form, type, content) {
    const details = make("details", "admin-material-preview admin-console-wide");
    details.append(make("summary", "", "Предварительный просмотр"));
    const preview = make("div", "admin-material-preview__text");
    details.append(preview); form.append(details);
    function update() {
      details.hidden = type.value !== "text";
      preview.textContent = content.value || "Текст пока не добавлен.";
    }
    type.addEventListener("change", update); content.addEventListener("input", update); update();
  }

  async function loadSettings() {
    const form = one("[data-settings-form]");
    const documents = one("[data-document-list]");
    const documentForm = one("[data-document-create]");
    try {
      const result = await api("/settings");
      form.replaceChildren();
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
              clinic_timezone: "Europe/Moscow",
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
        ["Заявки", result.requests || 0], ["Консультации", result.consultations || 0],
        ["Активные периоды", result.active_programs || 0],
        ["Завершённые периоды", result.completed_programs || 0], ["Продления", result.renewals || 0]
      ];
      const exportLink = make("a", "admin-button admin-button--quiet", "Скачать CSV заказов");
      exportLink.href = API + "/orders/export.csv?" + params;
      target.replaceChildren(table(["Показатель", "Значение"], tableRows), exportLink
      );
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
      settings: loadSettings,
      analytics: loadAnalytics
    };
    if (loaders[view]) await loaders[view]();
  }

  one("[data-client-search]").addEventListener("submit", event => { event.preventDefault(); void loadClients(); });
  for (const tab of all("[data-program-tab]")) {
    tab.addEventListener("click", () => {
      programTab = tab.dataset.programTab;
      for (const item of all("[data-program-tab]")) item.setAttribute("aria-pressed", String(item === tab));
      void loadPrograms();
    });
  }
  one("[data-program-filters]").addEventListener("submit", event => { event.preventDefault(); void loadPrograms(); });
  for (const close of all("[data-program-close]")) close.addEventListener("click", () => {
    if (!programDialogBusy) one("[data-program-dialog]").close();
  });
  one("[data-program-dialog]").addEventListener("cancel", event => { if (programDialogBusy) event.preventDefault(); });
  one("[data-order-search]").addEventListener("submit", event => { event.preventDefault(); void loadOrders(); });
  one("[data-consultation-search]").addEventListener("submit", event => { event.preventDefault(); void loadConsultations(); });
  one("[data-financials-form]").addEventListener("submit", event => { event.preventDefault(); void loadAnalytics(); });
  clientPicker(one("[data-order-client-picker]"));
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
      if (!await window.AdminReady) return;
      const me = await api("/auth/me");
      csrf = me.csrf_token || "";
      const settings = await api("/settings");
      timezone = "Europe/Moscow";
      if (!csrf) {
        const token = await api("/auth/csrf");
        csrf = token.csrf_token || token.token || "";
      }
      const clientId = new URLSearchParams(window.location.search).get("client");
      if (clientId && /^[1-9]\d{0,18}$/.test(clientId)) await window.AdminConsole.openClient(clientId);
    } catch (_error) {
      return;
    }
  }

  window.AdminHabits.init({ api });
  void initializeConsole();
})();
