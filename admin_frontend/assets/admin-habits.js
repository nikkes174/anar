(() => {
  const ui = window.HabitComponents;
  const { el, icon, button, frequencyLabel } = ui;
  let api, listSequence = 0, listOffset = 0, activeQuery = "";
  let summaryRevision = 0, summaryRequest = 0;
  let listReady = false, listLoading = false, refreshingEligibility = false, openListClientId = null;
  const summaryCards = new Map(), dirtySummaries = new Set();
  const states = new WeakMap();
  function clientState(host, id, name) {
    const state = { id, name, date: '', data: null, stats: null, period: '7', source: 'all', status: 'active', sequence: 0, loading: false, error: '' };
    states.set(host, state); return state;
  }
  function render(host, state) {
    if (!host.isConnected || states.get(host) !== state) return;
    host.replaceChildren();
    const head = el('div', 'habit-heading');
    const assign = button('Назначить привычку', () => edit(host, state), 'habit-button habit-button--primary'); assign.disabled = !state.data || state.loading;
    head.append(el('h2', '', state.name ? 'Привычки · ' + state.name : 'Привычки клиента'), assign);
    host.append(head);
    const tabs = el('div', 'habit-period');
    for (const [key, label] of [['list','Привычки'], ['stats','Статистика']]) {
      const choice = button(label, () => {
        state.view = key; state.error = ''; state.sequence++;
        if (key === 'stats') void loadStats(host, state); else void load(host, state);
      }, 'habit-button habit-button--quiet');
      choice.setAttribute('aria-pressed', String((state.view || 'list') === key)); tabs.append(choice);
    }
    host.append(tabs);
    if (state.error) { const error = el('p', 'habit-error', state.error); error.setAttribute('role', 'alert'); host.append(error); }
    if (state.loading) {
      const loader = el('dna-loader'); loader.setAttribute('data-surface', 'admin'); loader.setAttribute('size', 'medium');
      loader.setAttribute('aria-label', 'Загрузка привычек'); host.append(loader); return;
    }
    if (state.view === 'stats') {
      if (state.stats) host.append(ui.statsView(state.stats, period => { state.period = period; void loadStats(host, state); }, state.period));
      else host.append(button('Повторить', () => void loadStats(host, state)));
      return;
    }
    if (!state.data) { host.append(button('Повторить', () => void load(host, state))); return; }
    const filters = el('div', 'habit-filters');
    function filter(label, values, selected, onChange) {
      const wrapper = el('label', 'habit-field'); wrapper.append(el('span', '', label));
      const select = el('select', 'habit-input');
      for (const [value, text] of values) select.append(new Option(text, value));
      select.value = selected; select.addEventListener('change', () => { onChange(select.value); render(host, state); });
      wrapper.append(select); filters.append(wrapper);
    }
    filter('Источник', [['all','Все'], ['self','Моя привычка'], ['doctor','Назначено специалистом']], state.source, value => { state.source = value; });
    filter('Статус', [['active','Активные'], ['scheduled','Запланированные'], ['completed','Завершённые'],
      ['archived','Архив'], ['all','Все']], state.status, value => { state.status = value; });
    host.append(filters);
    const items = state.data.habits.filter(habit => (state.source === 'all' || habit.source === state.source)
      && (state.status === 'all' || habit.status === state.status));
    if (!items.length) host.append(el('p', 'habit-empty', 'Привычек по выбранным фильтрам нет.'));
    for (const habit of items) {
      const card = el('article', 'habit-card');
      const symbol = el('span', 'habit-card__icon'); symbol.append(icon(habit.icon));
      const info = el('div', 'habit-card__info');
      info.append(el('strong', '', habit.name), el('span', '', frequencyLabel(habit.frequency)),
        el('span', '', habit.source === 'doctor' ? 'Назначено специалистом' : 'Моя привычка'));
      if ((habit.daily_goal || 1) > 1) info.append(el('span', '', 'Сегодня: ' + (habit.count || 0) + ' из ' + habit.daily_goal));
      if (habit.archived) info.append(el('span', '', 'В архиве'));
      else if (habit.status === 'scheduled') info.append(el('span', '', 'Запланирована'));
      else if (habit.status === 'completed') info.append(el('span', '', 'Завершена'));
      if (habit.description) info.append(el('span', '', habit.description));
      card.append(symbol, info);
      const actions = el('div', 'habit-card__actions');
      actions.append(button('История', () => void history(state, habit), 'habit-button habit-button--quiet'));
      if (habit.source === 'doctor' && !habit.archived) {
        actions.append(button('Изменить', () => edit(host, state, habit), 'habit-button habit-button--quiet'),
          button('Архивировать', () => archive(host, state, habit), 'habit-button habit-button--quiet'));
      }
      card.append(actions); host.append(card);
    }
  }
  const endpoint = state => '/clients/' + encodeURIComponent(state.id) + '/habits';
  async function load(host, state) {
    const seq = ++state.sequence; state.loading = true; state.error = ''; render(host, state);
    try {
      const data = await api(endpoint(state) + (state.date ? '?date=' + encodeURIComponent(state.date) : ''));
      if (seq !== state.sequence) return;
      state.data = data; state.date = data.date;
    } catch (error) { if (seq === state.sequence) state.error = error.message; }
    finally { if (seq === state.sequence) { state.loading = false; render(host, state); } }
  }
  async function loadStats(host, state) {
    const seq = ++state.sequence; state.loading = true; state.error = ''; state.stats = null; render(host, state);
    try {
      const data = await api(endpoint(state) + '/stats?period=' + state.period);
      if (seq === state.sequence) state.stats = data;
    } catch (error) { if (seq === state.sequence) state.error = error.message; }
    finally { if (seq === state.sequence) { state.loading = false; render(host, state); } }
  }
  function refresh(host, state) { return state.view === 'stats' ? loadStats(host, state) : load(host, state); }
  function edit(host, state, habit) {
    ui.editDialog(habit, state.data?.today, async payload => {
      await api(endpoint(state) + (habit ? '/' + encodeURIComponent(habit.id) : ''),
        { method: habit ? 'PATCH' : 'POST', body: payload });
      summaryChanged(state.id);
      await refresh(host, state);
    }, habit ? 'Редактировать привычку' : 'Назначить привычку');
  }
  function archive(host, state, habit) {
    const content = el('div', 'habit-confirm'); content.append(el('p', '', 'История выполнения сохранится.'));
    const error = el('p', 'habit-error'); error.setAttribute('role', 'alert');
    const actions = el('div', 'habit-form__actions');
    let modal;
    const cancel = button('Отмена', () => modal.close(), 'habit-button habit-button--quiet');
    const confirm = button('Архивировать', async () => {
      cancel.disabled = true; confirm.disabled = true; error.textContent = '';
      try {
        await api(endpoint(state) + '/' + encodeURIComponent(habit.id) + '/archive', { method: 'POST' });
        summaryChanged(state.id);
        modal.close(); await refresh(host, state);
      } catch (failure) { error.textContent = failure.message; }
      finally { cancel.disabled = false; confirm.disabled = false; }
    }, 'habit-button habit-button--primary');
    actions.append(cancel, confirm); content.append(error, actions); modal = ui.dialog('Архивировать привычку?', content);
  }
  async function history(state, habit) {
    const content = el('div', 'habit-history-dialog'); content.append(loader('Загрузка истории'));
    ui.dialog(habit.name, content);
    try {
      const data = await api(endpoint(state) + '/stats?period=all&habit_id=' + encodeURIComponent(habit.id));
      content.replaceChildren(ui.statsView(data, () => {}, 'all')); content.querySelector('.habit-period')?.remove();
    } catch (error) { content.replaceChildren(el('p', 'habit-error', error.message)); }
  }
  function loader(label) {
    const item = el('dna-loader'); item.setAttribute('data-surface', 'admin');
    item.setAttribute('size', 'medium'); item.setAttribute('aria-label', label); return item;
  }
  function fillSummary(info, client) {
    const sources = (client.access_sources || []).map(source => ({
      accompaniment: 'Сопровождение', consultation: 'Консультация'
    })[source]).filter(Boolean);
    info.replaceChildren(el('strong', '', client.name),
      el('span', '', 'Доступ: ' + sources.join(', ')),
      el('span', '', 'Активных: ' + client.active_count + ' · Назначено специалистом: ' + client.doctor_count),
      el('span', '', 'За 7 дней: ' + client.progress_7 + '% · За 30 дней: ' + client.progress_30 + '%'));
  }
  function summaryChanged(id) {
    dirtySummaries.add(String(id)); ++summaryRevision;
    void refreshSummaries();
  }
  async function refreshSummaries() {
    const ids = [...dirtySummaries].filter(id => summaryCards.has(id));
    if (!ids.length || !listOffset) return;
    const request = ++summaryRequest, sequence = listSequence, revision = summaryRevision;
    const query = activeQuery, count = listOffset;
    try {
      // Preserve the open tracker and all list pages while refreshing their summaries.
      const pages = [];
      for (let offset = 0; offset < count; offset += 100) {
        const params = new URLSearchParams({ q: query, limit: '100', offset: String(offset) });
        pages.push(await api('/habits/clients?' + params));
      }
      if (request !== summaryRequest || sequence !== listSequence || revision !== summaryRevision) return;
      const clients = new Map(pages.flatMap(page => page.clients || []).map(client => [String(client.id), client]));
      for (const id of ids) {
        const info = summaryCards.get(id), client = clients.get(id);
        if (info && client) { fillSummary(info, client); dirtySummaries.delete(id); }
      }
    } catch (error) {
      if (request !== summaryRequest || sequence !== listSequence) return;
      for (const id of ids) {
        const info = summaryCards.get(id);
        if (!info) continue;
        info.querySelector('[data-summary-error]')?.remove();
        const notice = el('div', 'habit-error'); notice.dataset.summaryError = '';
        notice.append(el('span', '', 'Не удалось обновить сводку. '),
          button('Повторить', () => void refreshSummaries(), 'habit-button habit-button--quiet'));
        info.append(notice);
      }
    }
  }
  function mount(host, id, name = '') {
    host.classList.add('habit-tracker');
    const state = clientState(host, id, name); void load(host, state);
  }
  function attachClient(detail, id) {
    const original = el('div', 'habit-client-summary');
    while (detail.firstChild) original.append(detail.firstChild);
    const tabs = el('div', 'habit-period'); tabs.setAttribute('role', 'group'); tabs.setAttribute('aria-label', 'Раздел карточки клиента');
    const tracker = el('div'); tracker.hidden = true;
    let mounted = false;
    const summaryTab = button('Карточка', () => choose(false), 'habit-button habit-button--quiet');
    const habitsTab = button('Привычки', () => choose(true), 'habit-button habit-button--quiet');
    function choose(habits) {
      original.hidden = habits; tracker.hidden = !habits;
      summaryTab.setAttribute('aria-pressed', String(!habits)); habitsTab.setAttribute('aria-pressed', String(habits));
      if (habits && !mounted) { mounted = true; mount(tracker, id); }
    }
    tabs.append(summaryTab, habitsTab); detail.append(tabs, original, tracker); choose(false);
  }
  function appendClientCard(list, detail, client) {
    const card = el('article', 'habit-card');
    const info = el('div', 'habit-card__info');
    fillSummary(info, client); summaryCards.set(String(client.id), info);
    card.append(info, button('Открыть трекер', () => {
      openListClientId = String(client.id);
      detail.hidden = false; detail.replaceChildren(); mount(detail, client.id, client.name);
      detail.scrollIntoView({ behavior: 'smooth', block: 'start' });
    }, 'habit-button habit-button--quiet'));
    list.append(card);
  }
  function addMore(list) {
    const more = button('Показать ещё', () => void loadList(true), 'habit-button habit-button--quiet');
    more.dataset.habitLoadMore = ''; list.append(more);
  }
  async function loadList(append = false) {
    const form = document.querySelector('[data-habit-client-search]');
    const list = document.querySelector('[data-habit-client-list]');
    const detail = document.querySelector('[data-habit-client-detail]');
    const seq = ++listSequence, revision = summaryRevision;
    listLoading = true;
    if (!append) {
      listReady = false; openListClientId = null;
      listOffset = 0; activeQuery = String(new FormData(form).get('q') || '');
      summaryCards.clear();
      list.replaceChildren(loader('Загрузка списка клиентов')); detail.replaceChildren(); detail.hidden = true;
    } else {
      list.querySelector('[data-habit-load-more]')?.remove();
    }
    const query = new URLSearchParams({ q: activeQuery, limit: '100', offset: String(listOffset) });
    try {
      const data = await api('/habits/clients?' + query);
      if (seq !== listSequence) return;
      if (!append) list.replaceChildren();
      for (const client of data.clients || []) appendClientCard(list, detail, client);
      const count = (data.clients || []).length;
      listOffset += count;
      listReady = true;
      if (!list.children.length) list.append(el('p', 'habit-empty', 'Нет клиентов с доступом к привычкам'));
      if (count === 100) addMore(list);
      if (revision !== summaryRevision || dirtySummaries.size) void refreshSummaries();
    } catch (error) {
      if (seq === listSequence) {
        if (append) {
          list.append(el('p', 'habit-error', error.message));
          const retry = button('Повторить', () => void loadList(true), 'habit-button habit-button--quiet');
          retry.dataset.habitLoadMore = ''; list.append(retry);
        } else list.replaceChildren(el('p', 'habit-error', error.message));
      }
    } finally { if (seq === listSequence) listLoading = false; }
  }
  async function refreshEligibility() {
    const section = document.querySelector('[data-view="habits"]');
    if (!api || document.hidden || !section || section.hidden || !listReady || listLoading || refreshingEligibility) return;
    const sequence = listSequence, revision = summaryRevision, query = activeQuery;
    const count = Math.max(100, Math.ceil(listOffset / 100) * 100);
    refreshingEligibility = true;
    try {
      const clients = [];
      for (let offset = 0; offset < count; offset += 100) {
        const params = new URLSearchParams({ q: query, limit: '100', offset: String(offset) });
        const page = await api('/habits/clients?' + params, { silent: true });
        clients.push(...(page.clients || []));
        if ((page.clients || []).length < 100) break;
      }
      if (sequence !== listSequence || revision !== summaryRevision || section.hidden) return;
      const detail = document.querySelector('[data-habit-client-detail]');
      // A selected client can move to a later page after another client becomes eligible.
      let closeDetail = false;
      if (openListClientId && !clients.some(client => String(client.id) === openListClientId)) {
        const selected = openListClientId;
        const result = await api('/clients/' + encodeURIComponent(selected), { silent: true });
        if (sequence !== listSequence || revision !== summaryRevision || selected !== openListClientId) return;
        closeDetail = !result.has_habit_access;
      }
      if (sequence !== listSequence || revision !== summaryRevision || section.hidden) return;
      if (closeDetail) { openListClientId = null; detail.replaceChildren(); detail.hidden = true; }
      const oldIds = [...summaryCards.keys()];
      const newIds = clients.map(client => String(client.id));
      const list = document.querySelector('[data-habit-client-list]');
      if (oldIds.length !== newIds.length || oldIds.some((id, index) => id !== newIds[index])) {
        list.replaceChildren(); summaryCards.clear();
        for (const client of clients) appendClientCard(list, detail, client);
        if (!clients.length) list.append(el('p', 'habit-empty', 'Нет клиентов с доступом к привычкам'));
        else if (clients.length % 100 === 0) addMore(list);
      } else {
        for (const client of clients) fillSummary(summaryCards.get(String(client.id)), client);
      }
      listOffset = clients.length;
    } catch (_) {
      // A background refresh must not interrupt an open form on network failure.
    } finally { refreshingEligibility = false; }
  }
  function init(options) {
    api = options.api;
    document.querySelector('[data-habit-client-search]')?.addEventListener('submit', event => { event.preventDefault(); void loadList(); });
    document.addEventListener('visibilitychange', () => { if (!document.hidden) void refreshEligibility(); });
    window.setInterval(() => void refreshEligibility(), 60000);
  }
  window.AdminHabits = { init, loadList, attachClient };
})();
