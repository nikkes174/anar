(() => {
  const root = document.getElementById("site-root");
  const path = window.location.pathname.replace(/\/index\.html$/, "").replace(/\/+$/, "") || "/";
  const activePage = new Map([["/", "home"], ["/uslugi", "services"], ["/prajs", "price"], ["/obo-mne", "about"]]).get(path);

  const services = [
    ["Консультация уролога-андролога", "Обсуждение симптомов, истории здоровья и вопросов, с которыми вы пришли. План дальнейших шагов формируется индивидуально.", "consultations", "На первый приём можно взять предыдущие заключения и список лекарств, которые вы принимаете."],
    ["Мужское репродуктивное здоровье", "Консультация по вопросам планирования семьи и мужской фертильности. Объём обследования определяется после беседы.", "mens-health", "Если обследования уже проводились, принесите результаты и заключения, чтобы обсудить их на приёме."],
    ["Здоровье предстательной железы", "Разбор жалоб и результатов ранее выполненных обследований. Тактика зависит от клинической ситуации.", "mens-health", "На приёме можно обсудить, что означают результаты анализов и нужны ли дополнительные исследования."],
    ["Эректильная функция", "Конфиденциальное обсуждение изменений эректильной функции и возможных дальнейших шагов.", "mens-health", "Врач может уточнить, когда появились изменения, как часто они возникают и какие лекарства вы принимаете."],
    ["Мочеиспускание и симптомы нижних мочевых путей", "Оценка симптомов и обсуждение обследований, которые могут быть полезны в конкретном случае.", "mens-health", "К приёму полезно вспомнить, когда начались симптомы и как они изменились со временем."],
    ["Инфекции мочеполовой системы", "Консультация по вопросам диагностики, лечения и профилактики инфекций мочеполовой системы.", "diagnostics", "Если у вас есть результаты анализов и сведения о предыдущем лечении, возьмите их на консультацию."],
    ["Профилактическая консультация", "Плановый разговор о факторах риска, самочувствии и подходящих шагах для заботы о здоровье.", "consultations", "На приёме можно обсудить семейную историю и задать вопросы о профилактических обследованиях."],
    ["Второе мнение по результатам обследования", "Разбор имеющихся заключений и медицинских документов с возможностью обсудить вопросы со специалистом.", "consultations", "Возьмите заключения и рекомендации, по которым хотите получить второе мнение."]
  ];

  const priceGroups = [
    {
      id: "consultations",
      title: "Консультации",
      note: "Формат и продолжительность приёма согласуются при записи.",
      rows: [
        ["Первичная консультация уролога-андролога", "Обсуждение запроса и возможного плана обследования."],
        ["Повторная консультация", "Обсуждение динамики и результатов обследований."],
        ["Второе мнение", "Разбор заключений и ранее полученных рекомендаций."]
      ]
    },
    {
      id: "mens-health",
      title: "Мужское здоровье",
      note: "Перечень обследований определяется по медицинским показаниям.",
      rows: [
        ["Репродуктивное здоровье", "Индивидуальный разбор вопросов планирования семьи."],
        ["Здоровье предстательной железы", "Консультация по жалобам и доступным результатам обследований."],
        ["Нарушения мочеиспускания", "Обсуждение симптомов и дальнейшего диагностического маршрута."],
        ["Эректильная функция", "Конфиденциальная консультация и обсуждение возможных шагов."]
      ]
    },
    {
      id: "diagnostics",
      title: "Диагностический маршрут",
      note: "Назначения делает врач после индивидуальной оценки ситуации.",
      rows: [
        ["Разбор результатов анализов", "По документам, которые пациент приносит на консультацию."],
        ["План дополнительного обследования", "Составляется с учётом жалоб и медицинской истории."],
        ["Контрольная консультация", "Объём обсуждения зависит от запроса и новых данных."]
      ]
    }
  ];

  const pageLinks = [
    ["Услуги", "/uslugi/", "services"],
    ["Прайс", "/prajs/", "price"],
    ["Обо мне", "/obo-mne/", "about"]
  ];

  const arrow = '<span class="pill-button__arrow" aria-hidden="true"></span>';
  const ctaArrow = '<svg class="cta-arrow" viewBox="0 0 32 32" aria-hidden="true" focusable="false"><path d="M9 23 23 9M10 9h13v13" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"></path></svg>';
  const ctaLines = '<span class="cta-animated__line cta-animated__line--top" aria-hidden="true"></span><span class="cta-animated__line cta-animated__line--right" aria-hidden="true"></span><span class="cta-animated__line cta-animated__line--bottom" aria-hidden="true"></span><span class="cta-animated__line cta-animated__line--left" aria-hidden="true"></span>';
  const button = (label, extra = "") => {
    const classes = ["pill-button", extra, "cta-animated"].filter(Boolean).join(" ");
    return `<a class="${classes}" href="#popup:consultation" aria-haspopup="dialog" data-open-form><span class="cta-animated__label">${label}</span>${ctaArrow}${ctaLines}</a>`;
  };

  function header() {
    const links = pageLinks.map(([label, href, key]) => `<a href="${href}" ${activePage === key ? 'aria-current="page"' : ""}>${label}</a>`).join("");
    return `<header class="site-header">
      <a class="wordmark" href="/" aria-label="Анар Сулейманов — главная"><span class="wordmark__first">Анар</span><span class="wordmark__last">Сулейманов</span><span class="wordmark__caption">уролог · андролог</span></a>
      <nav class="desktop-nav liquid-nav" aria-label="Основная навигация"><span class="liquid-nav__lens" aria-hidden="true"><canvas class="liquid-nav__canvas"></canvas></span>${links}</nav>
      ${button("Оставить заявку", "header-cta")}
      <button class="menu-toggle" type="button" aria-label="Открыть меню" aria-expanded="false" aria-controls="mobile-nav"><span class="menu-toggle__lines"></span></button>
      <nav class="mobile-nav" id="mobile-nav" aria-label="Мобильная навигация" inert>${links}${button("Оставить заявку", "mobile-nav__cta")}</nav>
    </header>`;
  }

  function footer() {
    return `<footer class="site-footer"><div class="content footer-grid">
      <div class="footer-brand"><a class="wordmark" href="/" aria-label="На главную"><span class="wordmark__first">Анар</span><span class="wordmark__last">Сулейманов</span><span class="wordmark__caption">уролог · андролог</span></a></div>
      <nav class="footer-links" aria-label="Навигация по сайту"><a href="/">Главная</a>${pageLinks.map(([label, href]) => `<a href="${href}">${label}</a>`).join("")}</nav>
      <div class="footer-booking"><p class="eyebrow">Консультация</p><a class="plain-link" href="#popup:consultation" aria-haspopup="dialog" data-open-form>Оставить заявку</a><p class="footer-note">Врач-уролог-андролог</p></div>
      <p class="footer-note footer-copyright">© 2026 Анар Сулейманов</p>
    </div></footer>`;
  }

  function serviceRows(items) {
    return items.map(([title, description, priceGroup]) => `<article class="preview-row"><h3>${title}</h3><p>${description}</p><a href="/prajs/#${priceGroup}">Уточнить стоимость <span aria-hidden="true">⟶</span></a></article>`).join("");
  }

  function serviceCards() {
    return services.map(([title, description, priceGroup, details]) => `<article class="service-card">
      <h2 class="service-card__title">${title}</h2><p class="service-card__description">${description}</p>
      <details class="service-card__details">
        <summary class="service-card__more" aria-label="Подробнее: ${title}">Подробнее <span aria-hidden="true">⟶</span></summary>
        <p>${details}</p>
        <div class="service-card__links">
          <a class="plain-link" href="/prajs/#${priceGroup}" aria-label="Стоимость: ${title}">Стоимость</a>
          <a class="plain-link" href="#popup:consultation" aria-label="Записаться: ${title}" aria-haspopup="dialog" data-open-form>Записаться</a>
        </div>
      </details>
      <span class="service-card__mark service-card__mark--${priceGroup}" aria-hidden="true"></span>
    </article>`).join("");
  }

  function priceMarkup() {
    return priceGroups.map(group => `<section class="price-group" id="${group.id}" aria-labelledby="${group.id}-title">
      <div class="price-group__header">
        <div><p class="price-group__heading" id="${group.id}-title">${group.title}</p><p class="price-group__note">${group.note}</p></div>
        <p class="price-group__amount"><span class="price-label">Стоимость</span>Уточняется при записи</p>
      </div>
      <ul class="price-list">${group.rows.map(([title, note]) => `<li class="price-row"><div><p class="price-row__title">${title}</p><p>${note}</p></div><p class="price-row__amount"><span class="price-label">Стоимость</span>Уточняется</p></li>`).join("")}</ul>
    </section>`).join("");
  }

  function faq() {
    const questions = [
      ["Как долго длится восстановительный период?", "Срок восстановления зависит от состояния здоровья и вида лечения. На повторном приёме можно обсудить, когда возвращаться к привычным нагрузкам и какие симптомы требуют обращения к врачу. Если у вас есть выписка или рекомендации по восстановлению, возьмите их на консультацию."],
      ["Как проходит первая консультация?", "Сначала врач уточняет, что вас беспокоит, и знакомится с историей здоровья. Дальнейший план обсуждается индивидуально."],
      ["Нужно ли заранее сдавать анализы?", "Если обследования уже проводились, возьмите с собой результаты. Необходимость новых исследований определяется на приёме."]
    ];
    return questions.map(([question, answer], index) => `<article class="faq-item">
      <button class="faq-item__question" type="button" aria-expanded="false" aria-controls="answer-${index}"><span>${question}</span><span class="faq-item__icon" aria-hidden="true"></span></button>
      <div class="faq-item__answer" id="answer-${index}" inert><div><p>${answer}</p></div></div>
    </article>`).join("");
  }

  function home() {
    return `<main id="main-content" tabindex="-1">
      <section class="hero">
        <div class="hero__art" aria-hidden="true"></div>
        <div class="hero__content"><h1 class="hero__name"><span>Анар</span> <span>Сулейманов</span></h1>
          <div class="hero__intro"><p class="hero__subtitle">Врач-уролог-андролог</p><p class="hero__specialty">Консультации по вопросам мужского здоровья</p></div>
          ${button("Записаться на консультацию", "hero__button")}
        </div>
      </section>
      <section class="content stats" aria-label="Подход к консультации">
        <p class="stats__lead">Мужское здоровье — спокойно, внимательно и конфиденциально</p>
        <div class="stat"><span class="stat__value">Приём</span><span class="stat__label">Обсуждение симптомов и вопросов</span></div>
        <div class="stat"><span class="stat__value">Оценка</span><span class="stat__label">Разбор истории здоровья</span></div>
        <div class="stat"><span class="stat__value">План</span><span class="stat__label">Дальнейшие шаги после консультации</span></div>
      </section>
      <section class="section section--black mission"><div class="content">
        <h2 class="section-title">Моя задача — помочь разобраться в вопросах здоровья</h2>
        <div class="mission__grid">
          <article class="mission-item"><p class="mission-item__title">Открытый разговор</p><p>Возможность спокойно обсудить самочувствие и то, что вас тревожит.</p></article>
          <article class="mission-item"><p class="mission-item__title">Деликатность</p><p>Вопросы мужского здоровья требуют уважительного и внимательного отношения.</p></article>
          <article class="mission-item"><p class="mission-item__title">Обоснованный подход</p><p>Решения обсуждаются с учётом симптомов, истории здоровья и результатов обследований.</p></article>
          <article class="mission-item"><p class="mission-item__title">Ясный маршрут</p><p>Вы понимаете, какие шаги предлагаются и зачем они могут быть нужны.</p></article>
        </div>
      </div></section>
      <section class="section section--paper"><div class="content service-preview service-preview--home">
        <h2 class="section-title">Услуги и цены</h2>
        <div class="service-preview__list">${serviceRows(services.slice(0, 3))}<div class="service-preview__links"><a class="pill-button" href="/uslugi/">Все услуги ${arrow}</a><a class="plain-link" href="/prajs/">Посмотреть прайс</a></div></div>
      </div></section>
      <section class="section section--black"><div class="content about-band">
        <div class="abstract-panel" aria-hidden="true"><span class="abstract-panel__mark">А · С</span></div>
        <div class="about-copy"><p class="eyebrow">Обо мне</p><h2>Анар Сулейманов<br>врач-уролог-андролог</h2><p>На консультации важно понять ваш запрос, внимательно обсудить ситуацию и вместе определить дальнейшие шаги.</p><p>Без оценок и лишней спешки — с уважением к личным границам и конфиденциальности.</p><a class="pill-button" href="/obo-mne/">Подробнее об Анаре ${arrow}</a></div>
      </div><div class="content approach-grid">
        <article class="approach-card"><h3>Внимание</h3><p>Каждая консультация строится вокруг конкретного запроса человека.</p></article>
        <article class="approach-card"><h3>Понятность</h3><p>Медицинские решения и дальнейшие шаги обсуждаются простым языком.</p></article>
        <article class="approach-card"><h3>Конфиденциальность</h3><p>Личные вопросы остаются частью доверительного разговора с врачом.</p></article>
      </div></section>
      <section class="section section--paper"><div class="content">
        <h2 class="section-title">Современный подход и внимание к деталям</h2>
        <div class="about-detail"><p class="about-detail__label">Здоровье без неловкости</p><div class="about-detail__text"><p>Обсудить вопрос — первый шаг к тому, чтобы лучше понять своё состояние.</p><p>На приёме можно задать вопросы о симптомах, обследованиях и возможных вариантах действий. Все рекомендации даются после индивидуальной оценки ситуации.</p><p>Если у вас уже есть анализы или заключения, их можно взять с собой.</p></div></div>
      </div></section>
      <section class="section section--black"><div class="content"><div class="diagnostic diagnostic--home">
        <div class="diagnostic__copy"><h2>Диагностика начинается с консультации</h2><p>Обсудите с урологом-андрологом, какие обследования могут понадобиться.</p>${button("Пройти диагностику")}</div>
        <div class="diagnostic__visual" aria-hidden="true"></div>
      </div></div></section>
      <section class="section section--paper"><div class="content">
        <h2 class="section-title">Что полезно знать перед консультацией уролога-андролога</h2>
        <div class="faq-list">${faq()}</div>
        <div class="faq-cta">${button("Задать вопрос", "")}</div>
      </div></section>
      <section class="section section--paper booking-section" id="appointment"><div class="content">
        <div class="booking-card"><form class="booking-card__form" data-booking-form>
          <h2>Запишитесь на первичный приём</h2><p>Укажите телефон и коротко опишите ваш запрос.</p>
          ${formFields("inline")}
        </form><div class="booking-visual" aria-hidden="true"></div></div>
      </div></section>
    </main>`;
  }

  function formFields(prefix) {
    const popup = prefix === "modal";
    return `<div class="form-grid">
      <input class="field" type="text" name="name" aria-label="Имя" placeholder="Имя" autocomplete="name" required>
      ${popup ? '<input class="field" type="email" name="email" aria-label="Почта" placeholder="Почта" autocomplete="email" required>' : ""}
      <div class="field field--phone" role="group" aria-label="Телефон">
        <select name="phoneCountry" aria-label="Код страны" autocomplete="tel-country-code">
          <option value="+7">+7</option>
          <option value="+994">+994</option>
          <option value="+375">+375</option>
          <option value="+66">+66</option>
          <option value="">Другой</option>
        </select>
        <input type="tel" name="phone" aria-label="Номер телефона" placeholder="Номер телефона" autocomplete="tel-national" required>
      </div>
      <textarea class="field field--wide" name="message" aria-label="Сообщение" placeholder="${popup ? "Сообщение" : "Комментарий"}" rows="${popup ? 3 : 2}"></textarea>
    </div>
    <label class="consent"><input type="checkbox" name="consent" required><span>Я понимаю, что форма работает в демонстрационном режиме и данные не отправляются</span></label>
    <button class="form-submit" type="submit">Отправить</button>
    <p class="form-notice" role="status" data-form-notice></p>`;
  }

  function servicesPage() {
    return `<main class="page-main page-services" id="main-content" tabindex="-1"><div class="content"><div class="page-head"><div class="breadcrumbs"><a href="/">Главная</a> &nbsp;/&nbsp; <span>Услуги</span></div><h1 class="display-title">Услуги</h1></div>
      <div class="service-grid">${serviceCards()}</div></div>
      <section class="section section--black"><div class="content"><div class="diagnostic"><div class="diagnostic__copy"><p class="eyebrow">Консультация</p><h2>Обсудите ваш запрос с врачом</h2><p>Подробности и стоимость можно уточнить при записи.</p>${button("Записаться на консультацию", "")}</div><div class="diagnostic__visual" aria-hidden="true"></div></div></div></section>
    </main>`;
  }

  function pricePage() {
    return `<main class="page-main" id="main-content" tabindex="-1"><div class="content"><div class="page-head"><div class="breadcrumbs"><a href="/">Главная</a> &nbsp;/&nbsp; <span>Прайс</span></div><h1 class="display-title">Прайс</h1></div>
      <div class="price-groups">${priceMarkup()}</div>
      <section class="section price-info"><h2 class="section-title">Что входит в консультацию</h2><p>На приёме можно обсудить жалобы, показать результаты обследований и задать вопросы о дальнейших шагах. Стоимость консультации и возможных обследований уточняется отдельно.</p></section></div>
      <section class="section section--black"><div class="content"><div class="diagnostic"><div class="diagnostic__copy"><p class="eyebrow">Запись</p><h2>Уточните стоимость консультации</h2><p>Оставьте заявку, чтобы обсудить формат приёма.</p>${button("Оставить заявку", "")}</div><div class="diagnostic__visual" aria-hidden="true"></div></div></div></section>
    </main>`;
  }

  function aboutPage() {
    return `<main class="page-main" id="main-content" tabindex="-1">
      <section class="content about-hero"><div><p class="eyebrow">Обо мне</p><h1 class="about-hero__title">Анар<br>Сулейманов</h1></div><div class="about-hero__right"><p>Врач-уролог-андролог</p><p class="footer-note">Консультации по вопросам мужского здоровья</p>${button("Записаться на консультацию", "")}</div></section>
      <section class="section section--black"><div class="content"><div class="about-detail"><p class="about-detail__label">Подход к приёму</p><div class="about-detail__text"><p>Внимательный разговор помогает определить, какие вопросы стоит обсудить в первую очередь.</p><p>На консультации можно рассказать о симптомах, задать вопросы и вместе рассмотреть возможные дальнейшие шаги.</p><p>Решения принимаются после индивидуальной оценки ситуации. Готовые анализы и заключения можно взять с собой.</p></div></div>
        <div class="principles"><article class="principle"><span>01</span><h3>Деликатно</h3><p>Уважение к личным границам и конфиденциальности.</p></article><article class="principle"><span>02</span><h3>Внимательно</h3><p>В фокусе — ваш запрос, самочувствие и история здоровья.</p></article><article class="principle"><span>03</span><h3>Понятно</h3><p>Возможные варианты и дальнейший маршрут обсуждаются открыто.</p></article></div>
      </div></section>
      <section class="section"><div class="content"><div class="service-preview"><div><p class="eyebrow">Направления</p><h2 class="section-title">С чем можно обратиться</h2></div><div class="service-preview__list">${serviceRows(services.slice(0, 3))}<p class="footer-note"><a href="/uslugi/">Все услуги ↗</a></p></div></div></div></section>
      <section class="section section--black"><div class="content"><div class="diagnostic"><div class="diagnostic__copy"><p class="eyebrow">Консультация</p><h2>Задайте вопрос врачу</h2>${button("Оставить заявку", "")}</div><div class="diagnostic__visual" aria-hidden="true"></div></div></div></section>
    </main>`;
  }

  const modal = `<dialog class="modal" id="booking-modal" aria-labelledby="dialog-title">
    <div class="modal-closebar"><button type="button" data-close-modal aria-label="Закрыть">×</button></div>
    <button class="dialog-close" type="button" data-close-modal aria-label="Закрыть">×</button>
    <section class="dialog"><h2 class="dialog__title" id="dialog-title" tabindex="-1" autofocus>Оставьте заявку<br>на консультацию</h2><form data-booking-form>${formFields("modal")}</form></section>
  </dialog>`;

  const cookie = `<aside class="cookie-notice" id="cookie-notice" aria-label="Уведомление о настройках"><p>Форма записи работает в демонстрационном режиме. Сайт не отправляет введённые данные. В браузере сохраняется выбор скрыть это уведомление.</p><button type="button" data-accept-cookie>Принять</button></aside>`;
  const renderer = { home, services: servicesPage, price: pricePage, about: aboutPage }[activePage];
  const body = renderer ? renderer() : '<main class="page-main" id="main-content" tabindex="-1"><div class="content page-head"><h1>Страница не найдена</h1><a class="plain-link" href="/">Вернуться на главную</a></div></main>';
  root.innerHTML = `<a class="skip-link" href="#main-content">Перейти к содержимому</a>${header()}${body}${footer()}${modal}${cookie}`;
  const liquidNav = root.querySelector(".liquid-nav");
  if (liquidNav) {
    import("/assets/liquid-glass/nav-glass.js")
      .then(({ createLiquidNav }) => createLiquidNav(liquidNav))
      .catch(() => liquidNav.classList.add("is-glass-fallback", "is-glass-static"));
  }
  initDnaBackground();

  const bookingModal = document.getElementById("booking-modal");
  const menuToggle = document.querySelector(".menu-toggle");
  const mobileNav = document.getElementById("mobile-nav");
  const mobileLayout = window.matchMedia("(max-width: 959px)");
  let returnFocus;

  function setMenu(open) {
    menuToggle.setAttribute("aria-expanded", String(open));
    menuToggle.setAttribute("aria-label", open ? "Закрыть меню" : "Открыть меню");
    mobileNav.classList.toggle("is-open", open);
    mobileNav.inert = !open;
  }

  mobileLayout.addEventListener("change", () => setMenu(false));
  bookingModal.addEventListener("close", () => {
    document.body.classList.remove("is-locked");
    returnFocus?.focus({ preventScroll: true });
  });

  document.addEventListener("click", event => {
    const open = event.target.closest("[data-open-form]");
    const close = event.target.closest("[data-close-modal]");
    const accept = event.target.closest("[data-accept-cookie]");
    const toggle = event.target.closest(".menu-toggle");

    if (open) {
      event.preventDefault();
      returnFocus = mobileNav.contains(open) ? menuToggle : open;
      setMenu(false);
      bookingModal.showModal();
      document.body.classList.add("is-locked");
    }

    if (close || event.target === bookingModal) bookingModal.close();

    if (accept) {
      try { localStorage.setItem("anar-cookie-accepted", "yes"); } catch (error) { void error; }
      document.getElementById("cookie-notice").hidden = true;
    }

    if (toggle) setMenu(toggle.getAttribute("aria-expanded") !== "true");

    const question = event.target.closest(".faq-item__question");
    if (question) {
      const item = question.closest(".faq-item");
      const expanded = question.getAttribute("aria-expanded") === "true";
      question.setAttribute("aria-expanded", String(!expanded));
      item.classList.toggle("is-open", !expanded);
      document.getElementById(question.getAttribute("aria-controls")).inert = expanded;
    }
  });

  document.addEventListener("keydown", event => {
    if (event.key === "Escape" && !bookingModal.open && !mobileNav.inert) {
      setMenu(false);
      menuToggle.focus();
    }
  });

  document.querySelectorAll("[data-booking-form]").forEach(form => {
    const country = form.elements.namedItem("phoneCountry");
    const number = form.elements.namedItem("phone");
    const notice = form.querySelector("[data-form-notice]");

    function updatePhoneField() {
      number.placeholder = country.value ? "Номер телефона" : "Номер с кодом";
      number.autocomplete = country.value ? "tel-national" : "tel";
    }

    country.addEventListener("change", updatePhoneField);
    form.addEventListener("submit", event => {
      event.preventDefault();
      if (!form.reportValidity()) return;
      form.reset();
      updatePhoneField();
      notice.textContent = "Форма заполнена. Данные очищены и не отправлены.";
    });
    form.addEventListener("input", () => { notice.textContent = ""; });
  });

  try {
    if (localStorage.getItem("anar-cookie-accepted") === "yes") document.getElementById("cookie-notice").hidden = true;
  } catch (error) { void error; }

  function initDnaBackground() {
    if (document.getElementById("dna-background-global")) return;

    const host = document.getElementById("site-root");
    if (!host) return;
    const layer = document.createElement("div");
    layer.id = "dna-background-global";
    layer.setAttribute("aria-hidden", "true");
    host.append(layer);

    const reduced = matchMedia("(prefers-reduced-motion: reduce)");
    const pointer = { x: 0, y: 0, active: false };
    const visible = new Set();
    const motifs = new Map();
    const tau = 2 * Math.PI;
    let frame = 0, last = 0, time = 0, mobile = false;

    // A cross-section is projected onto two rails, half a turn apart.
    // The normal to the curved axis keeps the rungs perpendicular to it.
    function paint(m) {
      const { ctx, size, length: L, phase, turns } = m;
      const pixels = Math.round(size * Math.min(devicePixelRatio || 1, 2));
      if (m.canvas.width !== pixels || m.canvas.height !== pixels) {
        m.canvas.width = m.canvas.height = pixels;
        ctx.setTransform(pixels / size, 0, 0, pixels / size, 0, 0);
      }
      const radius = L * 0.112;
      const spin = phase + time * m.speed;
      const tilt = m.angle + 0.055 * Math.sin(time * 0.29 + phase);
      const bend = L * (0.045 + 0.018 * Math.sin(time * 0.45 + phase));
      const weight = Math.max(0.72, Math.min(1.32, L / 215));
      const samples = Math.ceil(turns * 40);
      const depthStep = tau * turns;

      function point(u, side) {
        const a = spin + u * depthStep;
        const z = side * Math.sin(a);
        const slope = bend * Math.PI * Math.cos(Math.PI * u) / L;
        const dx = side * radius * Math.cos(a) / Math.hypot(1, slope);
        return {
          x: bend * (Math.sin(Math.PI * u) - 0.5) + dx,
          y: L * (u - 0.5) - dx * slope,
          z
        };
      }

      ctx.clearRect(0, 0, size, size);
      ctx.save();
      ctx.translate(
        size / 2 + Math.sin(time * 0.31 + phase) * 7 + m.dx,
        size / 2 + Math.cos(time * 0.25 + phase) * 9 + m.dy
      );
      ctx.rotate(tilt);
      ctx.lineCap = "round";
      ctx.lineJoin = "round";

      // Split at the depth changes, so the front strand always crosses on top.
      function rails(front) {
        for (const side of [-1, 1]) {
          const step = 1 / (turns * 2);
          let end = (Math.floor(spin / Math.PI) + 1 - spin / Math.PI) * step;
          for (let u = 0; u < 1; u = end, end += step) {
            const stop = Math.min(1, end);
            if ((point((u + stop) / 2, side).z > 0) !== front) continue;
            const a = point(u, side);
            const b = point(stop, side);
            const gradient = ctx.createLinearGradient(a.x, a.y, b.x, b.y);
            gradient.addColorStop(0, front ? "#8952b6" : "#b79ad9");
            gradient.addColorStop(0.5, front ? "#54257e" : "#c3a1e1");
            gradient.addColorStop(1, front ? "#905cba" : "#a786cb");
            ctx.beginPath();
            ctx.moveTo(a.x, a.y);
            const n = Math.ceil((stop - u) * samples);
            for (let i = 1; i <= n; i++) {
              const p = point(u + (stop - u) * i / n, side);
              ctx.lineTo(p.x, p.y);
            }
            ctx.lineWidth = (front ? 4.2 : 2.8) * weight;
            ctx.strokeStyle = gradient;
            ctx.stroke();
          }
        }
      }

      rails(false);
      const pairs = Math.round(turns * 11);
      ctx.lineWidth = 1.65 * weight;
      ctx.strokeStyle = "#8954b4";
      ctx.beginPath();
      for (let i = 0; i < pairs; i++) {
        const u = (i + 0.5) / pairs;
        const a = point(u, -1), b = point(u, 1);
        if (Math.abs(a.x - b.x) < 4) continue;
        ctx.moveTo(a.x, a.y);
        ctx.lineTo(b.x, b.y);
      }
      ctx.stroke();
      rails(true);
      ctx.restore();
    }

    function render(dt) {
      const follow = pointer.active && !reduced.matches && !document.body.classList.contains("is-locked");
      const ease = 1 - Math.exp(-7 * dt);
      for (const m of visible) {
        let x = 0, y = 0, glow = 0;
        if (follow) {
          const box = m.canvas.getBoundingClientRect();
          const dx = pointer.x - box.left - box.width / 2;
          const dy = pointer.y - box.top - box.height / 2;
          const t = Math.max(0, 1 - Math.hypot(dx, dy) / 210);
          glow = t * t * (3 - 2 * t);
          x = dx * 0.24 * glow;
          y = dy * 0.24 * glow;
        }
        m.dx += (x - m.dx) * ease;
        m.dy += (y - m.dy) * ease;
        m.glow += (glow - m.glow) * ease;
        m.canvas.style.opacity = String(m.alpha + 0.1 * m.glow);
        paint(m);
      }
    }

    function tick(now) {
      frame = 0;
      if (!visible.size || document.hidden || reduced.matches) return;
      if (!last || now - last >= (mobile ? 32 : 23)) {
        const dt = last ? Math.min((now - last) / 1000, 0.06) : 0;
        time += dt;
        last = now;
        render(dt);
      }
      frame = requestAnimationFrame(tick);
    }

    function sync() {
      if (document.hidden || reduced.matches || !visible.size) {
        cancelAnimationFrame(frame);
        frame = last = 0;
        if (reduced.matches && !document.hidden) {
          for (const m of visible) m.dx = m.dy = m.glow = 0;
          render(0);
        }
      } else if (!frame) {
        frame = requestAnimationFrame(tick);
      }
    }

    const observer = new IntersectionObserver(entries => {
      for (const entry of entries) {
        const m = motifs.get(entry.target);
        if (!m) continue;
        if (entry.isIntersecting) visible.add(m);
        else if (visible.delete(m)) {
          // Retain the CSS box, release the offscreen pixel buffer.
          m.canvas.width = m.canvas.height = 1;
        }
      }
      sync();
    }, { rootMargin: "120px 0px" });

    function layout() {
      const width = layer.clientWidth;
      const height = layer.clientHeight;
      if (!width || !height) return;
      mobile = width < 640;
      const previous = [...motifs.values()];
      let count = 0;

      // Coordinates remain attached to the document when the viewport moves.
      function place(x, y, length, angle, alpha, seed) {
        let m = previous[count++];
        if (!m) {
          const canvas = document.createElement("canvas");
          canvas.width = canvas.height = 1;
          const ctx = canvas.getContext("2d");
          if (!ctx) return;
          m = { canvas, ctx, dx: 0, dy: 0, glow: 0 };
          layer.append(canvas);
          motifs.set(canvas, m);
          observer.observe(canvas);
        }
        const size = Math.ceil(length * 1.12 + 54);
        Object.assign(m, {
          length, angle, size, alpha, phase: seed * 2.39996,
          speed: 0.30 + 0.035 * (seed % 5),
          turns: length >= 205 ? 2.25 : 1.75
        });
        const canvas = m.canvas;
        Object.assign(canvas.style, {
          left: x + "px", top: y + "px", width: size + "px",
          height: size + "px", opacity: String(alpha)
        });
      }

      const hero = host.querySelector(".hero");
      let start = 0;
      if (hero) {
        const top = hero.getBoundingClientRect().top - layer.getBoundingClientRect().top;
        start = top + hero.offsetHeight;
      }
      const step = mobile ? 228 : 345;
      for (let row = 0; start + step * (row + 0.35) < height; row++) {
        const y = start + step * (row + 0.44);
        const side = row % 2;
        const edge = mobile ? width * 0.125 : Math.max(74, (width - 1160) * 0.25);
        place(side ? width - edge : edge, y,
          mobile ? 130 + row % 3 * 12 : 196 + row % 3 * 20,
          side ? 0.30 : -0.33, mobile ? 0.25 : 0.36, row * 3 + 4);
        if (!mobile && y + 100 < height) {
          place(side ? edge * 1.28 : width - edge * 1.28, y + 100,
            136 + row % 3 * 13, side ? 0.49 : -0.54, 0.26, row * 3 + 5);
          if (width > 990) place(width * [0.39, 0.64, 0.25, 0.55][row % 4],
            y - 30, 148, side ? -0.68 : 0.56, 0.16, row * 3 + 6);
        }
      }

      for (const m of previous.slice(count)) {
        observer.unobserve(m.canvas);
        visible.delete(m);
        motifs.delete(m.canvas);
        m.canvas.remove();
      }
      sync();
    }

    window.addEventListener("pointermove", event => {
      pointer.active = event.pointerType !== "touch";
      pointer.x = event.clientX;
      pointer.y = event.clientY;
    }, { passive: true });
    function resetPointer() { pointer.active = false; }
    document.documentElement.addEventListener("pointerleave", resetPointer);
    window.addEventListener("blur", resetPointer);
    document.addEventListener("visibilitychange", () => { resetPointer(); sync(); });
    reduced.addEventListener("change", sync);
    const sizes = new ResizeObserver(layout);
    sizes.observe(host);
    const hero = host.querySelector(".hero");
    if (hero) sizes.observe(hero);
    window.addEventListener("resize", layout, { passive: true });
    layout();
  }
})();
