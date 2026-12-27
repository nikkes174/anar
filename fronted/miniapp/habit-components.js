(() => {
  const paths = {
    water: '<path d="M12 2.5c-2.2 3.3-7 8.3-7 12a7 7 0 0 0 14 0c0-3.7-4.8-8.7-7-12Z"/>',
    walk: '<circle cx="14" cy="4" r="2"/><path d="m8 21 4-7-3-4 3-4 3 5 4 2M5 12l4-2m3 4 4 7"/>',
    sleep: '<path d="M20 15.2A8.5 8.5 0 0 1 8.8 4a8.5 8.5 0 1 0 11.2 11.2Z"/>',
    activity: '<path d="M2 12h4l3-7 4 14 3-7h6"/>',
    meal: '<path d="M4 3v6a3 3 0 0 0 6 0V3M7 3v18m12 0V3c-4 3-5 7-5 11h5"/>',
    breath: '<path d="M3 8h12a3 3 0 1 0-3-3M3 12h16a3 3 0 1 1-3 3M3 16h7a3 3 0 1 1-3 3"/>',
    book: '<path d="M12 6c-3-2-6-3-10-2v14c4-1 7 0 10 2 3-2 6-3 10-2V4c-4-1-7 0-10 2Zm0 0v14"/>',
    check: '<path d="m4 12 5 5L20 6"/>',
    edit: '<path d="m14 5 5 5M4 20l4.5-1 12-12a2.1 2.1 0 0 0-3-3l-12 12L4 20Z"/>',
    trash: '<path d="M4 7h16M9 7V4h6v3M7 7l1 13h8l1-13M10 10v7m4-7v7"/>'
  };
  const iconNames = { water: 'Вода', walk: 'Прогулка', sleep: 'Сон', activity: 'Активность', meal: 'Питание', breath: 'Дыхание', book: 'Чтение', check: 'Другое' };
  const frequencyNames = { daily: 'Каждый день', weekdays: 'По дням недели', interval: 'Каждые N дней', once: 'Однократно' };
  const days = ['Пн', 'Вт', 'Ср', 'Чт', 'Пт', 'Сб', 'Вс'];
  function el(tag, className, text) {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (text !== undefined && text !== null) node.textContent = String(text);
    return node;
  }
  function icon(name, size = 24) {
    const svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
    svg.setAttribute('viewBox', '0 0 24 24');
    svg.setAttribute('width', String(size)); svg.setAttribute('height', String(size));
    svg.setAttribute('fill', 'none'); svg.setAttribute('stroke', 'currentColor');
    svg.setAttribute('stroke-width', '1.8'); svg.setAttribute('stroke-linecap', 'round'); svg.setAttribute('stroke-linejoin', 'round');
    svg.setAttribute('aria-hidden', 'true');
    svg.innerHTML = paths[name] || paths.check;
    return svg;
  }
  function button(text, callback, className = 'habit-button') {
    const node = el('button', className, text);
    node.type = 'button'; node.addEventListener('click', callback); return node;
  }
  function addDays(value, count) {
    const date = new Date(value + 'T12:00:00Z');
    date.setUTCDate(date.getUTCDate() + count);
    return date.toISOString().slice(0, 10);
  }
  function dateLabel(value, options = { day: 'numeric', month: 'long' }) {
    return value ? new Intl.DateTimeFormat('ru-RU', { timeZone: 'UTC', ...options }).format(new Date(value + 'T12:00:00Z')) : '';
  }
  function frequencyLabel(rule = {}) {
    if (rule.type === 'weekdays') return (rule.weekdays || []).map(day => days[day]).join(', ') || frequencyNames.weekdays;
    if (rule.type === 'interval') return 'Каждые ' + (rule.interval_days || 1) + ' дн.';
    return frequencyNames[rule.type] || frequencyNames.daily;
  }
  function requestId() {
    if (crypto.randomUUID) return crypto.randomUUID();
    const bytes = crypto.getRandomValues(new Uint8Array(16));
    bytes[6] = (bytes[6] & 15) | 64; bytes[8] = (bytes[8] & 63) | 128;
    const hex = Array.from(bytes, byte => byte.toString(16).padStart(2, '0')).join('');
    return hex.slice(0, 8) + '-' + hex.slice(8, 12) + '-' + hex.slice(12, 16) + '-' + hex.slice(16, 20) + '-' + hex.slice(20);
  }
  function dialog(title, content) {
    const root = el('dialog', 'habit-dialog');
    const heading = el('div', 'habit-dialog__heading');
    const label = el('h2', '', title);
    label.id = 'habit-dialog-title-' + requestId();
    root.setAttribute('aria-labelledby', label.id);
    const close = button('×', () => root.close(), 'habit-dialog__close');
    close.setAttribute('aria-label', 'Закрыть');
    heading.append(label, close);
    root.append(heading, content);
    const previous = document.activeElement;
    document.body.append(root);
    root.addEventListener('close', () => {
      root.remove();
      if (previous?.isConnected) previous.focus({ preventScroll: true });
    }, { once: true });
    root.showModal();
    return root;
  }
  function dateField(parent, label, value, optional, today) {
    const field = el('div', 'habit-field');
    const caption = el('span', '', label);
    const control = el('div', 'habit-date-control');
    const stored = el('input'); stored.type = 'hidden'; stored.value = value || '';
    const choose = button('', () => pickDate(stored.value || today, selected => {
      stored.value = selected; update();
    }), 'habit-button habit-button--quiet habit-date-trigger');
    choose.setAttribute('aria-label', label);
    const clear = button('Очистить', () => { stored.value = ''; update(); }, 'habit-button habit-button--quiet');
    function update() {
      choose.textContent = stored.value ? dateLabel(stored.value, { day: 'numeric', month: 'long', year: 'numeric' }) : 'Выбрать дату';
      clear.hidden = !stored.value;
    }
    control.append(stored, choose);
    if (optional) control.append(clear);
    field.append(caption, control); parent.append(field); update();
    return stored;
  }
  function pickDate(initial, select) {
    const content = el('div', 'habit-picker');
    let selected = initial;
    let month = new Date(initial + 'T12:00:00Z'); month.setUTCDate(1);
    let modal;
    function render() {
      content.replaceChildren();
      const nav = el('div', 'habit-week__nav');
      function move(amount) { month.setUTCMonth(month.getUTCMonth() + amount); render(); }
      const prev = button('‹', () => move(-1), 'habit-arrow'); prev.setAttribute('aria-label', 'Предыдущий месяц');
      const next = button('›', () => move(1), 'habit-arrow'); next.setAttribute('aria-label', 'Следующий месяц');
      nav.append(prev, el('strong', '', dateLabel(month.toISOString().slice(0, 10), { month: 'long', year: 'numeric' })), next);
      const grid = el('div', 'habit-picker__grid');
      for (const day of days) grid.append(el('span', '', day));
      for (let offset = (month.getUTCDay() + 6) % 7; offset > 0; offset--) grid.append(el('span'));
      const last = new Date(Date.UTC(month.getUTCFullYear(), month.getUTCMonth() + 1, 0)).getUTCDate();
      for (let day = 1; day <= last; day++) {
        const date = new Date(Date.UTC(month.getUTCFullYear(), month.getUTCMonth(), day, 12)).toISOString().slice(0, 10);
        const item = button(String(day), () => { selected = date; select(selected); modal.close(); }, 'habit-day-choice');
        item.setAttribute('aria-label', dateLabel(date, { day: 'numeric', month: 'long', year: 'numeric' }));
        item.setAttribute('aria-pressed', String(date === selected)); grid.append(item);
      }
      content.append(nav, grid);
    }
    render(); modal = dialog('Выберите дату', content);
  }
  function form(initial, today, save, close) {
    const rule = initial?.frequency || {};
    const form = el('form', 'habit-form');
    const body = el('div', 'habit-form__body');
    const field = (label, control) => {
      const wrapper = el('label', 'habit-field');
      wrapper.append(el('span', '', label), control); body.append(wrapper); return control;
    };
    const input = (type, value, attrs = {}) => {
      const node = el('input', 'habit-input'); node.type = type; node.value = value || '';
      for (const [key, val] of Object.entries(attrs)) node.setAttribute(key, val);
      return node;
    };
    const name = field('Название', input('text', initial?.name, { required: '', maxlength: '100' }));
    const description = el('textarea', 'habit-input'); description.rows = 3; description.maxLength = 1000; description.value = initial?.description || '';
    field('Описание (необязательно)', description);
    const goal = field('Количество выполнений в день', input('number', String(initial?.latest_daily_goal ?? initial?.daily_goal ?? 1), { required: '', min: '1', max: '99', step: '1', inputmode: 'numeric' }));
    if (initial?.goal_effective_on) body.append(el('p', 'habit-muted', 'Новая цель действует с ' + dateLabel(initial.goal_effective_on, { day: 'numeric', month: 'long', year: 'numeric' }) + '.'));
    const icons = el('fieldset', 'habit-icon-picker'); icons.append(el('legend', '', 'Иконка'));
    const iconOptions = el('div', 'habit-icon-options'); let selectedIcon = initial?.icon || 'check';
    for (const [key, label] of Object.entries(iconNames)) {
      const choice = button('', () => {
        selectedIcon = key;
        for (const item of iconOptions.children) item.setAttribute('aria-pressed', String(item.dataset.icon === key));
      }, 'habit-icon-choice');
      choice.dataset.icon = key; choice.setAttribute('aria-label', label);
      choice.setAttribute('aria-pressed', String(selectedIcon === key)); choice.append(icon(key)); iconOptions.append(choice);
    }
    icons.append(iconOptions); body.append(icons);
    const frequency = el('select', 'habit-input');
    for (const [key, label] of Object.entries(frequencyNames)) frequency.append(new Option(label, key));
    frequency.value = rule.type || 'daily'; field('Периодичность', frequency);
    if (initial) body.append(el('p', 'habit-muted', 'Изменения расписания действуют со следующего дня.'));
    const weekdayField = el('fieldset', 'habit-weekdays'); weekdayField.append(el('legend', '', 'Дни недели'));
    const weekdayOptions = el('div', 'habit-weekday-options');
    const selectedDays = new Set(rule.weekdays || []);
    days.forEach((day, index) => {
      const choice = button(day, () => {
        if (selectedDays.has(index)) selectedDays.delete(index); else selectedDays.add(index);
        choice.setAttribute('aria-pressed', String(selectedDays.has(index)));
      }, 'habit-day-choice');
      choice.setAttribute('aria-pressed', String(selectedDays.has(index))); weekdayOptions.append(choice);
    });
    weekdayField.append(weekdayOptions); body.append(weekdayField);
    const interval = field('Интервал в днях', input('number', String(rule.interval_days || 2), { min: '1', max: '2147483647', step: '1' }));
    const intervalField = interval.parentElement;
    const start = dateField(body, 'Дата начала', rule.start_date || today, false, today);
    const end = dateField(body, 'Дата окончания (необязательно)', rule.end_date, true, today);
    function updateType() {
      weekdayField.hidden = frequency.value !== 'weekdays';
      intervalField.hidden = frequency.value !== 'interval';
      end.closest('.habit-field').hidden = frequency.value === 'once';
      interval.disabled = frequency.value !== 'interval';
    }
    frequency.addEventListener('change', updateType); updateType();
    const error = el('p', 'habit-form__error'); error.setAttribute('role', 'alert'); body.append(error);
    const actions = el('div', 'habit-form__actions');
    const cancel = button('Отмена', close, 'habit-button habit-button--quiet');
    const submit = el('button', 'habit-button habit-button--primary', 'Сохранить'); submit.type = 'submit';
    actions.append(cancel, submit); form.append(body, actions);
    const id = requestId(); let pending = false;
    form.addEventListener('submit', async event => {
      event.preventDefault(); if (pending) return;
      error.textContent = '';
      if (!name.value.trim()) { error.textContent = 'Укажите название привычки.'; return; }
      if (!start.value) { error.textContent = 'Выберите дату начала.'; return; }
      if (frequency.value === 'weekdays' && !selectedDays.size) { error.textContent = 'Выберите хотя бы один день недели.'; return; }
      if (end.value && end.value < start.value && frequency.value !== 'once') { error.textContent = 'Дата окончания должна быть не раньше даты начала.'; return; }
      const payload = { name: name.value.trim(), description: description.value.trim(), icon: selectedIcon, daily_goal: Number(goal.value),
        frequency: { type: frequency.value, weekdays: frequency.value === 'weekdays' ? [...selectedDays].sort((a,b) => a-b) : [],
          interval_days: frequency.value === 'interval' ? Number(interval.value) : null,
          start_date: start.value, end_date: frequency.value === 'once' ? null : (end.value || null) } };
      if (!initial) payload.request_id = id;
      pending = true; submit.disabled = true; cancel.disabled = true; submit.setAttribute('aria-busy', 'true');
      try { await save(payload); }
      catch (failure) { error.textContent = failure.message || 'Не удалось сохранить привычку.'; }
      finally { pending = false; submit.disabled = false; cancel.disabled = false; submit.removeAttribute('aria-busy'); }
    });
    return form;
  }
  function editDialog(initial, today, save, title) {
    let modal;
    const editor = form(initial, today, async payload => { await save(payload); modal.close(); }, () => modal.close());
    modal = dialog(title || (initial ? 'Редактировать привычку' : 'Новая привычка'), editor);
    return modal;
  }
  function activityCalendar(data, period) {
    const calendar = el('section', 'habit-activity-calendar');
    const records = new Map((data.activity || []).map(day => [day.date, day]));
    const today = data.today;
    if (!today) return calendar;
    const first = period === 'all' ? ([...records.keys()].sort()[0] || today) : addDays(today, -(Number(period) - 1));
    let month = new Date(today.slice(0, 7) + '-01T12:00:00Z');
    const firstMonth = first.slice(0, 7), lastMonth = today.slice(0, 7);
    function draw() {
      calendar.replaceChildren();
      const nav = el('div', 'habit-week__nav');
      const prev = button('‹', () => move(-1), 'habit-arrow'); prev.setAttribute('aria-label', 'Предыдущий месяц');
      const next = button('›', () => move(1), 'habit-arrow'); next.setAttribute('aria-label', 'Следующий месяц');
      const key = month.toISOString().slice(0, 7);
      prev.disabled = key <= firstMonth; next.disabled = key >= lastMonth;
      nav.append(prev, el('strong', '', dateLabel(key + '-01', { month: 'long', year: 'numeric' })), next);
      const grid = el('div', 'habit-activity');
      for (const day of days) grid.append(el('span', 'habit-activity__weekday', day));
      for (let offset = (month.getUTCDay() + 6) % 7; offset > 0; offset--) grid.append(el('span'));
      const last = new Date(Date.UTC(month.getUTCFullYear(), month.getUTCMonth() + 1, 0)).getUTCDate();
      for (let day = 1; day <= last; day++) {
        const date = key + '-' + String(day).padStart(2, '0'), record = records.get(date);
        const kind = !record ? '' : record.completed === record.scheduled ? ' is-complete' : record.missed ? ' is-missed' : ' is-planned';
        const item = el('span', 'habit-activity__day' + kind + (date < first || date > today ? ' is-outside' : ''), day);
        const label = dateLabel(date, { day: 'numeric', month: 'long', year: 'numeric' }) + (record
          ? ': выполнено ' + record.completed + ' из ' + record.scheduled + ', пропущено ' + record.missed : ': нет запланированных привычек');
        item.title = label; item.setAttribute('aria-label', label); grid.append(item);
      }
      calendar.append(nav, grid);
      const legend = el('div', 'habit-activity-legend');
      for (const [kind, label] of [['is-complete', 'Выполнено'], ['is-missed', 'Есть пропуски'], ['is-planned', 'Запланировано']]) {
        const entry = el('span', kind, label); legend.append(entry);
      }
      calendar.append(legend);
    }
    function move(amount) { month.setUTCMonth(month.getUTCMonth() + amount); draw(); }
    draw(); return calendar;
  }
  function statsView(data, onPeriod, period) {
    const root = el('section', 'habit-stats');
    const tabs = el('div', 'habit-period'); tabs.setAttribute('role', 'group'); tabs.setAttribute('aria-label', 'Период статистики');
    for (const [value, label] of [['7','7 дней'], ['30','30 дней'], ['all','Весь период']]) {
      const choice = button(label, () => onPeriod(value), 'habit-button habit-button--quiet');
      choice.setAttribute('aria-pressed', String(period === value)); tabs.append(choice);
    }
    root.append(tabs);
    const summary = data.summary || {};
    const metrics = el('div', 'habit-metrics');
    for (const [label, value] of [['Выполнение', (summary.percent ?? 0) + '%'], ['Выполнено', summary.completed || 0],
      ['Пропущено', summary.missed || 0], ['Текущая серия', summary.current_streak || 0], ['Лучшая серия', summary.best_streak || 0]]) {
      const item = el('div', 'habit-metric'); item.append(el('span', '', label), el('strong', '', value)); metrics.append(item);
    }
    if (summary.performed != null && summary.planned != null) {
      const item = el('div', 'habit-metric');
      item.append(el('span', '', 'Отметки'), el('strong', '', summary.performed + ' из ' + summary.planned)); metrics.append(item);
    }
    root.append(metrics, el('h3', '', 'Активность'));
    root.append(activityCalendar(data, period));
    root.append(el('h3', '', 'История привычек'));
    for (const habit of data.habits || []) {
      const details = el('details', 'habit-history');
      details.append(el('summary', '', habit.name));
      const list = el('div', 'habit-history__list');
      for (const mark of [...(habit.history || [])].reverse()) {
        const row = el('div', 'habit-history__row');
        row.append(el('span', '', dateLabel(mark.date, { day: 'numeric', month: 'short', year: 'numeric' })),
          el('span', mark.completed ? 'habit-history__done' : '', (mark.daily_goal || 1) > 1
            ? (mark.count || 0) + ' из ' + mark.daily_goal : mark.completed ? 'Выполнено' : 'Не выполнено'));
        list.append(row);
      }
      if (!list.children.length) list.append(el('p', 'habit-muted', 'Отметок пока нет.'));
      details.append(list); root.append(details);
    }
    return root;
  }
  window.HabitComponents = { el, icon, button, addDays, dateLabel, frequencyLabel, editDialog, dialog, statsView, iconNames };
})();
