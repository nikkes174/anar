(() => {
  const ui = window.HabitComponents;
  const { el, icon, button, addDays, dateLabel, frequencyLabel } = ui;
  const state = { date: '', today: '', data: null, view: 'today', period: '7', stats: null, error: '', loading: false };
  let host, api, sequence = 0;
  const pending = new Map();
  function redraw() {
    if (!host?.isConnected) return;
    host.replaceChildren();
    const heading = el('div', 'habit-heading');
    const add = button('Добавить', () => edit(), 'habit-button habit-button--primary'); add.disabled = !state.data;
    heading.append(el('h1', '', 'Мои привычки'), add);
    host.append(heading);
    const tabs = el('div', 'habit-period');
    for (const [key, label] of [['today', 'По дням'], ['stats', 'Статистика'], ['manage', 'Все привычки']]) {
      const item = button(label, () => {
        state.view = key; state.error = '';
        if (key === 'stats') void loadStats();
        else if (state.loading || !state.data || state.data.date !== state.date) void load();
        else redraw();
      }, 'habit-button habit-button--quiet');
      item.setAttribute('aria-pressed', String(state.view === key)); tabs.append(item);
    }
    host.append(tabs);
    if (state.error) {
      const error = el('p', 'habit-error', state.error); error.setAttribute('role', 'alert'); host.append(error);
    }
    if (state.loading) {
      const loader = el('dna-loader'); loader.setAttribute('data-surface', 'miniapp'); loader.setAttribute('size', 'medium'); loader.setAttribute('aria-label', 'Загрузка привычек'); host.append(loader); return;
    }
    if (state.view === 'stats') {
      if (state.stats) host.append(ui.statsView(state.stats, period => { state.period = period; void loadStats(); }, state.period));
      else if (state.error) host.append(button('Повторить', () => void loadStats(), 'habit-button habit-button--quiet'));
      return;
    }
    const data = state.data;
    if (!data || data.date !== state.date) {
      if (state.today) host.append(todayButton());
      host.append(button('Повторить', () => void load(), 'habit-button habit-button--quiet')); return;
    }
    if (state.view === 'manage') {
      const activeHabits = data.habits.filter(habit => !habit.archived);
      if (!activeHabits.length) host.append(empty('Привычек пока нет.', true));
      for (const habit of activeHabits) host.append(card(habit, true));
      return;
    }
    const week = el('section', 'habit-week');
    const nav = el('div', 'habit-week__nav');
    nav.append(button('‹', () => moveWeek(-1), 'habit-arrow'), el('strong', '', dateLabel(state.date, { month: 'long', year: 'numeric' })),
      button('›', () => moveWeek(1), 'habit-arrow'));
    nav.firstChild.setAttribute('aria-label', 'Предыдущая неделя'); nav.lastChild.setAttribute('aria-label', 'Следующая неделя');
    nav.append(todayButton());
    const strip = el('div', 'habit-week__strip');
    const weekdays = ['Пн', 'Вт', 'Ср', 'Чт', 'Пт', 'Сб', 'Вс'];
    for (const [index, day] of (data.week || []).entries()) {
      const item = button('', () => { state.date = day.date; void load(); }, 'habit-week__day');
      item.setAttribute('aria-pressed', String(day.date === state.date));
      item.setAttribute('aria-label', dateLabel(day.date, { weekday: 'long', day: 'numeric', month: 'long' }));
      if (day.date === data.today) item.setAttribute('aria-current', 'date');
      item.append(el('span', '', weekdays[index] || ''), el('strong', '', Number(day.date.slice(-2))));
      const dot = el('span', 'habit-week__dot' + (day.scheduled && day.completed === day.scheduled ? ' is-complete' : day.scheduled ? ' is-planned' : ''));
      item.append(dot); strip.append(item);
    }
    week.append(nav, strip); host.append(week);
    // The API keeps an archived habit scheduled on its last day when it has
    // marks. Keep those marks in progress even when its card is hidden today.
    const planned = data.habits.filter(habit => habit.scheduled);
    const scheduled = planned.filter(habit => !habit.archived || state.date < data.today);
    const done = planned.filter(habit => habit.completed).length;
    const goal = planned.reduce((total, habit) => total + (habit.daily_goal || 1), 0);
    const count = planned.reduce((total, habit) => total + Math.min(habit.daily_goal || 1, Math.max(0, habit.count || 0)), 0);
    const progress = el('section', 'habit-progress');
    progress.append(el('h2', '', dateLabel(state.date, { weekday: 'long', day: 'numeric', month: 'long' })),
      el('p', '', 'Выполнено ' + done + ' из ' + planned.length));
    if (planned.some(habit => habit.daily_goal > 1)) progress.append(el('p', '', 'Отметки ' + count + ' из ' + goal));
    const bar = el('div', 'habit-progress__bar');
    bar.setAttribute('role', 'progressbar'); bar.setAttribute('aria-label', 'Выполнение за день');
    bar.setAttribute('aria-valuemin', '0'); bar.setAttribute('aria-valuemax', String(goal || 1)); bar.setAttribute('aria-valuenow', String(count));
    const fill = el('span'); fill.style.width = (goal ? count / goal * 100 : 0) + '%'; bar.append(fill); progress.append(bar);
    if (planned.length && done === planned.length) progress.append(el('p', 'habit-success', 'Все привычки выполнены'));
    host.append(progress);
    if (!planned.length) host.append(empty(data.habits.length ? 'На этот день ничего не запланировано.' : 'Привычек пока нет.', !data.habits.length));
    for (const habit of scheduled) host.append(card(habit, false));
  }
  function todayButton() {
    const item = button('Сегодня', () => {
      if (!state.today) return;
      // Ask the server for today again in case midnight passed while the app was open.
      state.date = ''; void load();
    }, 'habit-button habit-button--quiet');
    item.disabled = !state.today;
    return item;
  }
  function empty(message, add) {
    const block = el('div', 'habit-empty'); block.append(el('p', '', message));
    if (add) block.append(button('Создать привычку', () => edit(), 'habit-button habit-button--primary'));
    return block;
  }
  function card(habit, manage) {
    const item = el('article', 'habit-card' + (manage ? ' habit-card--manage' : '') + (habit.completed ? ' is-complete' : ''));
    const symbol = el('span', 'habit-card__icon'); symbol.append(icon(habit.icon));
    const info = el('div', 'habit-card__info');
    info.append(el('strong', '', habit.name), el('span', '', frequencyLabel(manage ? habit.frequency : (habit.display_frequency || habit.frequency))),
      el('span', '', habit.source === 'doctor' ? 'Назначено специалистом' : 'Моя привычка'));
    if (habit.archived) info.append(el('span', '', 'В архиве'));
    else if (manage && habit.status === 'scheduled') info.append(el('span', '', 'Запланирована'));
    else if (manage && habit.status === 'completed') info.append(el('span', '', 'Завершена'));
    item.append(symbol, info);
    if (!manage && !habit.archived && state.date <= state.data.today) {
      const goal = habit.daily_goal || 1;
      if (goal > 1) {
        const count = Math.min(goal, Math.max(0, habit.count || 0));
        const controls = el('div', 'habit-count');
        const minus = button('−', () => mark(habit, -1), 'habit-button habit-button--quiet');
        const plus = button('+', () => mark(habit, 1), 'habit-button habit-button--quiet');
        minus.disabled = count === 0; plus.disabled = count === goal;
        minus.setAttribute('aria-label', 'Уменьшить число выполнений: ' + habit.name);
        plus.setAttribute('aria-label', 'Увеличить число выполнений: ' + habit.name);
        controls.append(minus, el('strong', '', count + ' из ' + goal), plus);
        const progress = el('div', 'habit-count-progress');
        const bar = el('div', 'habit-progress__bar');
        bar.setAttribute('role', 'progressbar'); bar.setAttribute('aria-label', habit.name);
        bar.setAttribute('aria-valuemin', '0'); bar.setAttribute('aria-valuemax', String(goal)); bar.setAttribute('aria-valuenow', String(count));
        const fill = el('span'); fill.style.width = (count / goal * 100) + '%'; bar.append(fill);
        progress.append(controls, bar, el('span', '', Math.round(count / goal * 100) + '%'));
        item.append(progress);
      } else {
      const check = button('', () => mark(habit, habit.completed ? -1 : 1), 'habit-check');
      check.setAttribute('aria-label', (habit.completed ? 'Отменить отметку: ' : 'Выполнить: ') + habit.name);
      check.setAttribute('aria-pressed', String(Boolean(habit.completed)));
      check.disabled = pending.has(habit.id + '/' + state.date);
      if (habit.completed) check.append(icon('check'));
      item.append(check);
      }
    }
    if (habit.description?.trim()) {
      const description = habit.description.trim();
      const block = el('div', 'habit-card__description');
      if (description.length > 140 || description.includes('\n')) {
        const compact = description.replace(/\s+/g, ' ');
        const preview = compact.length > 140
          ? compact.slice(0, 140).replace(/\s+\S*$/, '').trimEnd().replace(/[.,;:!?]+$/, '') + '…' : compact;
        const excerpt = el('p', '', preview);
        const details = el('details', 'habit-description-details');
        const summary = el('summary', '', 'Читать полностью');
        details.append(summary, el('p', '', description));
        details.addEventListener('toggle', () => {
          excerpt.hidden = details.open;
          summary.textContent = details.open ? 'Свернуть' : 'Читать полностью';
        });
        block.append(excerpt, details);
      } else block.append(el('p', '', description));
      item.append(block);
    }
    if (manage) {
      const actions = el('div', 'habit-card__actions');
      if (habit.can_edit && !habit.archived) {
        const action = (name, label, callback) => {
          const control = button('', callback, 'habit-card__action');
          control.setAttribute('aria-label', label + ': ' + habit.name);
          control.title = label;
          control.append(icon(name, 20));
          return control;
        };
        actions.append(action('edit', 'Изменить привычку', () => edit(habit)),
          action('trash', 'Удалить привычку', () => archive(habit)));
        item.append(actions);
      }
    }
    return item;
  }
  function moveWeek(amount) {
    if (!state.date) return;
    state.date = addDays(state.date, amount * 7); void load();
  }
  async function load(preserveError = false) {
    const id = ++sequence;
    const requested = state.date;
    if (state.data?.date !== requested) state.data = null;
    state.loading = true; if (!preserveError) state.error = ''; redraw();
    try {
      const result = await api('/api/miniapp/habits' + (requested ? '?date=' + encodeURIComponent(requested) : ''));
      if (id !== sequence) return;
      if (requested && result.date !== requested) throw new Error('Не удалось загрузить выбранную дату.');
      state.data = result; state.today = result.today; state.date = result.date || result.today;
    } catch (error) { if (id === sequence) state.error = error.message || 'Не удалось загрузить привычки.'; }
    finally { if (id === sequence) { state.loading = false; redraw(); } }
  }
  async function loadStats() {
    const id = ++sequence; state.loading = true; state.error = ''; state.stats = null; redraw();
    try {
      const result = await api('/api/miniapp/habits/stats?period=' + state.period);
      if (id === sequence) state.stats = result;
    } catch (error) { if (id === sequence) state.error = error.message || 'Не удалось загрузить статистику.'; }
    finally { if (id === sequence) { state.loading = false; redraw(); } }
  }
  function mark(habit, delta) {
    if (state.loading || !state.data || state.data.date !== state.date || !state.data.habits.includes(habit)) return;
    const date = state.date, key = habit.id + '/' + date;
    const goal = habit.daily_goal || 1;
    const before = habit.completed, count = habit.count ?? (before ? 1 : 0);
    if (count + delta < 0 || count + delta > goal) return;
    let queue = pending.get(key);
    if (!queue) { queue = []; pending.set(key, queue); }
    queue.push(delta); state.error = '';
    habit.count = count + delta; habit.completed = habit.count >= goal;
    const day = state.data.week.find(item => item.date === date);
    if (day && before !== habit.completed) day.completed += habit.completed ? 1 : -1;
    redraw();
    if (queue.length === 1) void flush(key, queue, habit.id, date, goal);
  }
  async function flush(key, queue, id, date, goal) {
    try {
      while (queue.length) {
        const delta = queue[0];
        await api('/api/miniapp/habits/' + encodeURIComponent(id) + '/marks/' + date,
          { method: 'PUT', body: goal > 1 ? { delta } : { completed: delta > 0 } });
        queue.shift();
      }
    } catch (error) {
      if (state.date === date) state.error = error.message || 'Не удалось сохранить отметку.';
    } finally {
      pending.delete(key);
      if (!pending.size && host?.isConnected) {
        if (state.view === 'stats') void loadStats(); else void load(true);
      }
    }
  }
  function edit(habit) {
    ui.editDialog(habit, state.data?.today || state.date, async payload => {
      await api('/api/miniapp/habits' + (habit ? '/' + encodeURIComponent(habit.id) : ''),
        { method: habit ? 'PATCH' : 'POST', body: payload });
      state.data = null; state.stats = null; await load();
    });
  }
  function archive(habit) {
    const content = el('div', 'habit-confirm');
    content.append(el('p', '', 'История выполнения сохранится.'));
    let modal;
    const error = el('p', 'habit-error'); error.setAttribute('role', 'alert');
    const actions = el('div', 'habit-form__actions');
    const cancel = button('Отмена', () => modal.close(), 'habit-button habit-button--quiet');
    const confirm = button('Удалить', async () => {
      confirm.disabled = true; cancel.disabled = true; error.textContent = '';
      try {
        await api('/api/miniapp/habits/' + encodeURIComponent(habit.id) + '/archive', { method: 'POST' });
        state.data = null; state.stats = null; modal.close(); await load();
      } catch (failure) { error.textContent = failure.message; }
      finally { confirm.disabled = false; cancel.disabled = false; }
    }, 'habit-button habit-button--primary');
    actions.append(cancel, confirm); content.append(error, actions); modal = ui.dialog('Удалить привычку?', content);
  }
  function mount(target, request) {
    host = target; api = request;
    if (state.view === 'stats') void loadStats(); else void load();
  }
  window.ClientHabitTracker = { mount };
})();
