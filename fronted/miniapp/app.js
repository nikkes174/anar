import { createLiquidNav } from "./nav-glass.js";
import { revealScreen } from "./screen-reveal.js";

(() => {
  const root = document.getElementById("miniapp-root");
  const telegram = window.Telegram && window.Telegram.WebApp;
  let monthRequest = 0;
  let slotRequest = 0;
  let renderedMonth = "";
  let cabinetLoad = 0;
  let cabinetDisplayedTab = null;
  let cabinetPendingTab = null;
  let cabinetFailedTab = null;
  let accessRefresh = null;
  let activityPending = false;
  let activityStarted = false;
  let activityGeneration = 0;
  let lastActivityPing = 0;
  let cabinetNav = null;
  let cabinetNavController = null;
  let cabinetNavPaid = null;
  let cabinetNavHabits = null;
  const state = {
    page: "services",
    tab: "home",
    cabinetMore: false,
    client: null,
    isAdmin: false,
    access: { cabinet: false, accompaniment: false, habits: false },
    contacts: {},
    services: [],
    serviceTypeFilter: null,
    expandedServiceId: null,
    service: null,
    month: new Intl.DateTimeFormat("sv-SE", { timeZone: "Europe/Moscow" }).format(new Date()).slice(0, 7),
    availableDays: new Map(),
    monthLoading: false,
    monthLoaded: false,
    selectedDate: "",
    slots: [],
    slotsLoading: false,
    selectedSlot: null,
    timezone: "Europe/Moscow",
    orderKey: "",
    orderFingerprint: "",
    orderId: "",
    order: null,
    intakeDraft: null,
    notice: null,
    cabinetData: Object.create(null),
    busy: false
  };
  const requestStatusLabels = {
    new: "Новая", review: "На согласовании", accepted: "Принята",
    rejected: "Отклонена", canceled: "Отменена"
  };
  const consultationStatusLabels = {
    scheduled: "Запланирована",
    moved: "Перенесена",
    time_review: "Время согласуется",
    awaiting_booking: "Нужно выбрать время",
    done: "Завершена",
    completed: "Завершена",
    no_show: "Не состоялась",
    canceled: "Отменена",
    cancelled: "Отменена",
    confirmed: "Подтверждена"
  };
  const programStatusLabels = {
    awaiting_start: "Ожидает начала",
    active: "Активно",
    paused: "На паузе",
    completed: "Завершено",
    terminated: "Прекращено"
  };
  const taskStatusLabels = {
    pending: "Ожидает выполнения",
    done: "Выполнено",
    not_done: "Не выполнено",
    skipped: "Пропущено",
    canceled: "Отменено",
    cancelled: "Отменено"
  };

  function node(tag, options = {}, children = []) {
    const item = document.createElement(tag);
    if (options.className) item.className = options.className;
    if (options.text !== undefined) item.textContent = String(options.text);
    if (options.id) item.id = options.id;
    if (options.type) item.type = options.type;
    if (options.disabled !== undefined) item.disabled = options.disabled;
    if (options.href) item.href = options.href;
    if (options.target) item.target = options.target;
    if (options.rel) item.rel = options.rel;
    if (options.name) item.name = options.name;
    if (options.value !== undefined) item.value = options.value;
    if (options.checked !== undefined) item.checked = options.checked;
    if (options.attrs) {
      for (const [key, value] of Object.entries(options.attrs)) {
        if (value !== undefined && value !== null) item.setAttribute(key, String(value));
      }
    }
    if (options.onClick) item.addEventListener("click", options.onClick);
    if (options.onChange) item.addEventListener("change", options.onChange);
    if (options.onSubmit) item.addEventListener("submit", options.onSubmit);
    if (options.onInput) item.addEventListener("input", options.onInput);
    for (const child of children) if (child) item.append(child);
    return item;
  }

  function button(label, onClick, quiet = false, disabled = false) {
    return node("button", {
      className: "miniapp-button" + (quiet ? " miniapp-button--quiet" : ""),
      type: "button",
      text: label,
      disabled,
      onClick
    });
  }

  function formatMoney(cents, currency = "RUB") {
    return new Intl.NumberFormat("ru-RU", {
      style: "currency", currency, minimumFractionDigits: 0, maximumFractionDigits: 2
    }).format(cents / 100);
  }

  function formatDate(value, options = {}) {
    if (!value) return "Дата уточняется";
    const dateOnly = /^\d{4}-\d{2}-\d{2}$/.test(value);
    const date = new Date(dateOnly ? value + "T12:00:00Z" : value);
    if (Number.isNaN(date.getTime())) return "Дата уточняется";
    return new Intl.DateTimeFormat("ru-RU", {
      day: "numeric", month: "long", year: "numeric", timeZone: dateOnly ? "UTC" : state.timezone, ...options
    }).format(date);
  }

  function formatDateTime(value) {
    if (!value) return "Время уточняется";
    const date = new Date(value);
    if (Number.isNaN(date.getTime())) return "Время уточняется";
    return new Intl.DateTimeFormat("ru-RU", {
      weekday: "long", day: "numeric", month: "long", hour: "2-digit", minute: "2-digit",
      timeZone: state.timezone
    }).format(date);
  }

  function statusText(value, labels) {
    return labels[value] || "Статус уточняется";
  }

  const timezoneLabel = value => value === "Europe/Moscow" ? "Московское время" : value;
  const timezoneValue = value => value === "Московское время" ? "Europe/Moscow" : value;

  function displayTimezone(value) {
    if (value === "Europe/Moscow") return timezoneLabel(value);
    try {
      return new Intl.DateTimeFormat("ru-RU", { timeZone: value, timeZoneName: "longGeneric" })
        .formatToParts(new Date()).find(part => part.type === "timeZoneName")?.value || value;
    } catch (_) { return value; }
  }

  function showNotice(message, kind = "info") {
    state.notice = { message, kind };
    render();
  }

  async function request(path, options = {}) {
    const method = options.method || "GET";
    const headers = new Headers(options.headers || {});
    let body = options.body;
    if (body && !(body instanceof Blob) && typeof body !== "string") {
      headers.set("Content-Type", "application/json");
      body = JSON.stringify(body);
    }
    const stopLoading = options.silent ? null : window.DNALoader?.begin({
      surface: "miniapp",
      size: method.toUpperCase() === "GET" ? "medium" : "compact",
      label: "Загрузка"
    });
    try {
      const { response, data } = await window.DNALoader.requestJSON(path, {
          method,
          credentials: "same-origin",
          cache: "no-store",
          headers,
          body
        });
      if (!response.ok) {
        const message = data && (data.detail || data.error) || "Не удалось выполнить запрос.";
        const error = new Error(typeof message === "string" ? message : "Не удалось выполнить запрос.");
        error.status = response.status;
        error.code = data && data.code;
        if (response.status === 403 && state.page === "cabinet" &&
            /^\/api\/miniapp\/(habits(?:[/?]|$)|cabinet\/(tasks|check-ins|progress)(?:[/?]|$))/.test(path)) {
          await refreshAccess();
        }
        throw error;
      }
      return data;
    } finally {
      stopLoading?.();
    }
  }

  async function refreshBootstrap() {
    const data = await request("/api/miniapp/bootstrap");
    state.client = data.client;
    state.isAdmin = data.is_admin === true;
    state.access = data.access || { cabinet: false, accompaniment: false };
    state.contacts = data.contacts || {};
  }

  function accompanimentCard(program) {
    const card = node("section", { className: "miniapp-card" }, [
      node("h2", { text: "Персональное сопровождение" }),
      node("p", { className: "miniapp-caption", text: "Функционал станет доступен после начала оплаченного периода сопровождения." })
    ]);
    if (program && ["active", "paused", "completed"].includes(program.status)) {
      card.append(node("div", { className: "miniapp-actions" }, [renewalButton(program)]));
    }
    return card;
  }

  function renewalButton(program) {
    return button("Продлить сопровождение", async event => {
      const control = event.currentTarget;
      if (control.disabled) return;
      control.disabled = true;
      try { await requestRenewal(program.id); }
      finally { control.disabled = false; }
    }, true);
  }

  async function requestRenewal(programId) {
    try {
      const result = await request("/api/miniapp/cabinet/programs/" + encodeURIComponent(programId) + "/renewal-request", { method: "POST" });
      showNotice(result.reused ? "Заявка на продление уже отправлена." : "Заявка на продление отправлена специалисту.", "success");
    } catch (error) { showNotice(error.message, "error"); }
  }

  // Only interaction with the consultation flow counts as activity. Never send form data.
  async function reportBookingActivity(started = false) {
    if (state.service?.type !== "consultation" || !["booking", "checkout"].includes(state.page)) return;
    const generation = activityGeneration;
    const now = Date.now();
    if (activityPending || (!started && now - lastActivityPing < 60000)) return;
    activityPending = true;
    lastActivityPing = now;
    try {
      await request("/api/miniapp/booking-activity", {
        method: "POST", silent: true, body: { state: started || !activityStarted ? "started" : "active", service_id: state.service.id }
      });
      if (generation === activityGeneration) activityStarted = true;
    } catch (_) {
      // Booking remains available if the optional follow-up cannot be scheduled.
      if (generation === activityGeneration) activityStarted = false;
      lastActivityPing = 0;
    } finally { if (generation === activityGeneration) activityPending = false; }
  }

  function openManagerChat(service) {
    const message = `Здравствуйте! Интересует: «${service.title}»`;
    const url = `https://t.me/anar_hism?text=${encodeURIComponent(message)}`;
    const telegram = window.Telegram?.WebApp;
    if (typeof telegram?.openTelegramLink === "function") telegram.openTelegramLink(url);
    else window.location.href = url;
  }

  function selectService(service) {
    if (service.manager_request_enabled === true) {
      openManagerChat(service);
      return;
    }
    state.serviceTypeFilter = null;
    state.service = service;
    state.selectedSlot = null;
    state.selectedDate = "";
    state.orderKey = "";
    state.orderFingerprint = "";
    state.intakeDraft = null;
    state.order = null;
    state.notice = null;
    activityStarted = false;
    activityPending = false;
    ++activityGeneration;
    lastActivityPing = 0;
    if (service.type === "consultation") {
      state.page = "booking";
      void reportBookingActivity(true);
      void loadMonth();
    } else state.page = "checkout";
    render();
  }

  // The session is unchanged when an administrator marks a period paid.
  // Recheck on returning to the app and while the cabinet remains open.
  function refreshAccess() {
    if (!state.client || !state.access.cabinet || !["cabinet", "services"].includes(state.page)) return Promise.resolve();
    if (accessRefresh) return accessRefresh;
    const clientId = state.client.id;
    accessRefresh = (async () => {
      try {
        const data = await request("/api/miniapp/bootstrap", { silent: true });
        if (!["cabinet", "services"].includes(state.page) || state.client?.id !== clientId) return;
        const wasActive = state.access.accompaniment === true;
        const isActive = data.access?.accompaniment === true;
        const hadHabits = state.access.habits === true;
        const hasHabits = data.access?.habits === true;
        state.access = data.access || { cabinet: false, accompaniment: false };
        state.isAdmin = data.is_admin === true;
        state.contacts = data.contacts || {};
        if (!state.access.cabinet) {
          ++cabinetLoad;
          state.cabinetData = Object.create(null);
          state.page = "services";
          render();
          return;
        }
        if (wasActive === isActive && hadHabits === hasHabits) return;
        ++cabinetLoad;
        state.cabinetData = Object.create(null);
        state.cabinetMore = false;
        document.querySelectorAll("dialog.habit-dialog[open]").forEach(dialog => dialog.close());
        if ((!hasHabits && state.tab === "habits") || (!isActive && ["program", "progress"].includes(state.tab))) state.tab = "home";
        if (state.page === "services") { render(); return; }
        await loadCabinetTab(state.tab);
      } catch (_) {
        // An unsuccessful refresh does not replace a valid session or interrupt a form.
      }
    })().finally(() => { accessRefresh = null; });
    return accessRefresh;
  }

  function header() {
    if (state.isAdmin) {
      return node("header", { className: "miniapp-header" }, [
        node("a", { className: "miniapp-button miniapp-button--quiet", href: "/admin/", text: "Админка" })
      ]);
    }
    function telegramAction(label, url, iconPath) {
      const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
      for (const [key, value] of Object.entries({ viewBox: "0 0 24 24", fill: "none", stroke: "currentColor",
        "stroke-width": "1.7", "stroke-linecap": "round", "stroke-linejoin": "round", "aria-hidden": "true" })) {
        svg.setAttribute(key, value);
      }
      const path = document.createElementNS("http://www.w3.org/2000/svg", "path");
      path.setAttribute("d", iconPath);
      svg.append(path);
      return node("a", {
        className: "miniapp-header-action", href: url, target: "_blank", rel: "noopener noreferrer",
        onClick: event => {
          if (typeof telegram?.openTelegramLink === "function") {
            event.preventDefault();
            telegram.openTelegramLink(url);
          }
        }
      }, [svg, node("span", { text: label })]);
    }
    return node("header", { className: "miniapp-header miniapp-header--client" }, [
      telegramAction("Мой канал", "https://t.me/suleymanov_anar", "M3 10v4h4l9 4V6l-9 4H3z M7 14l2 6h3l-2-5 M19 9a4 4 0 0 1 0 6"),
      telegramAction("Связаться со мной", "https://t.me/anar_hism", "M4 5h16v12H9l-5 4V5z M8 10h8 M8 13h5")
    ]);
  }

  function statusRegion() {
    if (!state.notice) return null;
    return node("p", {
      className: "miniapp-status",
      text: state.notice.message,
      attrs: { role: state.notice.kind === "error" ? "alert" : "status", "data-kind": state.notice.kind }
    });
  }

  function title(text, lead) {
    const heading = node("h1", {
      className: "miniapp-title" + (lead ? "" : " miniapp-title--standalone"),
      text,
      attrs: { tabindex: "-1" }
    });
    const parts = [heading];
    if (lead) parts.push(node("p", { className: "miniapp-lead", text: lead }));
    return parts;
  }

  function priceLabel(service) {
    if (service.price_cents === null || service.price_cents === undefined) return "";
    return formatMoney(service.price_cents, service.currency || "RUB");
  }

  function newIdempotencyKey() {
    if (crypto.randomUUID) return crypto.randomUUID();
    const bytes = new Uint8Array(16);
    crypto.getRandomValues(bytes);
    return [...bytes].map(value => value.toString(16).padStart(2, "0")).join("");
  }

  function serviceDescriptionText(description) {
    return String(description ?? "").replace(/\r\n?/g, "\n").split("\n").map(line => {
      // Bullets are unambiguous even when pasted without surrounding spaces.
      line = line.replace(/[ \t]*•[ \t]*(?=\S)/g, (match, offset) => offset === 0 ? match : "\n• ");
      // A single inline dash may be punctuation. Split dashes only in an
      // identifiable list, while preserving existing line breaks and bullets.
      const dashCount = (line.match(/(?:^|[ \t])-[ \t]+\S/g) || []).length;
      return line.replace(/[ \t]+([•-])(?=[ \t]+\S)/g, (match, marker, offset) => {
        if (offset === 0 || (marker === "-" && dashCount < 2 && !line.slice(0, offset).trimEnd().endsWith(":"))) return match;
        return "\n" + marker;
      });
    }).join("\n");
  }

  function serviceChevron(direction, className) {
    const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
    svg.setAttribute("viewBox", "0 0 24 24");
    svg.setAttribute("aria-hidden", "true");
    svg.setAttribute("class", className);
    const path = document.createElementNS("http://www.w3.org/2000/svg", "path");
    path.setAttribute("d", direction === "down" ? "m6 9 6 6 6-6" : "m9 6 6 6-6 6");
    svg.append(path);
    return svg;
  }

  function bindServiceTap(control, callback) {
    let start = null;
    let moved = false;
    control.addEventListener("pointerdown", event => {
      if (!event.isPrimary) return;
      moved = false;
      start = event.pointerType === "mouse" ? null : {
        id: event.pointerId, x: event.clientX, y: event.clientY
      };
    });
    function checkMovement(event) {
      if (!start || start.id !== event.pointerId) return;
      if (Math.hypot(event.clientX - start.x, event.clientY - start.y) > 10) moved = true;
    }
    control.addEventListener("pointermove", checkMovement);
    control.addEventListener("pointerup", event => {
      checkMovement(event);
      start = null;
    });
    control.addEventListener("pointercancel", () => {
      moved = true;
      start = null;
    });
    control.addEventListener("click", event => {
      if (event.detail !== 0 && moved) return;
      callback(event);
    });
  }

  function renderServices(main) {
    const services = state.serviceTypeFilter ? state.services.filter(service => service.type === state.serviceTypeFilter) : state.services;
    main.append(...title(state.serviceTypeFilter === "accompaniment" ? "Продление сопровождения" : "Выберите услугу",
      state.serviceTypeFilter === "accompaniment" ? "Оставьте заявку для согласования условий." : ""));
    if (state.serviceTypeFilter) main.append(node("div", { className: "miniapp-actions" }, [
      button("Все услуги", () => {
        state.serviceTypeFilter = null;
        state.expandedServiceId = null;
        render();
      }, true)
    ]));
    if (!services.length) {
      main.append(node("div", { className: "miniapp-empty", text: "Услуги пока недоступны." }));
      return;
    }
    const list = node("div", { className: "miniapp-service-grid" });
    const disclosures = new Map();
    function syncDisclosures() {
      for (const [id, update] of disclosures) update(state.expandedServiceId === id);
    }
    for (const service of services) {
      const id = String(service.id);
      const hasPrice = service.price_cents !== null && service.price_cents !== undefined;
      const facts = [];
      if (hasPrice && service.duration_days) facts.push(service.duration_days + " календарных дней");
      if (hasPrice && service.consultation_minutes) facts.push(service.consultation_minutes + " минут");
      if (hasPrice && service.capacity) facts.push("Количество мест ограничено");
      const priceId = "service-price-" + id, descriptionId = "service-description-" + id;
      const factsId = "service-facts-" + id;
      const description = hasPrice ? serviceDescriptionText(service.description) : "";
      const card = node("article", { className: "miniapp-card miniapp-service-card" });
      const select = node("button", { className: "miniapp-service-card__select", type: "button",
        attrs: { "aria-label": (service.manager_request_enabled === true ? "Связаться с менеджером: " : "Выбрать услугу: ") + service.title,
          ...(hasPrice ? { "aria-describedby": [priceId, ...(facts.length ? [factsId] : [])].join(" ") } : {}) } }, [
        node("span", { className: "miniapp-service-card__title", text: service.title }),
        ...(hasPrice ? [node("span", { className: "miniapp-price", id: priceId, text: priceLabel(service) }),
          serviceChevron("right", "miniapp-service-card__chevron")] : [])
      ]);
      bindServiceTap(select, () => selectService(service));
      card.append(select);
      const footer = node("div", { className: "miniapp-service-card__footer" });
      if (facts.length) footer.append(node("span", {
        className: "miniapp-service-card__facts", id: factsId, text: facts.join(" · ")
      }));
      if (description.trim()) {
        const label = node("span", { text: "Подробнее" });
        const toggle = node("button", {
          type: "button", className: "miniapp-service-disclosure",
          attrs: { "aria-expanded": "false", "aria-controls": descriptionId, "aria-label": "Подробнее: " + service.title }
        }, [label, serviceChevron("down", "miniapp-service-disclosure__icon")]);
        const panel = node("div", { className: "miniapp-service-details", id: descriptionId }, [
          node("p", { className: "miniapp-service-description", text: description })
        ]);
        panel.hidden = true;
        function setExpanded(expanded) {
          panel.hidden = !expanded;
          card.classList.toggle("is-expanded", expanded);
          toggle.setAttribute("aria-expanded", String(expanded));
          label.textContent = expanded ? "Свернуть" : "Подробнее";
          toggle.setAttribute("aria-label", (expanded ? "Свернуть описание: " : "Подробнее: ") + service.title);
        }
        bindServiceTap(toggle, () => {
          state.expandedServiceId = state.expandedServiceId === id ? null : id;
          syncDisclosures();
        });
        disclosures.set(id, setExpanded);
        footer.append(toggle);
        card.append(footer, panel);
      } else if (facts.length) card.append(footer);
      list.append(card);
    }
    if (!disclosures.has(state.expandedServiceId)) state.expandedServiceId = null;
    syncDisclosures();
    main.append(list);
  }

  function dateValue(year, monthIndex, day) {
    return new Date(Date.UTC(year, monthIndex, day)).toISOString().slice(0, 10);
  }

  function monthParts() {
    const [year, month] = state.month.split("-").map(Number);
    return { year, monthIndex: month - 1 };
  }

  function todayInZone() {
    const parts = new Intl.DateTimeFormat("en-CA", {
      timeZone: state.timezone, year: "numeric", month: "2-digit", day: "2-digit"
    }).formatToParts(new Date());
    const values = Object.fromEntries(parts.map(part => [part.type, part.value]));
    return `${values.year}-${values.month}-${values.day}`;
  }

  async function loadMonth() {
    const requestId = ++monthRequest;
    ++slotRequest;
    state.slotsLoading = false;
    const { year, monthIndex } = monthParts();
    const from = dateValue(year, monthIndex, 1);
    const to = dateValue(year, monthIndex + 1, 0);
    state.monthLoading = true;
    state.monthLoaded = false;
    state.availableDays = new Map();
    render();
    try {
      const result = await request("/api/miniapp/availability?from=" + encodeURIComponent(from) + "&to=" + encodeURIComponent(to) + "&service_id=" + encodeURIComponent(state.service.id));
      if (requestId !== monthRequest || state.page !== "booking") return;
      state.availableDays = new Map((result.dates || []).map(item => [item.date, item.available_count]));
      state.monthLoaded = true;
      state.notice = null;
    } catch (error) {
      if (requestId !== monthRequest || state.page !== "booking") return;
      state.availableDays = new Map();
      state.notice = { message: error.message, kind: "error" };
    } finally {
      if (requestId === monthRequest) state.monthLoading = false;
    }
    if (requestId === monthRequest && state.page === "booking") render();
  }

  function monthLabel() {
    const { year, monthIndex } = monthParts();
    return new Intl.DateTimeFormat("ru-RU", { month: "long", year: "numeric", timeZone: "UTC" })
      .format(new Date(Date.UTC(year, monthIndex, 1)));
  }

  function shiftMonth(amount) {
    const { year, monthIndex } = monthParts();
    const next = new Date(Date.UTC(year, monthIndex + amount, 1));
    state.month = next.toISOString().slice(0, 7);
    state.selectedDate = "";
    state.slots = [];
    state.selectedSlot = null;
    state.slotsLoading = false;
    ++slotRequest;
    void loadMonth();
  }

  async function selectDate(date) {
    if (date < todayInZone() || !(state.availableDays.get(date) > 0)) return;
    if (state.selectedDate === date && state.slots.length) return;
    const requestId = ++slotRequest;
    state.selectedDate = date;
    state.selectedSlot = null;
    state.slots = [];
    state.slotsLoading = true;
    state.notice = null;
    render();
    try {
      const result = await request("/api/miniapp/slots?date=" + encodeURIComponent(date) + "&service_id=" + encodeURIComponent(state.service.id));
      if (requestId !== slotRequest || state.page !== "booking") return;
      state.slots = result.slots || [];
    } catch (error) {
      if (requestId !== slotRequest || state.page !== "booking") return;
      state.notice = { message: error.message, kind: "error" };
    } finally {
      if (requestId === slotRequest) state.slotsLoading = false;
    }
    if (requestId !== slotRequest || state.page !== "booking") return;
    render();
    requestAnimationFrame(() => {
      if (state.page !== "booking" || state.selectedDate !== date) return;
      const main = root.querySelector(".miniapp-booking-main");
      const times = main?.querySelector(".miniapp-booking-times");
      if (!times) return;
      const viewport = main.getBoundingClientRect();
      const section = times.getBoundingClientRect();
      if (section.top < viewport.top || section.bottom > viewport.bottom) {
        main.scrollTo({ top: main.scrollTop + section.top - viewport.top - 8,
          behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth" });
      }
    });
  }

  function renderCalendar() {
    function arrow(amount, label) {
      const item = node("button", { type: "button", className: "miniapp-calendar-arrow", attrs: {
        "aria-label": label, "data-booking-focus": amount < 0 ? "previous-month" : "next-month"
      }, onClick: () => shiftMonth(amount) });
      const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
      svg.setAttribute("viewBox", "0 0 24 24");
      svg.setAttribute("aria-hidden", "true");
      const path = document.createElementNS("http://www.w3.org/2000/svg", "path");
      path.setAttribute("d", amount < 0 ? "M15 5l-7 7 7 7" : "M9 5l7 7-7 7");
      svg.append(path);
      item.append(svg);
      return item;
    }
    const toolbar = node("div", { className: "miniapp-calendar-toolbar" }, [
      arrow(-1, "Предыдущий месяц"),
      node("strong", { text: monthLabel() }),
      arrow(1, "Следующий месяц")
    ]);
    const changedMonth = renderedMonth !== state.month;
    renderedMonth = state.month;
    const calendar = node("div", { className: "miniapp-calendar" + (changedMonth ? " is-entering" : ""), attrs: { role: "group", "aria-label": "Свободные даты" } });
    calendar.setAttribute("aria-busy", String(state.monthLoading));
    for (const day of ["Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс"]) {
      calendar.append(node("span", { className: "miniapp-calendar__weekday", text: day, attrs: { "aria-hidden": "true" } }));
    }
    const { year, monthIndex } = monthParts();
    const firstWeekday = (new Date(Date.UTC(year, monthIndex, 1)).getUTCDay() + 6) % 7;
    for (let blank = 0; blank < firstWeekday; blank += 1) calendar.append(node("span", { className: "miniapp-calendar__empty", attrs: { "aria-hidden": "true" } }));
    const count = new Date(Date.UTC(year, monthIndex + 1, 0)).getUTCDate();
    const today = todayInZone();
    for (let day = 1; day <= count; day += 1) {
      const date = dateValue(year, monthIndex, day);
      const available = date >= today && state.availableDays.get(date) > 0 && !state.monthLoading;
      const selected = state.selectedDate === date;
      const dayButton = node("button", {
        className: "miniapp-date" + (available ? " is-available" : "") + (selected ? " is-selected" : "") + (date === today ? " is-today" : ""),
        type: "button",
        text: String(day),
        disabled: !available,
        attrs: {
          "aria-label": formatDate(date, { weekday: "long" }) + (available ? ", доступно окон: " + state.availableDays.get(date) : ", нет свободного времени"),
          "aria-pressed": selected,
          "aria-current": date === today ? "date" : null,
          "data-booking-focus": "date-" + date
        },
        onClick: () => void selectDate(date)
      });
      calendar.append(dayButton);
    }
    const legend = node("p", { className: "miniapp-calendar-legend", text: "Есть свободное время" });
    return node("section", { className: "miniapp-card miniapp-calendar-card" }, [toolbar, calendar, legend]);
  }

  function renderBooking(main) {
    main.append(...title("Выберите время", state.service ? state.service.title : ""));
    main.append(node("div", { className: "miniapp-actions" }, [
      button("Назад", () => { state.page = "services"; state.notice = null; render(); }, true)
    ]));
    main.append(renderCalendar());
    if (state.selectedDate) {
      const section = node("section", { className: "miniapp-card miniapp-booking-times" });
      section.append(node("h2", { text: formatDate(state.selectedDate, { weekday: "long" }) }));
      if (!state.slotsLoading && !state.slots.length) {
        section.append(node("div", { className: "miniapp-empty", text: "Свободного времени нет. Выберите другую дату." }));
      } else if (!state.slotsLoading) {
        section.append(node("p", { className: "miniapp-caption", text: "Время: " + displayTimezone(state.timezone) }));
        const slots = node("div", { className: "miniapp-slots" });
        for (const slot of state.slots) {
          slots.append(node("button", {
            type: "button",
            className: "miniapp-slot" + (state.selectedSlot && state.selectedSlot.id === slot.id ? " is-selected" : ""),
            text: slot.end ? slot.start + "–" + slot.end : slot.start,
            attrs: { "aria-pressed": Boolean(state.selectedSlot && state.selectedSlot.id === slot.id), "data-booking-focus": "slot-" + slot.id },
            onClick: () => {
              state.selectedSlot = slot;
              state.notice = null;
              render();
            }
          }));
        }
        section.append(slots);
      }
      main.append(section);
    }
  }

  function bookingConfirmation() {
    const slot = state.selectedSlot;
    if (!slot || !state.service) return null;
    const summary = node("div", { className: "miniapp-booking-summary" }, [
      node("strong", { text: formatDate(state.selectedDate, { month: "short" }) + " · " + slot.start }),
      ...(priceLabel(state.service) ? [node("span", { text: priceLabel(state.service) })] : [])
    ]);
    return node("div", { className: "miniapp-booking-confirmation" }, [summary,
      button("Продолжить", () => { state.page = "checkout"; state.notice = null; render(); })
    ]);
  }

  function bindIntakeField(field, error, draft, name) {
    function validate() {
      const value = field.value.trim();
      if (!value) return "Заполните это поле.";
      if (name === "patient_age" && (!/^\d+$/.test(value) || Number(value) < 18 || Number(value) > 120)) {
        return "Укажите возраст от 18 до 120 лет.";
      }
      if (name === "patient_weight_kg" && (!/^\d+(?:[.,]\d{1,2})?$/.test(value) || Number(value.replace(",", ".")) <= 0 || Number(value.replace(",", ".")) > 500)) {
        return "Укажите вес до 500 кг, не более двух знаков после запятой.";
      }
      return "";
    }
    const update = () => {
      draft[name] = field.value;
      const message = validate();
      field.setCustomValidity(message);
      error.textContent = message;
    };
    field.addEventListener("input", update);
    field.addEventListener("blur", update);
    field.addEventListener("invalid", () => { error.textContent = validate(); });
    field.setCustomValidity(validate());
  }

  function createCheckoutForm() {
    const form = node("form", { className: "miniapp-form", attrs: { autocomplete: "off" } });
    form.append(node("label", { className: "miniapp-checkbox" }, [
      node("input", { type: "checkbox", name: "age_confirmed", className: "miniapp-check", attrs: { required: "required" } }),
      node("span", { text: "Подтверждаю, что мне исполнилось 18 лет." })
    ]));
    if (state.service.type === "consultation") {
      const draft = state.intakeDraft ||= {
        patient_name: [state.client?.first_name, state.client?.last_name].filter(Boolean).join(" "),
        patient_age: "", patient_weight_kg: "", consultation_topic: ""
      };
      const fields = node("fieldset", { className: "miniapp-patient-fields" }, [
        node("legend", { text: "Краткая анкета" })
      ]);
      for (const [name, label, type, attrs] of [
        ["patient_name", "Имя пациента", "text", { maxlength: "120", required: "required", autocomplete: "off" }],
        ["patient_age", "Возраст, лет", "number", { min: "18", max: "120", step: "1", required: "required", inputmode: "numeric" }],
        ["patient_weight_kg", "Вес, кг", "text", { maxlength: "6", required: "required", inputmode: "decimal" }]
      ]) {
        const input = node("input", { className: "miniapp-input", name, type, attrs, value: draft[name] });
        const error = node("span", { className: "miniapp-field-error", attrs: { id: name + "-error", "aria-live": "polite" } });
        input.setAttribute("aria-describedby", name + "-error");
        bindIntakeField(input, error, draft, name);
        fields.append(node("label", { className: "miniapp-field" }, [
          node("span", { text: label }),
          input, error
        ]));
      }
      const topic = node("textarea", { className: "miniapp-input", name: "consultation_topic",
        value: draft.consultation_topic, attrs: { maxlength: "4000", required: "required", rows: "3", "aria-describedby": "consultation_topic-error" } });
      const topicError = node("span", { className: "miniapp-field-error", attrs: { id: "consultation_topic-error", "aria-live": "polite" } });
      bindIntakeField(topic, topicError, draft, "consultation_topic");
      const resize = () => { topic.style.height = "auto"; topic.style.height = topic.scrollHeight + "px"; };
      topic.addEventListener("input", resize);
      requestAnimationFrame(resize);
      fields.append(node("label", { className: "miniapp-field" }, [
        node("span", { text: "Тема консультации" }),
        topic, topicError
      ]));
      fields.append(node("p", { className: "miniapp-caption", text: "Анкета нужна специалисту для подготовки к консультации." }));
      form.append(fields);
    }
    const submit = button(state.service.type === "consultation" ? "Подтвердить запись" : "Оставить заявку", () => {});
    submit.type = "submit";
    submit.classList.add("miniapp-button--block");
    form.append(submit);
    form.addEventListener("submit", async event => {
      event.preventDefault();
      if (state.busy) return;
      const data = new FormData(form);
      const payload = {
        service_id: state.service.id,
        slot_id: state.selectedSlot ? state.selectedSlot.id : null,
        timezone: "Europe/Moscow",
        age_confirmed: data.get("age_confirmed") === "on"
      };
      if (state.service.type === "consultation") {
        payload.patient_name = String(data.get("patient_name") || "").trim();
        payload.patient_age = Number(data.get("patient_age"));
        payload.patient_weight_kg = String(data.get("patient_weight_kg") || "").replace(",", ".").trim();
        payload.consultation_topic = String(data.get("consultation_topic") || "").trim();
        if (!payload.patient_name || !payload.consultation_topic) return;
      }
      state.busy = true;
      submit.disabled = true;
      submit.textContent = "Оформляем…";
      const fingerprint = JSON.stringify(payload);
      if (!state.orderKey || state.orderFingerprint !== fingerprint) {
        state.orderKey = newIdempotencyKey();
        state.orderFingerprint = fingerprint;
      }
      try {
        const order = await request("/api/miniapp/orders", {
          method: "POST",
          headers: { "Idempotency-Key": state.orderKey },
          body: payload
        });
        state.order = order;
        state.orderId = order.id;
        state.orderFingerprint = "";
        state.orderKey = "";
        state.intakeDraft = null;
        state.page = "success";
        state.notice = null;
        state.cabinetData = Object.create(null);
        try { await refreshBootstrap(); } catch (_) { /* The request is already saved. */ }
      } catch (error) {
        state.notice = { message: error.message, kind: "error" };
        let alert = form.querySelector("[data-submit-error]");
        if (!alert) {
          alert = node("p", { className: "miniapp-status", attrs: { role: "alert", "data-submit-error": "" } });
          form.prepend(alert);
        }
        alert.textContent = error.message;
        submit.disabled = false;
        submit.textContent = state.service.type === "consultation" ? "Подтвердить запись" : "Оставить заявку";
      } finally {
        state.busy = false;
        if (state.page === "success") render();
      }
    });
    return form;
  }

  function renderCheckout(main) {
    main.append(...title(state.service.type === "consultation" ? "Проверьте запись" : "Заявка на сопровождение"));
    const orderCard = node("section", { className: "miniapp-card" });
    orderCard.append(node("h2", { text: state.service ? state.service.title : "Услуга" }));
    if (state.service) {
      orderCard.append(node("p", { className: "miniapp-service-description", text: serviceDescriptionText(state.service.description) }));
      if (priceLabel(state.service)) orderCard.append(node("div", { className: "miniapp-meta", text: "Стоимость: " + priceLabel(state.service) }));
    }
    if (state.selectedSlot) {
      orderCard.append(node("p", { text: formatDate(state.selectedSlot.starts_at) + ", " + state.selectedSlot.start + " · " + timezoneLabel(state.timezone) }));
    } else if (state.service && state.service.type === "consultation") {
      orderCard.append(node("p", { text: "Время консультации будет согласовано отдельно." }));
    } else if (state.service && state.service.type === "accompaniment") {
      orderCard.append(node("p", { text: "Дату начала сопровождения согласуем отдельно." }));
    }
    main.append(orderCard);
    main.append(node("h2", { className: "miniapp-section-title", text: "Данные для оформления" }));
    main.append(createCheckoutForm());
    main.append(node("div", { className: "miniapp-actions" }, [
      button("Назад", () => {
        state.page = state.service && state.service.type === "consultation" ? "booking" : "services";
        state.notice = null;
        if (state.page === "booking" && !state.monthLoaded && !state.monthLoading) void loadMonth();
        render();
      }, true)
    ]));
  }

  function renderSuccess(main) {
    const consultation = state.service && state.service.type === "consultation" && state.selectedSlot;
    main.append(...title(consultation ? "Вы успешно записались на консультацию" : "Заявка отправлена"));
    main.append(node("p", { className: "miniapp-lead", text: "Специалист свяжется с вами в Telegram для согласования дальнейших деталей." }));
    const card = node("section", { className: "miniapp-card" });
    if (state.service) card.append(node("h2", { text: state.service.title }));
    if (state.selectedSlot) card.append(node("p", { text: formatDate(state.selectedDate) + " · " + state.selectedSlot.start + (state.selectedSlot.end ? "–" + state.selectedSlot.end : "") + " · " + displayTimezone(state.timezone) }));
    if (state.order && state.order.price_set !== false) card.append(node("p", { className: "miniapp-price", text: formatMoney(state.order.amount_cents, state.order.currency) }));
    main.append(card, node("div", { className: "miniapp-actions" }, [
      button("В личный кабинет", async () => {
        try {
          await refreshBootstrap();
          if (!state.access.cabinet) throw new Error("Кабинет пока недоступен. Попробуйте ещё раз.");
          state.page = "cabinet";
          await loadCabinetTab("appointments");
        } catch (error) { showNotice(error.message, "error"); }
      }),
      button("К услугам", () => { state.page = "services"; state.notice = null; render(); }, true)
    ]));
  }

  function renderAppointments(main) {
    main.append(...title("Мои записи и услуги"));
    const purchasesCard = node("section", { className: "miniapp-card" });
    purchasesCard.append(node("h2", { text: "История услуг" }));
    const purchases = state.cabinetData.orders && state.cabinetData.orders.orders || [];
    if (!purchases.length) {
      purchasesCard.append(node("div", { className: "miniapp-empty", text: "Заявок пока нет." }));
    } else {
      for (const purchase of purchases) {
        const record = node("article", { className: "miniapp-record" });
        record.append(node("strong", { text: purchase.title }));
        record.append(node("span", { text: (purchase.price_set === false ? "" : formatMoney(purchase.amount_cents, purchase.currency) + " · ") + statusText(purchase.request_status, requestStatusLabels) }));
        if (purchase.created_at) record.append(node("span", { text: "Заявка: " + formatDateTime(purchase.created_at) }));
        const service = state.services.find(item => item.id === purchase.service_id);
        if (service) {
          record.append(button("Оформить снова", () => selectService(service), true));
        }
        purchasesCard.append(record);
      }
    }
    main.append(purchasesCard);
    const card = node("section", { className: "miniapp-card" });
    card.append(node("h2", { text: "Записи" }));
    const appointments = state.cabinetData.appointments && state.cabinetData.appointments.appointments || [];
    if (!appointments.length) {
      card.append(node("div", { className: "miniapp-empty", text: "Записей пока нет." }));
    } else {
      for (const item of appointments) {
        const record = node("article", { className: "miniapp-record" });
        record.append(node("strong", { text: item.service || "Консультация" }));
        record.append(node("span", { text: formatDateTime(item.starts_at && item.starts_at.at) }));
        record.append(node("span", { text: statusText(item.status, consultationStatusLabels) }));
        if (item.instructions) record.append(node("span", { text: item.instructions }));
        if (["scheduled", "moved"].includes(item.status) && item.starts_at && new Date(item.starts_at.at) > new Date()) {
          const actions = node("div", { className: "miniapp-record-actions" });
          const requestButtons = [];
          for (const [requestType, label] of [["reschedule", "Запросить перенос"], ["cancel", "Запросить отмену"]]) {
            const requestButton = button(label, async () => {
              if (requestButtons.some(item => item.disabled)) return;
              if (requestType === "cancel" && !window.confirm("Отправить администратору запрос на отмену записи?")) return;
              if (window.DNALoader) window.DNALoader.setButton(requestButton, label);
              requestButtons.forEach(item => { item.disabled = true; });
              try {
                await request("/api/miniapp/cabinet/appointments/" + encodeURIComponent(item.id) + "/requests", {
                  method: "POST", body: { request_type: requestType }
                });
                const refreshed = await loadCabinetTab("appointments");
                if (refreshed) {
                  showNotice(requestType === "cancel" ? "Запрос на отмену отправлен." : "Запрос на перенос отправлен.", "success");
                }
              } catch (error) {
                requestButtons.forEach(buttonItem => { buttonItem.disabled = false; });
                if (window.DNALoader) window.DNALoader.restoreButton(requestButton, label);
                else requestButton.textContent = label;
                showNotice(error.message, "error");
              }
            }, true);
            requestButtons.push(requestButton);
            actions.append(requestButton);
          }
          record.append(actions);
        }
        card.append(record);
      }
    }
    main.append(card);
  }

  function renderProgram(main) {
    main.append(...title("Мои задачи"));
    if (!state.access.accompaniment && !state.access.accompaniment_history) {
      main.append(node("div", { className: "miniapp-empty", text: "У вас нет активного сопровождения." }));
      return;
    }
    const summary = state.cabinetData.summary || {};
    const progress = state.cabinetData.progress || {};
    const program = summary.program;
    if (!program) {
      main.append(node("div", { className: "miniapp-empty", text: "Сопровождение начнётся после согласования." }));
      return;
    }
    const card = node("section", { className: "miniapp-card" });
    card.append(node("h2", {
      text: program.status === "paused" ? "Сопровождение на паузе" :
        ["completed", "terminated"].includes(program.status) ? "Сопровождение завершено" : "Сопровождение"
    }));
    card.append(node("p", { text: "День " + (program.day || "—") + " из " + program.duration_days }));
    card.append(node("p", { text: "Период: " + (program.starts_on ? formatDate(program.starts_on) : "ещё не начат") + " — " + (program.ends_on ? formatDate(program.ends_on) : "—") }));
    if (program.next_review_at) card.append(node("p", { text: "Следующий разбор: " + formatDateTime(program.next_review_at.at) }));
    const item = (progress.programs || []).find(entry => entry.id === program.id);
    if (item && item.percent !== null) {
      const bar = node("div", { className: "miniapp-progress", attrs: { role: "progressbar", "aria-valuenow": item.percent, "aria-valuemin": 0, "aria-valuemax": 100, "aria-label": "Выполнение задач" } });
      bar.append(node("span", { attrs: { style: "width:" + Math.max(0, Math.min(100, item.percent)) + "%" } }));
      card.append(bar, node("p", { text: "Выполнено: " + item.completed_tasks + " из " + item.due_tasks }));
    } else {
      card.append(node("p", { className: "miniapp-caption", text: "Срок задач ещё не наступил." }));
    }
    if (["active", "paused", "completed"].includes(program.status)) {
      card.append(node("div", { className: "miniapp-actions" }, [
        renewalButton(program)
      ]));
    }
    main.append(card);
    const tasks = state.cabinetData.tasks && state.cabinetData.tasks.tasks || [];
    const taskCard = node("section", { className: "miniapp-card" });
    if (!tasks.length) {
      taskCard.append(node("div", { className: "miniapp-empty", text: "Сейчас нет назначенных задач." }));
    } else {
      for (const task of tasks) {
        const record = node("article", { className: "miniapp-record" });
        record.append(node("strong", { text: task.title }));
        if (task.description) record.append(node("span", { text: task.description }));
        record.append(node("span", { text: "Срок: " + formatDateTime(task.due_at) + " · " + statusText(task.status, taskStatusLabels) }));
        if (task.status === "pending" && !task.locked && program.status === "active" && new Date(task.due_at) <= new Date()) {
          const actions = node("div", { className: "miniapp-record-actions" });
          for (const [status, label] of [["done", "Выполнил"], ["not_done", "Не выполнил"], ["skipped", "Пропустить"]]) {
            actions.append(button(label, async () => {
              try {
                await request("/api/miniapp/cabinet/tasks/" + encodeURIComponent(task.id), { method: "PATCH", body: { status } });
                state.cabinetData = Object.create(null);
                await loadCabinetTab("program");
              } catch (error) { showNotice(error.message, "error"); }
            }, true));
          }
          record.append(actions);
        }
        taskCard.append(record);
      }
    }
    main.append(taskCard);
    if (["active", "paused"].includes(program.status)) {
      const formCard = node("section", { className: "miniapp-card" });
      formCard.append(node("h2", { text: "Еженедельный чек-ин" }));
      const form = node("form", { className: "miniapp-form" });
      const week = program.day ? Math.min(Math.ceil(program.day / 7), 52) : 1;
      const completion = node("select", { className: "miniapp-input", name: "completion_status" }, [
        node("option", { value: "complete", text: "Выполнил план" }),
        node("option", { value: "partial", text: "Выполнил частично" }),
        node("option", { value: "not_completed", text: "Пока не выполнил" })
      ]);
      form.append(node("label", { className: "miniapp-field" }, [node("span", { text: "Как прошёл план" }), completion]));
      const obstacle = node("select", { className: "miniapp-input", name: "obstacle_type" }, [
        node("option", { value: "none", text: "Препятствий не было" }),
        node("option", { value: "time", text: "Не хватило времени" }),
        node("option", { value: "clarity", text: "Нужны пояснения по задаче" }),
        node("option", { value: "access", text: "Не было доступа к нужному материалу" }),
        node("option", { value: "other", text: "Другая организационная причина" })
      ]);
      form.append(node("label", { className: "miniapp-field" }, [node("span", { text: "Что помешало" }), obstacle]));
      for (const [name, label] of [["needs_discussion", "Нужен разговор"], ["needs_materials", "Нужны материалы"]]) {
        form.append(node("label", { className: "miniapp-checkbox" }, [
          node("input", { type: "checkbox", name, className: "miniapp-check" }),
          node("span", { text: label })
        ]));
      }
      const submit = button("Отправить чек-ин", () => {});
      submit.type = "submit";
      form.append(submit);
      form.addEventListener("submit", async event => {
        event.preventDefault();
        const data = new FormData(form);
        try {
          await request("/api/miniapp/cabinet/check-ins", {
            method: "POST",
            body: {
              week_number: week,
              completion_status: data.get("completion_status"),
              obstacle_type: data.get("obstacle_type"),
              needs_discussion: data.has("needs_discussion"),
              needs_materials: data.has("needs_materials")
            }
          });
          state.cabinetData = Object.create(null);
          showNotice("Чек-ин отправлен.", "success");
          await loadCabinetTab("program");
        } catch (error) { showNotice(error.message, "error"); }
      });
      formCard.append(form);
      main.append(formCard);
    }
  }

  function renderHome(main) {
    main.append(...title("Главная"));
    main.append(node("div", { className: "miniapp-actions" }, [
      button("Выбрать услугу", () => {
        state.page = "services";
        state.serviceTypeFilter = null;
        state.notice = null;
        render();
      })
    ]));
    const summary = state.cabinetData.summary || {};
    const card = node("section", { className: "miniapp-card" });
    card.append(node("h2", { text: "Ближайшая консультация" }));
    if (summary.next_appointment) {
      card.append(node("p", { text: summary.next_appointment.service || "Консультация" }));
      card.append(node("p", { text: formatDateTime(summary.next_appointment.starts_at && summary.next_appointment.starts_at.at) }));
    } else {
      card.append(node("p", { className: "miniapp-caption", text: "Предстоящих консультаций нет." }));
    }
    if (summary.program) {
      card.append(node("h3", { text: "Сопровождение" }));
      card.append(node("p", { text: statusText(summary.program.status, programStatusLabels) }));
      card.append(node("p", { text: "Период: " + (summary.program.starts_on ? formatDate(summary.program.starts_on) : "ещё не начат") + " — " + (summary.program.ends_on ? formatDate(summary.program.ends_on) : "—") }));
    }
    main.append(card);
    if (!state.access.accompaniment) main.append(accompanimentCard(summary.program));
  }

  function renderProgress(main) {
    main.append(...title("Прогресс"));
    const programs = state.cabinetData.progress && state.cabinetData.progress.programs || [];
    const card = node("section", { className: "miniapp-card" });
    if (!programs.length) {
      card.append(node("div", { className: "miniapp-empty", text: "История появится после начала сопровождения." }));
    } else {
      for (const program of programs) {
        const record = node("article", { className: "miniapp-record" });
        record.append(node("strong", { text: "Период " + (program.starts_on ? formatDate(program.starts_on) : "ожидает запуска") }));
        record.append(node("span", { text: statusText(program.status, programStatusLabels) + " · день " + (program.day || "—") + " из " + program.duration_days }));
        if (program.percent !== null) {
          const bar = node("div", { className: "miniapp-progress", attrs: { role: "progressbar", "aria-valuenow": program.percent, "aria-valuemin": 0, "aria-valuemax": 100, "aria-label": "Выполнение задач" } });
          bar.append(node("span", { attrs: { style: "width:" + Math.max(0, Math.min(100, program.percent)) + "%" } }));
          record.append(bar, node("span", { text: "Выполнено: " + program.completed_tasks + " из " + program.due_tasks }));
        } else {
          record.append(node("span", { text: "Срок задач ещё не наступил." }));
        }
        card.append(record);
      }
    }
    main.append(card);
  }

  function renderMaterials(main) {
    main.append(...title("Материалы"));
    const card = node("section", { className: "miniapp-card" });
    const materials = state.cabinetData.materials && state.cabinetData.materials.materials || [];
    if (!materials.length) {
      card.append(node("div", { className: "miniapp-empty", text: "Доступных материалов пока нет." }));
    } else {
      for (const item of materials) {
        const record = node("article", { className: "miniapp-record" });
        record.append(node("strong", { text: item.title }));
        if (item.type === "text") record.append(node("span", { className: "miniapp-material-text", text: item.content || "" }));
        if (item.type === "link" && item.content) record.append(node("a", { className: "miniapp-link", href: item.content, text: "Открыть материал", target: "_blank", rel: "noopener noreferrer" }));
        if (item.type === "pdf" && item.download_url) record.append(node("a", { className: "miniapp-link", href: item.download_url, text: "Открыть PDF", target: "_blank", rel: "noopener noreferrer" }));
        card.append(record);
      }
    }
    main.append(card);
  }

  function renderProfile(main) {
    main.append(...title("Профиль"));
    const profile = state.cabinetData.profile || state.client || {};
    const card = node("section", { className: "miniapp-card" });
    if (profile.first_name || profile.last_name) card.append(node("p", { text: [profile.first_name, profile.last_name].filter(Boolean).join(" ") }));
    if (profile.username) card.append(node("p", { text: "Telegram: @" + profile.username }));
    const contacts = state.contacts || {};
    const contactLinks = node("div", { className: "miniapp-actions" });
    if (contacts.phone) contactLinks.append(node("a", { className: "miniapp-button miniapp-button--quiet", href: "tel:" + contacts.phone, text: "Позвонить" }));
    if (contacts.email) contactLinks.append(node("a", { className: "miniapp-button miniapp-button--quiet", href: "mailto:" + contacts.email, text: "Написать на почту" }));
    if (contacts.website && /^https?:\/\//i.test(contacts.website)) contactLinks.append(node("a", {
      className: "miniapp-button miniapp-button--quiet", href: contacts.website, target: "_blank", rel: "noopener noreferrer", text: "Сайт"
    }));
    if (contactLinks.childNodes.length) card.append(contactLinks);
    const form = node("form", { className: "miniapp-form" });
    form.append(node("label", { className: "miniapp-checkbox" }, [
      node("input", { className: "miniapp-check", type: "checkbox", name: "notifications_enabled", checked: profile.notifications_enabled !== false }),
      node("span", { text: "Получать уведомления в Telegram" })
    ]));
    const submit = button("Сохранить", () => {});
    submit.type = "submit";
    form.append(submit);
    form.addEventListener("submit", async event => {
      event.preventDefault();
      const data = new FormData(form);
      try {
        await request("/api/miniapp/cabinet/profile", {
          method: "PATCH",
          body: { timezone: "Europe/Moscow", notifications_enabled: data.has("notifications_enabled") }
        });
        state.cabinetData = Object.create(null);
        showNotice("Профиль обновлён.", "success");
        await loadCabinetTab("profile");
      } catch (error) { showNotice(error.message, "error"); }
    });
    card.append(form);
    card.append(node("div", { className: "miniapp-actions" }, [
      button("Выйти из кабинета", async () => {
        try {
          await request("/api/miniapp/logout", { method: "POST" });
          state.client = null;
          state.access = { cabinet: false, accompaniment: false, habits: false };
          state.page = "signin";
          state.notice = { message: "Сессия завершена. Откройте Mini App из бота для повторного входа.", kind: "success" };
          render();
        } catch (error) { showNotice(error.message, "error"); }
      }, true)
    ]));
    main.append(card);
  }

  async function loadCabinetTab(tab) {
    if ((tab === "habits" && !state.access.habits) || (["program", "progress"].includes(tab) && !state.access.accompaniment)) tab = "home";
    const load = ++cabinetLoad;
    state.tab = tab;
    state.cabinetMore = false;
    state.notice = null;
    // Keep a loaded screen during a refresh. A newly opened tab shows its
    // loader until its own response arrives, never a cached/empty placeholder.
    cabinetPendingTab = cabinetDisplayedTab === tab || tab === "habits" ? null : tab;
    cabinetFailedTab = null;
    if (cabinetDisplayedTab !== tab) cabinetDisplayedTab = null;
    if (tab === "habits") cabinetDisplayedTab = tab;
    render();
    let loaded = true;
    if (tab === "habits") return true;
    try {
      const data = {};
      if (tab === "home") {
        data.summary = await request("/api/miniapp/cabinet/summary", { silent: true });
      } else if (tab === "appointments") {
        const results = await Promise.all([
          request("/api/miniapp/cabinet/appointments", { silent: true }),
          request("/api/miniapp/cabinet/orders", { silent: true })
        ]);
        data.appointments = results[0];
        data.orders = results[1];
      } else if (tab === "program") {
        const results = await Promise.all([
          request("/api/miniapp/cabinet/summary", { silent: true }),
          request("/api/miniapp/cabinet/tasks", { silent: true })
        ]);
        data.summary = results[0];
        data.tasks = results[1];
      } else if (tab === "progress") {
        data.progress = await request("/api/miniapp/cabinet/progress", { silent: true });
      } else if (tab === "materials") {
        data.materials = await request("/api/miniapp/cabinet/materials", { silent: true });
      } else if (tab === "profile") {
        data.profile = await request("/api/miniapp/cabinet/profile", { silent: true });
      }
      if (load !== cabinetLoad || state.page !== "cabinet") return false;
      Object.assign(state.cabinetData, data);
      cabinetDisplayedTab = tab;
    } catch (error) {
      if (load !== cabinetLoad || state.page !== "cabinet") return false;
      state.notice = { message: error.message, kind: "error" };
      if (cabinetPendingTab === tab) cabinetFailedTab = tab;
      loaded = false;
    }
    cabinetPendingTab = null;
    render();
    return loaded;
  }

  function renderCabinet(main) {
    if ((!state.access.habits && state.tab === "habits") || (!state.access.accompaniment && ["program", "progress"].includes(state.tab))) state.tab = "home";
    if (cabinetPendingTab === state.tab) {
      const loader = window.DNALoader.create("medium", "Загрузка раздела");
      loader.setAttribute("data-surface", "miniapp");
      main.append(loader);
      return;
    }
    if (cabinetFailedTab === state.tab) {
      main.append(button("Повторить", () => void loadCabinetTab(state.tab)));
      return;
    }
    if (state.tab === "home") renderHome(main);
    else if (state.tab === "appointments") renderAppointments(main);
    else if (state.tab === "program") renderProgram(main);
    else if (state.tab === "progress") renderProgress(main);
    else if (state.tab === "materials") renderMaterials(main);
    else if (state.tab === "habits") {
      const host = node("div", { className: "habit-client" });
      // The tracker may start its request before the host is attached.
      const loader = window.DNALoader.create("medium", "Загрузка привычек");
      loader.setAttribute("data-surface", "miniapp");
      host.append(loader);
      main.append(host);
      window.ClientHabitTracker.mount(host, request);
    } else renderProfile(main);
  }

  const navigationPaths = {
    home: "M3 10.5 12 3l9 7.5V21h-6v-7H9v7H3z",
    appointments: "M5 5h14a2 2 0 0 1 2 2v12a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V7a2 2 0 0 1 2-2z M7 3v4m10-4v4M3 10h18",
    services: "M4 4h6v6H4z M14 4h6v6h-6z M4 14h6v6H4z M14 14h6v6h-6z",
    habits: "M4 12l5 5L20 6 M4 5h5 M4 21h16",
    materials: "M12 6c-3-2-6-3-9-2v15c3-1 6 0 9 2 3-2 6-3 9-2V4c-3-1-6 0-9 2z M12 6v15",
    more: "M5 12h.01 M12 12h.01 M19 12h.01",
    program: "M9 5h11M9 12h11M9 19h11M3 5l1.5 1.5L7 4M3 12l1.5 1.5L7 11M3 19l1.5 1.5L7 18",
    progress: "M4 20V10m6 10V4m6 16v-7m5 7H2",
    profile: "M12 12a4 4 0 1 0 0-8 4 4 0 0 0 0 8z M4 21c0-4 3-7 8-7s8 3 8 7"
  };

  function navigationIcon(key) {
    const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
    for (const [name, value] of Object.entries({ viewBox: "0 0 24 24", fill: "none", stroke: "currentColor",
      "stroke-width": key === "more" ? "3.5" : "1.7", "stroke-linecap": "round", "stroke-linejoin": "round", "aria-hidden": "true" })) {
      svg.setAttribute(name, value);
    }
    const path = document.createElementNS("http://www.w3.org/2000/svg", "path");
    path.setAttribute("d", navigationPaths[key]);
    svg.append(path);
    return svg;
  }

  function closeCabinetMore() {
    state.cabinetMore = false;
    const trigger = root?.querySelector("[data-cabinet-more]");
    const menu = root?.querySelector("#cabinet-more-menu");
    if (trigger) trigger.setAttribute("aria-expanded", "false");
    if (menu) menu.hidden = true;
    cabinetNavController?.refresh();
  }

  function renderCabinetNav() {
    const paid = state.access.accompaniment;
    const habits = state.access.habits === true;
    if (cabinetNav && cabinetNavPaid === paid && cabinetNavHabits === habits) {
      updateCabinetNav(cabinetNav);
      return cabinetNav;
    }
    cabinetNavController?.destroy();
    cabinetNavController = null;
    const nav = node("nav", { className: "miniapp-bottom-nav", attrs: { "aria-label": "Разделы кабинета", "data-tab-count": habits ? "5" : "4" } });
    nav.append(node("canvas", { className: "liquid-nav__canvas", attrs: { "aria-hidden": "true" } }),
      node("span", { className: "liquid-nav__lens", attrs: { "aria-hidden": "true" } }));
    const active = state.page === "services" ? "services" : state.tab;
    const tabs = [["home", "Главная"], ["materials", "Материалы"],
      ...(habits ? [["habits", "Привычки"]] : []), ["profile", "Профиль"]];
    const moreTabs = [["services", "Услуги"], ["appointments", "Записи"],
      ...(paid ? [["program", "Задачи"], ["progress", "Прогресс"]] : [])];
    function go(key) {
      state.cabinetMore = false;
      if (key === "services") {
        state.page = "services";
        state.serviceTypeFilter = null;
        state.notice = null;
        render();
      } else {
        state.page = "cabinet";
        void loadCabinetTab(key);
      }
    }
    function tabButton(key, label, onClick, extra = {}) {
      return node("button", { type: "button", className: "miniapp-nav-item" + (key === "habits" ? " miniapp-nav-item--central" : ""),
        attrs: { "data-nav-key": key, "aria-current": active === key ? "page" : null, ...extra }, onClick },
        [node("span", { className: "miniapp-nav-icon" }, [navigationIcon(key)]), node("span", { className: "miniapp-nav-label", text: label })]);
    }
    for (const [key, label] of tabs) nav.append(tabButton(key, label, () => go(key)));
    const group = node("div", { className: "miniapp-nav-more" });
    const menu = node("div", { className: "miniapp-more-menu", attrs: { id: "cabinet-more-menu" } });
    menu.hidden = !state.cabinetMore;
    const more = tabButton("more", "Ещё", () => {
      state.cabinetMore = !state.cabinetMore;
      more.setAttribute("aria-expanded", String(state.cabinetMore));
      menu.hidden = !state.cabinetMore;
      cabinetNavController?.refresh();
    }, { "data-cabinet-more": "", "data-nav-key": "more", "aria-expanded": String(state.cabinetMore), "aria-controls": "cabinet-more-menu",
      "aria-current": !tabs.some(([key]) => key === active) && moreTabs.some(([key]) => key === active) ? "page" : null });
    for (const [key, label] of moreTabs) {
      menu.append(node("button", { type: "button", className: "miniapp-more-item", attrs: { "data-nav-key": key, "aria-current": active === key ? "page" : null },
        onClick: () => go(key) }, [navigationIcon(key), node("span", { text: label })]));
    }
    group.append(more, menu);
    nav.append(group);
    cabinetNav = nav;
    cabinetNavPaid = paid;
    cabinetNavHabits = habits;
    return nav;
  }
  function updateCabinetNav(nav) {
    const active = state.page === "services" ? "services" : state.tab;
    const buttons = [...nav.querySelectorAll(".miniapp-nav-item")];
    for (const item of buttons) {
      const selected = item.dataset.navKey === active ||
        (item.hasAttribute("data-cabinet-more") && !buttons.some(button => button.dataset.navKey === active));
      if (selected) item.setAttribute("aria-current", "page");
      else item.removeAttribute("aria-current");
    }
    const more = nav.querySelector("[data-cabinet-more]");
    const menu = nav.querySelector("#cabinet-more-menu");
    more.setAttribute("aria-expanded", String(state.cabinetMore));
    menu.hidden = !state.cabinetMore;
    for (const item of menu.querySelectorAll("[data-nav-key]")) {
      if (item.dataset.navKey === active) item.setAttribute("aria-current", "page");
      else item.removeAttribute("aria-current");
    }
  }
  function renderSignIn(main) {
    main.append(...title("Личный кабинет", "Откройте приложение через Telegram-бота."));
    if (telegram && typeof telegram.openTelegramLink === "function") {
      main.append(node("div", { className: "miniapp-actions" }, [
        button("Вернуться в Telegram", () => telegram.close())
      ]));
    }
  }

  function render() {
    if (state.page !== "cabinet" || !state.access.cabinet) {
      cabinetDisplayedTab = cabinetPendingTab = cabinetFailedTab = null;
    }
    document.querySelector("dna-loader[data-initial-loader]")?.remove();
    const previousMain = state.page === "booking" ? root.querySelector(".miniapp-booking-main") : null;
    const previousScroll = previousMain?.scrollTop || 0;
    const focusKey = previousMain?.contains(document.activeElement) ? document.activeElement.dataset.bookingFocus : null;
    const navFocusKey = cabinetNav?.contains(document.activeElement) ? document.activeElement.dataset.navKey : null;
    root.replaceChildren();
    const appHeader = header();
    if (appHeader) root.append(appHeader);
    const status = statusRegion();
    if (status) root.append(status);
    const main = node("section", { className: "miniapp-main" + (state.page === "booking" ? " miniapp-booking-main" : "") });
    if (state.page === "services") renderServices(main);
    else if (state.page === "booking") renderBooking(main);
    else if (state.page === "checkout") renderCheckout(main);
    else if (state.page === "success") renderSuccess(main);
    else if (state.page === "cabinet" && state.access.cabinet) renderCabinet(main);
    else renderSignIn(main);
    if (state.page === "cabinet" && state.access.cabinet && !cabinetPendingTab && !cabinetFailedTab) {
      main.append(node("footer", { className: "miniapp-footer", text: "По срочным медицинским вопросам обратитесь за помощью вне приложения." }));
    }
    root.append(main);
    if (state.access.cabinet && ["cabinet", "services"].includes(state.page)) {
      const nav = renderCabinetNav();
      root.append(nav);
      updateCabinetNav(nav);
      if (!cabinetNavController) cabinetNavController = createLiquidNav(nav);
      const activeNav = nav.querySelector(".miniapp-nav-item[aria-current='page']");
      cabinetNavController.update(activeNav);
      if (navFocusKey) [...nav.querySelectorAll("[data-nav-key]")].find(item => item.dataset.navKey === navFocusKey)?.focus({ preventScroll: true });
    } else if (cabinetNav) {
      cabinetNavController?.destroy();
      cabinetNavController = cabinetNav = cabinetNavPaid = cabinetNavHabits = null;
    }
    const ready = state.page !== "cabinet" || (!cabinetPendingTab && !cabinetFailedTab && state.tab !== "habits");
    revealScreen(main, root.querySelector(".miniapp-bottom-nav"), state.page + ":" + (state.page === "cabinet" ? state.tab : state.page === "services" ? state.serviceTypeFilter || "all" : ""), ready);
    if (state.page === "booking") {
      const confirmation = bookingConfirmation();
      if (confirmation) root.append(confirmation);
      main.scrollTop = previousScroll;
      if (focusKey) [...root.querySelectorAll("[data-booking-focus]")]
        .find(item => item.dataset.bookingFocus === focusKey && !item.disabled)?.focus({ preventScroll: true });
    }
  }

  async function initialize() {
    const initData = telegram && telegram.initData;
    try {
      await refreshBootstrap();
    } catch (error) {
      if (!error.status || error.status >= 500) throw error;
      if (!initData && [401, 404].includes(error.status)) {
        state.page = "signin";
        state.notice = null;
        render();
        return;
      }
      if (error.status !== 401 || !initData) {
        state.page = "signin";
        state.notice = { message: error.status === 401 ? "Откройте Mini App из Telegram-бота." : error.message, kind: "error" };
        render();
        return;
      }
      try {
        await request("/api/miniapp/auth/telegram", { method: "POST", body: { init_data: initData } });
        await refreshBootstrap();
      } catch (authError) {
        if (!authError.status || authError.status >= 500) throw authError;
        state.page = "signin";
        state.notice = { message: authError.message, kind: "error" };
        render();
        return;
      }
    }
    state.month = todayInZone().slice(0, 7);
    try {
      const result = await request("/api/miniapp/services");
      state.services = result.services || [];
    } catch (error) {
      if (!error.status || error.status >= 500) throw error;
      state.notice = { message: error.message, kind: "error" };
    }
    const launch = new URLSearchParams(window.location.search);
    if (launch.get("screen") === "consultation") {
      const requested = launch.get("service_id");
      const service = requested && state.services.find(item => item.type === "consultation" && String(item.id) === requested);
      // A manager chat must be opened by an explicit user action, not during startup.
      if (service && service.manager_request_enabled !== true) { selectService(service); return; }
      state.serviceTypeFilter = "consultation";
      state.page = "services"; render(); return;
    }
    if (state.access.cabinet) {
      state.page = "cabinet";
      state.tab = "home";
      await loadCabinetTab("home");
      const renewal = launch.get("renew");
      if (renewal && /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i.test(renewal)) {
        launch.delete("renew");
        const query = launch.toString();
        window.history.replaceState(null, "", window.location.pathname + (query ? "?" + query : "") + window.location.hash);
        await requestRenewal(renewal);
      }
    } else {
      state.page = "services";
      render();
    }
  }

  if (root) {
    window.StartupGuard?.started();
    void initialize().then(() => window.StartupGuard?.ready()).catch(error => {
      if (window.StartupGuard) window.StartupGuard.fail();
      else {
        state.page = "signin";
        state.notice = { message: error.message, kind: "error" };
        render();
      }
    });
    document.addEventListener("pointerdown", event => {
      if (state.cabinetMore && !event.target.closest(".miniapp-nav-more")) closeCabinetMore();
    });
    document.addEventListener("keydown", event => {
      if (event.key === "Escape" && state.cabinetMore) {
        closeCabinetMore();
        root.querySelector("[data-cabinet-more]")?.focus();
      }
    });
    for (const event of ["pointerdown", "keydown", "input", "scroll"]) {
      root.addEventListener(event, () => { void reportBookingActivity(); }, { capture: true, passive: true });
    }
    window.addEventListener("focus", () => void refreshAccess());
    document.addEventListener("visibilitychange", () => {
      if (document.visibilityState === "visible") void refreshAccess();
    });
    window.setInterval(() => {
      if (document.visibilityState === "visible") void refreshAccess();
    }, 30000);
  }
})();
