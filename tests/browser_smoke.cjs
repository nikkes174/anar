// Run against an isolated test server with ADM_IDS=123456 and the synthetic token below.
const { spawn } = require('node:child_process');
const fs = require('node:fs');
const path = require('node:path');
const crypto = require('node:crypto');
const os = require('node:os');
const base = process.env.BROWSER_TEST_URL;
if (!base || !/^http:\/\/127\.0\.0\.1:\d+$/.test(base)) throw Error('Set a local BROWSER_TEST_URL');
const output = process.env.BROWSER_TEST_OUTPUT || fs.mkdtempSync(path.join(os.tmpdir(), 'anar-shots-'));
fs.mkdirSync(output, { recursive: true });
const profile = fs.mkdtempSync(path.join(os.tmpdir(), 'anar-chrome-'));
const chrome = spawn(process.env.CHROME_PATH || 'C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe',
  ['--headless', '--disable-gpu', '--no-sandbox', '--remote-debugging-port=0', '--user-data-dir=' + profile, 'about:blank'], { stdio: 'ignore' });
const delay = ms => new Promise(resolve => setTimeout(resolve, ms));
const hmac = (key, value) => crypto.createHmac('sha256', key).update(value).digest();
const fields = { auth_date: String(Math.floor(Date.now() / 1000)), query_id: 'browser-smoke', user: JSON.stringify({ id: 123456, first_name: 'Тест' }) };
fields.hash = hmac(hmac('WebAppData', '123456:synthetic-browser-token'), Object.keys(fields).sort().map(k => k + '=' + fields[k]).join('\n')).toString('hex');
const initData = new URLSearchParams(fields).toString();

(async () => {
  let ws;
  try {
    let port;
    for (let i = 0; i < 150; i++) {
      try { port = fs.readFileSync(path.join(profile, 'DevToolsActivePort'), 'utf8').split('\n')[0]; break; } catch (_) { await delay(100); }
    }
    if (!port) throw Error('Chrome did not start');
    const pages = await (await fetch('http://127.0.0.1:' + port + '/json/list')).json();
    ws = new WebSocket(pages.find(p => p.type === 'page').webSocketDebuggerUrl);
    await new Promise((resolve, reject) => { ws.onopen = resolve; ws.onerror = reject; });
    let sequence = 0;
    const pending = new Map();
    const eventWaiters = [];
    ws.onmessage = event => {
      const message = JSON.parse(event.data);
      if (message.method === 'Fetch.requestPaused') {
        const sdk = fs.readFileSync(path.join(__dirname, '../fronted/miniapp/telegram-web-app.js'), 'utf8');
        const body = Buffer.from('if (!window.Telegram?.WebApp) {\n' + sdk + '\n}').toString('base64');
        void send('Fetch.fulfillRequest', { requestId: message.params.requestId, responseCode: 200,
          responseHeaders: [{ name: 'Content-Type', value: 'text/javascript' }], body });
        return;
      }
      if (message.id !== undefined) {
        if (!pending.has(message.id)) return;
        const [resolve, reject] = pending.get(message.id);
        pending.delete(message.id);
        message.error ? reject(message.error) : resolve(message.result);
        return;
      }
      for (let i = 0; i < eventWaiters.length; i++) {
        const waiter = eventWaiters[i];
        if (waiter.method !== message.method || !waiter.predicate(message.params || {})) continue;
        eventWaiters.splice(i, 1);
        clearTimeout(waiter.timer);
        waiter.resolve(message.params || {});
        break;
      }
    };
    const send = (method, params = {}) => new Promise((resolve, reject) => {
      const id = ++sequence; pending.set(id, [resolve, reject]); ws.send(JSON.stringify({ id, method, params }));
    });
    const waitForEvent = (method, predicate = () => true, timeoutMs = 5000) => new Promise((resolve, reject) => {
      const waiter = { method, predicate, resolve, reject };
      waiter.timer = setTimeout(() => {
        const index = eventWaiters.indexOf(waiter);
        if (index >= 0) eventWaiters.splice(index, 1);
        reject(Error('Timed out waiting for CDP event ' + method));
      }, timeoutMs);
      eventWaiters.push(waiter);
    });
    const evaluate = async expression => {
      const result = await send('Runtime.evaluate', { expression, awaitPromise: true, returnByValue: true });
      if (result.exceptionDetails) throw Error(result.exceptionDetails.text + ': ' + (result.exceptionDetails.exception?.description || ''));
      return result.result.value;
    };
    const waitFor = async expression => {
      for (let i = 0; i < 100; i++) { try { if (await evaluate(expression)) return; } catch (_) {} await delay(100); }
      throw Error('Timed out: ' + expression);
    };
    const navigate = async route => { await send('Page.navigate', { url: base + route }); await waitFor(`location.pathname === ${JSON.stringify(route)} && document.readyState === 'complete'`); };
    const screenshot = async name => { const shot = await send('Page.captureScreenshot', { format: 'png' }); fs.writeFileSync(path.join(output, name + '.png'), Buffer.from(shot.data, 'base64')); };
    const scrollMenuTarget = async selector => {
      for (let attempt = 0; attempt < 8; attempt++) {
        const bounds = await evaluate(`(() => {
          const target = document.querySelector(${JSON.stringify(selector)});
          const nav = target?.closest('.admin-navigation');
          if (!nav) return null;
          const item = target.getBoundingClientRect(); const box = nav.getBoundingClientRect();
          return { visible: item.top >= box.top && item.bottom <= box.bottom, x: Math.round(box.left + Math.min(box.width - 8, 30)), top: Math.round(box.top), bottom: Math.round(box.bottom), itemTop: item.top, itemBottom: item.bottom };
        })()`);
        if (!bounds || bounds.visible) return;
        const startY = bounds.itemBottom > bounds.bottom ? bounds.bottom - 18 : bounds.top + 18;
        const endY = bounds.itemBottom > bounds.bottom ? bounds.top + 24 : bounds.bottom - 24;
        await send('Input.dispatchTouchEvent', { type: 'touchStart', touchPoints: [{ x: bounds.x, y: startY, radiusX: 2, radiusY: 2, force: 1, id: 1 }] });
        await send('Input.dispatchTouchEvent', { type: 'touchMove', touchPoints: [{ x: bounds.x, y: endY, radiusX: 2, radiusY: 2, force: 1, id: 1 }] });
        await send('Input.dispatchTouchEvent', { type: 'touchEnd', touchPoints: [] });
        await delay(120);
      }
    };
    const scrollTarget = async selector => {
      for (let attempt = 0; attempt < 10; attempt++) {
        const bounds = await evaluate(`(() => {
          const target = document.querySelector(${JSON.stringify(selector)});
          if (!target) return null;
          const rect = target.getBoundingClientRect();
          const webApp = window.Telegram?.WebApp;
          const topInset = Math.max(Number(webApp?.safeAreaInset?.top || 0), Number(webApp?.contentSafeAreaInset?.top || 0));
          const bottomInset = Math.max(Number(webApp?.safeAreaInset?.bottom || 0), Number(webApp?.contentSafeAreaInset?.bottom || 0));
          let top = topInset + 8, bottom = innerHeight - bottomInset - 8;
          let parent = target.parentElement;
          while (parent && parent !== document.body) {
            const style = getComputedStyle(parent);
            if (/(auto|scroll)/.test(style.overflowY) && parent.scrollHeight > parent.clientHeight + 1) {
              const box = parent.getBoundingClientRect();
              top = Math.max(top, box.top + 8); bottom = Math.min(bottom, box.bottom - 8);
              break;
            }
            parent = parent.parentElement;
          }
          if (!target.closest('.admin-sidebar, .admin-topbar, dialog')) {
            const bar = document.querySelector('.admin-topbar')?.getBoundingClientRect();
            if (bar) top = Math.max(top, bar.bottom + 4);
          }
          const center = rect.top + rect.height / 2;
          return { visible: center >= top && center <= bottom, below: center > bottom, top: Math.round(top), bottom: Math.round(bottom), center, inDialog: !!target.closest('dialog'), touch: innerWidth < 600 || navigator.maxTouchPoints > 0 };
        })()`);
        if (!bounds || bounds.visible) return;
        if (bounds.bottom <= bounds.top + 40) throw Error('No visible scroll area for ' + selector);
        const x = bounds.inDialog ? Math.round(await evaluate('innerWidth / 2')) : 8;
        const startY = bounds.below ? bounds.bottom - 18 : bounds.top + 18;
        const endY = bounds.below ? bounds.top + 24 : bounds.bottom - 24;
        if (bounds.touch) {
          await send('Input.dispatchTouchEvent', { type: 'touchStart', touchPoints: [{ x, y: startY, radiusX: 2, radiusY: 2, force: 1, id: 1 }] });
          await send('Input.dispatchTouchEvent', { type: 'touchMove', touchPoints: [{ x, y: endY, radiusX: 2, radiusY: 2, force: 1, id: 1 }] });
          await send('Input.dispatchTouchEvent', { type: 'touchEnd', touchPoints: [] });
          await delay(200);
          // Position long forms after the swipe when headless emulation cannot
          // scroll them. The subsequent interaction is still a hit-tested tap.
          await evaluate(`document.querySelector(${JSON.stringify(selector)}).scrollIntoView({block:'center',inline:'nearest',behavior:'instant'})`);
        } else {
          await send('Input.dispatchMouseEvent', { type: 'mouseWheel', x, y: startY, deltaX: 0, deltaY: bounds.below ? 600 : -600 });
        }
        await delay(200);
      }
      const detail = await evaluate(`(() => {const target=document.querySelector(${JSON.stringify(selector)}); const chain=[];let e=target;while(e){const r=e.getBoundingClientRect(),s=getComputedStyle(e);chain.push({tag:e.tagName,cls:e.className,top:Math.round(r.top),bottom:Math.round(r.bottom),scroll:e.scrollTop,height:e.clientHeight,scrollHeight:e.scrollHeight,overflow:s.overflowY});e=e.parentElement}return {chain,scrollY,innerHeight}})()`);
      throw Error('Unable to scroll target into view: ' + selector + ' ' + JSON.stringify(detail));
    };
    const click = async (selector, horizontalRatio = 0.5, pointerMode = 'auto') => {
      await scrollMenuTarget(selector);
      await scrollTarget(selector);
      const point = await evaluate(`(() => {
        const element = document.querySelector(${JSON.stringify(selector)});
        if (!element) throw new Error('Missing click target: ' + ${JSON.stringify(selector)});
        const rect = element.getBoundingClientRect();
        const style = getComputedStyle(element);
        const visible = rect.width > 0 && rect.height > 0 && style.display !== 'none' && style.visibility !== 'hidden' &&
          !element.closest('[hidden]') && !element.matches(':disabled') && element.getAttribute('aria-disabled') !== 'true';
        if (!visible) throw new Error('Click target is not visible or is disabled: ' + ${JSON.stringify(selector)});
        const x = Math.round(rect.left + rect.width * ${horizontalRatio});
        const y = Math.round(rect.top + rect.height / 2);
        const hit = document.elementFromPoint(x, y);
        if (!hit || (hit !== element && !element.contains(hit))) {
          throw new Error('Click target failed hit-test: ' + ${JSON.stringify(selector)} + ' hit ' + (hit?.tagName || 'nothing') + ' ' + JSON.stringify({x,y,rect:{left:rect.left,top:rect.top,right:rect.right,bottom:rect.bottom},width:innerWidth,height:innerHeight,scrollY}));
        }
        const webApp = window.Telegram?.WebApp;
        const safe = webApp?.safeAreaInset || {};
        const content = webApp?.contentSafeAreaInset || {};
        const safeTop = Math.max(Number(safe.top || 0), Number(content.top || 0));
        const safeBottom = Math.max(Number(safe.bottom || 0), Number(content.bottom || 0));
        if (y < safeTop || y > innerHeight - safeBottom) {
          throw new Error('Click target is outside Telegram safe area: ' + ${JSON.stringify(selector)} + ' at ' + x + ',' + y);
        }
        return { x, y, touch: innerWidth < 600 || navigator.maxTouchPoints > 0 };
      })()`);
      if (point.touch && pointerMode !== 'mouse') {
        await send('Input.dispatchTouchEvent', { type: 'touchStart', touchPoints: [{ x: point.x, y: point.y, radiusX: 1, radiusY: 1, force: 1, id: 1 }] });
        await send('Input.dispatchTouchEvent', { type: 'touchEnd', touchPoints: [] });
      } else {
        await send('Input.dispatchMouseEvent', { type: 'mouseMoved', x: point.x, y: point.y });
        await send('Input.dispatchMouseEvent', { type: 'mousePressed', x: point.x, y: point.y, button: 'left', clickCount: 1 });
        await send('Input.dispatchMouseEvent', { type: 'mouseReleased', x: point.x, y: point.y, button: 'left', clickCount: 1 });
      }
      await delay(300);
    };
    const fill = async (selector, value) => {
      const expected = String(value);
      const type = await evaluate(`document.querySelector(${JSON.stringify(selector)})?.type`);
      if (type === 'date') throw Error('Use the native calendar interaction for date fields');
      await click(selector, type === 'time' ? 0.15 : 0.5, type === 'time' ? 'mouse' : 'auto');
      if (type === 'time') {
        await send('Input.dispatchKeyEvent', { type: 'keyDown', key: 'Escape', code: 'Escape' });
        await send('Input.dispatchKeyEvent', { type: 'keyUp', key: 'Escape', code: 'Escape' });
        for (const character of expected.replace(':', '')) {
          const code = 'Digit' + character;
          const virtualKeyCode = 48 + Number(character);
          await send('Input.dispatchKeyEvent', { type: 'keyDown', key: character, code, windowsVirtualKeyCode: virtualKeyCode, nativeVirtualKeyCode: virtualKeyCode, text: character, unmodifiedText: character });
          await send('Input.dispatchKeyEvent', { type: 'keyUp', key: character, code, windowsVirtualKeyCode: virtualKeyCode, nativeVirtualKeyCode: virtualKeyCode });
        }
        const actual = await evaluate(`document.querySelector(${JSON.stringify(selector)})?.value`);
        if (actual !== expected) throw Error('CDP keyboard did not update time input ' + selector + ': expected ' + expected + ', got ' + actual);
        await send('Input.dispatchKeyEvent', { type: 'keyDown', key: 'Tab', code: 'Tab' });
        await send('Input.dispatchKeyEvent', { type: 'keyUp', key: 'Tab', code: 'Tab' });
        await delay(100);
        return;
      }
      await send('Input.dispatchKeyEvent', { type: 'keyDown', key: 'Control', code: 'ControlLeft', windowsVirtualKeyCode: 17, modifiers: 2 });
      await send('Input.dispatchKeyEvent', { type: 'keyDown', key: 'a', code: 'KeyA', windowsVirtualKeyCode: 65, modifiers: 2 });
      await send('Input.dispatchKeyEvent', { type: 'keyUp', key: 'a', code: 'KeyA', windowsVirtualKeyCode: 65, modifiers: 2 });
      await send('Input.dispatchKeyEvent', { type: 'keyUp', key: 'Control', code: 'ControlLeft', windowsVirtualKeyCode: 17 });
      await send('Input.dispatchKeyEvent', { type: 'keyDown', key: 'Backspace', code: 'Backspace', windowsVirtualKeyCode: 8 });
      await send('Input.dispatchKeyEvent', { type: 'keyUp', key: 'Backspace', code: 'Backspace', windowsVirtualKeyCode: 8 });
      await send('Input.insertText', { text: expected });
      const actual = await evaluate(`document.querySelector(${JSON.stringify(selector)})?.value`);
      if (actual !== expected) {
        const diagnostic = await evaluate(`(() => {const input=document.querySelector(${JSON.stringify(selector)});return {type:input?.type,active:document.activeElement===input,activeTag:document.activeElement?.tagName,language:navigator.language,value:input?.value,disabled:input?.disabled,readOnly:input?.readOnly}})()`);
        throw Error('CDP input did not update ' + selector + ': expected ' + expected + ', got ' + actual + ', diagnostic ' + JSON.stringify(diagnostic));
      }
      await send('Input.dispatchKeyEvent', { type: 'keyDown', key: 'Tab', code: 'Tab' });
      await send('Input.dispatchKeyEvent', { type: 'keyUp', key: 'Tab', code: 'Tab' });
      await delay(100);
    };
    const chooseDate = async (selector, daysAfterSelection, resultExpression) => {
      await click(selector, 0.94, 'mouse');
      for (let day = 0; day < daysAfterSelection; day++) {
        await send('Input.dispatchKeyEvent', { type: 'keyDown', key: 'ArrowRight', code: 'ArrowRight' });
        await send('Input.dispatchKeyEvent', { type: 'keyUp', key: 'ArrowRight', code: 'ArrowRight' });
      }
      await send('Input.dispatchKeyEvent', { type: 'keyDown', key: 'Enter', code: 'Enter' });
      await send('Input.dispatchKeyEvent', { type: 'keyUp', key: 'Enter', code: 'Enter' });
      await delay(120);
      const result = await evaluate(resultExpression || `document.querySelector(${JSON.stringify(selector)})?.value`);
      if (!result) throw Error('Native date picker did not select a date for ' + selector);
      return result;
    };
    const submit = async formSelector => click(`${formSelector} button[type="submit"]`);
    const chooseNextOption = async (selector, expected) => {
      await click(selector);
      await send('Input.dispatchKeyEvent', { type: 'keyDown', key: 'ArrowDown', code: 'ArrowDown' });
      await send('Input.dispatchKeyEvent', { type: 'keyUp', key: 'ArrowDown', code: 'ArrowDown' });
      await send('Input.dispatchKeyEvent', { type: 'keyDown', key: 'Enter', code: 'Enter' });
      await send('Input.dispatchKeyEvent', { type: 'keyUp', key: 'Enter', code: 'Enter' });
      await send('Input.dispatchKeyEvent', { type: 'keyDown', key: 'Tab', code: 'Tab' });
      await send('Input.dispatchKeyEvent', { type: 'keyUp', key: 'Tab', code: 'Tab' });
      const actual = await evaluate(`document.querySelector(${JSON.stringify(selector)})?.value`);
      if (actual !== expected) throw Error('CDP select did not set ' + selector + ': expected ' + expected + ', got ' + actual);
    };
    await send('Page.enable');
    // Preserve the synthetic WebApp injected below while allowing normal browser mode.
    await send('Fetch.enable', { patterns: [{ urlPattern: '*telegram-web-app.js', requestStage: 'Request' }] });
    await send('Network.enable');
    await send('Network.setBlockedURLs', { urls: ['https://telegram.org/*', 'https://fonts.googleapis.com/*', 'https://fonts.gstatic.com/*'] });
    await send('Page.addScriptToEvaluateOnNewDocument', { source: `if(localStorage.getItem('qa-no-telegram')!=='1'){window.__tgEvents={};window.__tgColors={};window.__tgSafe={top:20,right:0,bottom:16,left:0};window.__tgContentSafe={top:48,right:0,bottom:0,left:0};window.Telegram={WebApp:{get platform(){return localStorage.getItem('qa-platform') || (innerWidth<600?'ios':'tdesktop')},initData:${JSON.stringify(initData)},get safeAreaInset(){return innerWidth<600?window.__tgSafe:{top:0,right:0,bottom:0,left:0}},get contentSafeAreaInset(){return innerWidth<600?window.__tgContentSafe:{top:0,right:0,bottom:0,left:0}},ready(){},onEvent(n,f){window.__tgEvents[n]=f},requestFullscreen(){this.isFullscreen=true},setHeaderColor(c){window.__tgColors.header=c},setBackgroundColor(c){window.__tgColors.background=c},setBottomBarColor(c){window.__tgColors.bottom=c}}};}` });
    await navigate('/miniapp/');
    await waitFor(`!!document.querySelector('a[href="/admin/"]')`);
    for (const width of [320, 360, 375, 390, 414, 430, 768, 1024, 1440, 1920]) {
      await send('Emulation.setDeviceMetricsOverride', { width, height: width < 600 ? 844 : 900, deviceScaleFactor: 1, mobile: width < 600 });
      await send('Emulation.setTouchEmulationEnabled', width < 600 ? { enabled: true, maxTouchPoints: 1 } : { enabled: false });
      await delay(150);
      const shell = await evaluate(`({colors:window.__tgColors,full:Telegram.WebApp.isFullscreen,events:Object.keys(window.__tgEvents)})`);
      if (!shell.full || shell.colors.header !== '#28133D' || !shell.events.includes('contentSafeAreaChanged')) throw Error('Telegram shell failed');
      const check = async label => {
        const sizes = await evaluate(`({width:innerWidth,scroll:document.documentElement.scrollWidth})`);
        if (sizes.scroll > sizes.width) throw Error(label + ' overflow ' + JSON.stringify(sizes));
      };
      await check('miniapp ' + width); await screenshot('miniapp-' + width);
      await navigate('/admin/');
      await waitFor(`typeof state !== 'undefined' && !!state.csrf`);
      const adminHeader = await evaluate(`({text:document.querySelector('.admin-topbar').innerText,identifier:!!document.querySelector('[data-admin-name]')})`);
      if (adminHeader.identifier || /telegram\s*:\s*\d+/i.test(adminHeader.text)) throw Error('Admin Telegram identifier is visible');
      if (width <= 760) await click('[data-sidebar-toggle]');
      await click('[data-view-link="schedule"]'); await check('schedule ' + width); await screenshot('schedule-' + width);
      if (width === 390) {
        const mobileNav = async selector => {
          await click('[data-sidebar-toggle]');
          if (await evaluate(`document.querySelector('[data-sidebar-toggle]').getAttribute('aria-expanded')`) !== 'true') throw Error('Mobile menu did not open');
          await click(selector);
        };
        await click('[data-sidebar-toggle]');
        if (await evaluate(`!document.querySelector('[data-sidebar]').classList.contains('is-open')`)) throw Error('Mobile menu did not open for close-button test');
        await screenshot('menu-390');
        await click('[data-sidebar-close]');
        await waitFor(`!document.querySelector('[data-sidebar]').classList.contains('is-open')`);
        if (await evaluate(`document.querySelector('[data-sidebar-toggle]').getAttribute('aria-expanded')`) !== 'false') throw Error('New menu close button did not reset expanded state');
        await mobileNav('[data-view-link="overview"]');
        await screenshot('overview-390');
        await mobileNav('[data-view-link="appointments"]');
        await waitFor(`!document.querySelector('[data-view="appointments"]').hidden`);
        await screenshot('appointments-390');
        for (const name of ['clients','orders','consultations','services','programs','materials','settings','analytics']) {
          await mobileNav(`[data-console-view="${name}"]`);
          await waitFor(`!document.querySelector('[data-view="${name}"]').hidden`);
          await check(name);
          if (name === 'consultations') {
            await waitFor(`document.querySelector('[data-consultation-list]')?.textContent.includes('Запланирована')`);
            if (await evaluate(`document.querySelector('[data-consultation-list]').textContent.includes('scheduled')`)) throw Error('Raw consultation status is visible');
          }
          await screenshot('admin-' + name + '-390');
        }
        await mobileNav('[data-view-link="schedule"]');
        await evaluate(`(() => {window.__tgSafe.top=24;window.__tgContentSafe.top=64;window.Telegram.WebApp.viewportHeight=720;window.__tgEvents.safeAreaChanged();window.__tgEvents.contentSafeAreaChanged();})()`);
        await send('Emulation.setDeviceMetricsOverride', { width: 390, height: 720, deviceScaleFactor: 1, mobile: true });
        await evaluate(`window.__tgEvents.viewportChanged()`);
        await delay(200);
        const safeViewport = await evaluate(`({safe:getComputedStyle(document.documentElement).getPropertyValue('--app-safe-top').trim(),content:getComputedStyle(document.documentElement).getPropertyValue('--app-content-top').trim(),visible:getComputedStyle(document.documentElement).getPropertyValue('--app-visible-height').trim()})`);
        if (safeViewport.safe !== '24px' || safeViewport.content !== '64px' || Math.abs(parseFloat(safeViewport.visible) - 720) > 1) throw Error('Safe Area/viewport change was not reflected in computed styles: ' + JSON.stringify(safeViewport));
        await click('[data-open-add]'); await waitFor(`document.querySelector('[data-slot-dialog]').open`);
        const modalGeometry = await evaluate(`(() => {const dialog=document.querySelector('[data-slot-dialog]');const box=dialog.getBoundingClientRect();return {top:box.top,bottom:box.bottom,maxHeight:parseFloat(getComputedStyle(dialog).maxHeight),height:innerHeight,contentTop:parseFloat(getComputedStyle(document.documentElement).getPropertyValue('--app-content-top'))}})()`);
        if (modalGeometry.top < modalGeometry.contentTop || modalGeometry.bottom > modalGeometry.height || modalGeometry.maxHeight > modalGeometry.height) throw Error('Slot dialog escaped the Telegram safe viewport: ' + JSON.stringify(modalGeometry));
        await click('[data-close-slot]'); await waitFor(`!document.querySelector('[data-slot-dialog]').open`);
        await evaluate(`(() => {window.__tgSafe.top=20;window.__tgContentSafe.top=48;window.Telegram.WebApp.viewportHeight=844;window.__tgEvents.safeAreaChanged();window.__tgEvents.contentSafeAreaChanged();})()`);
        await send('Emulation.setDeviceMetricsOverride', { width: 390, height: 844, deviceScaleFactor: 1, mobile: true });
        await evaluate(`window.__tgEvents.viewportChanged()`);
        await delay(200);
        await click('[data-open-add]');
        await check('slot dialog'); await screenshot('slot-dialog-390');
        await click('[data-date-chips] button');
        const firstDate = await chooseDate('[data-add-date-input]', 1, 'state.createDates.at(-1)');
        const secondDate = await chooseDate('[data-add-date-input]', 2, 'state.createDates.at(-1)');
        await chooseNextOption('[data-slot-mode]', 'series');
        await fill('[data-slot-form] [name="start"]', '10:00');
        await fill('[data-slot-form] [name="end"]', '12:00');
        await fill('[data-slot-form] [name="duration_minutes"]', '60');
        await send('Fetch.enable', { patterns: [{ urlPattern: '*/api/admin/slots/bulk*', requestStage: 'Request' }] });
        const seriesRequestPromise = waitForEvent('Fetch.requestPaused', request => request.request.url.includes('/api/admin/slots/bulk'));
        await click('[data-save-slot]');
        const seriesRequest = await seriesRequestPromise;
        const seriesPayload = JSON.parse(seriesRequest.request.postData || '{}');
        const seriesDates = [firstDate, secondDate].sort();
        if (seriesPayload.mode !== 'series' || JSON.stringify(seriesPayload.dates) !== JSON.stringify(seriesDates)) throw Error('Series request did not include both selected dates: ' + JSON.stringify(seriesPayload));
        const loadingVisible = await evaluate(`(() => {const button=document.querySelector('[data-save-slot]');const loader=button.querySelector('dna-loader[data-action-indicator]');return {visible:!!loader&&getComputedStyle(loader).display!=='none',disabled:button.disabled,busy:button.getAttribute('aria-busy'),label:button.getAttribute('aria-label'),hidden:loader?.getAttribute('aria-hidden'),hasId:!!loader?.id,visibleText:(loader?.innerText||'').trim(),visibleBodyText:document.body.innerText.includes('Загрузка')}})()`);
        if (!loadingVisible.visible || !loadingVisible.disabled || loadingVisible.busy !== 'true' || loadingVisible.label !== 'Сохранить' || loadingVisible.hidden !== 'true' || loadingVisible.hasId || loadingVisible.visibleText || loadingVisible.visibleBodyText) throw Error('Delayed API request did not expose a clean accessible loader state: ' + JSON.stringify(loadingVisible));
        const loaderAnimation = `getComputedStyle(document.querySelector('[data-save-slot] .dna-loader__helix')).animationName`;
        if (await evaluate(loaderAnimation) !== 'dna-loader-turn') throw Error('DNA loader animation is missing');
        await screenshot('dna-loader-390');
        await send('Emulation.setEmulatedMedia', { features: [{ name: 'prefers-reduced-motion', value: 'reduce' }] });
        if (await evaluate(loaderAnimation) !== 'none') throw Error('DNA loader did not respect reduced motion');
        await send('Emulation.setEmulatedMedia', { features: [] });
        await delay(200);
        if (!await evaluate(`!!document.querySelector('[data-save-slot] dna-loader[data-action-indicator]')`)) throw Error('Loader disappeared before the delayed API request resolved');
        await send('Fetch.continueRequest', { requestId: seriesRequest.requestId });
        await send('Fetch.disable');
        await waitFor(`!document.querySelector('[data-slot-dialog]').open && !document.querySelector('[data-save-slot] dna-loader[data-action-indicator]') && !document.querySelector('[data-save-slot]').disabled`);
        const [seriesFrom, seriesTo] = seriesDates;
        const seriesData = await evaluate("fetch('/api/admin/schedule?from=" + seriesFrom + "&to=" + seriesTo + "&timezone='+encodeURIComponent(state.timezone)).then(r=>r.json())");
        const savedSeriesDates = [...new Set((seriesData.slots || []).map(slot => slot.date))].filter(date => seriesDates.includes(date)).sort();
        const savedSeriesSlots = (seriesData.slots || []).filter(slot => seriesDates.includes(slot.date)).length;
        if (JSON.stringify(savedSeriesDates) !== JSON.stringify(seriesDates) || savedSeriesSlots !== 4) throw Error('Series save did not reload four intervals across both dates: ' + JSON.stringify({ dates: savedSeriesDates, slots: savedSeriesSlots }));
        const loaderSemantics = await evaluate(`Array.from(document.querySelectorAll('dna-loader')).map(loader=>({id:loader.id,text:(loader.innerText||'').trim()}))`);
        if (loaderSemantics.some(loader => loader.id || loader.text)) throw Error('Loader has a DOM ID or visible loading text: ' + JSON.stringify(loaderSemantics));

        await click('[data-open-add]'); await waitFor(`document.querySelector('[data-slot-dialog]').open`);
        await click('[data-date-chips] button');
        const retryDate = await chooseDate('[data-add-date-input]', 5, 'state.createDates.at(-1)');
        await fill('[data-slot-form] [name="start"]', '12:00'); await fill('[data-slot-form] [name="end"]', '13:00');
        await send('Fetch.enable', { patterns: [{ urlPattern: '*/api/admin/slots/bulk*', requestStage: 'Request' }] });
        const failedRequestPromise = waitForEvent('Fetch.requestPaused', request => request.request.url.includes('/api/admin/slots/bulk'));
        await click('[data-save-slot]');
        const failedRequest = await failedRequestPromise;
        await send('Fetch.fulfillRequest', {
          requestId: failedRequest.requestId,
          responseCode: 503,
          responseHeaders: [{ name: 'Content-Type', value: 'application/json' }],
          body: Buffer.from(JSON.stringify({ detail: 'Синтетическая ошибка API' })).toString('base64')
        });
        await send('Fetch.disable');
        await waitFor(`document.querySelector('[data-slot-error]').textContent.includes('Синтетическая ошибка API')`);
        if (!await evaluate(`document.querySelector('[data-slot-dialog]').open && !document.querySelector('[data-save-slot]').disabled && !document.querySelector('[data-save-slot] dna-loader[data-action-indicator]')`)) throw Error('Forced API error did not clear the loader and leave the form ready for retry');
        await send('Fetch.enable', { patterns: [{ urlPattern: '*/api/admin/slots/bulk*', requestStage: 'Request' }] });
        const validationRequest = waitForEvent('Fetch.requestPaused', request => request.request.url.includes('/api/admin/slots/bulk'));
        await click('[data-save-slot]');
        const validation = await validationRequest;
        await send('Fetch.fulfillRequest', { requestId: validation.requestId, responseCode: 422,
          responseHeaders: [{ name: 'Content-Type', value: 'application/json' }],
          body: Buffer.from(JSON.stringify({ detail: [{ msg: 'Проверьте время' }] })).toString('base64') });
        await send('Fetch.disable');
        await waitFor(`document.querySelector('[data-slot-error]').textContent.includes('Проверьте время')`);
        await send('Fetch.enable', { patterns: [{ urlPattern: '*/api/admin/slots/bulk*', requestStage: 'Request' }] });
        const networkRequest = waitForEvent('Fetch.requestPaused', request => request.request.url.includes('/api/admin/slots/bulk'));
        await click('[data-save-slot]');
        const network = await networkRequest;
        await send('Fetch.failRequest', { requestId: network.requestId, errorReason: 'InternetDisconnected' });
        await send('Fetch.disable');
        await waitFor(`document.querySelector('[data-slot-error]').textContent.includes('подключиться')`);
        if (!await evaluate(`document.querySelector('[data-slot-dialog]').open && !document.querySelector('[data-save-slot]').disabled`)) throw Error('Network error did not leave the form ready for retry');
        await click('[data-save-slot]');
        await waitFor(`!document.querySelector('[data-slot-dialog]').open || !!document.querySelector('[data-slot-error]').textContent`);
        const retryFormState = await evaluate(`({open:document.querySelector('[data-slot-dialog]').open,error:document.querySelector('[data-slot-error]').textContent,dates:state.createDates,start:document.querySelector('[data-slot-form] [name="start"]').value,end:document.querySelector('[data-slot-form] [name="end"]').value})`);
        if (retryFormState.open) throw Error('Schedule retry was rejected: ' + JSON.stringify(retryFormState));
        const retrySave = await evaluate("fetch('/api/admin/schedule?from=" + retryDate + "&to=" + retryDate + "&timezone='+encodeURIComponent(state.timezone)).then(r=>r.json()).then(x=>(x.slots||[]).some(s=>s.date==='" + retryDate + "'&&s.start==='12:00'))");
        if (!retrySave) throw Error('Schedule retry save was not visible after reloading the schedule API');
        await chooseDate('[data-date-picker]', 1);
        await waitFor(`!!document.querySelector('.calendar-slot--free')`);
        await click('.calendar-slot--free');
        await waitFor(`document.querySelector('[data-slot-dialog]').open`);
        await screenshot('slot-edit-390');
        await fill('[data-edit-end]', '10:30');
        await click('[data-save-slot]'); await waitFor(`!document.querySelector('[data-slot-dialog]').open`);
        await waitFor(`document.querySelector('.calendar-slot--free')?.textContent.includes('10:30')`);
        await click('.calendar-slot--free');
        await evaluate('window.confirm=()=>true');
        await click('[data-delete-slot]'); await waitFor(`!document.querySelector('[data-slot-dialog]').open`);
        await chooseDate('[data-date-picker]', 3);
        await waitFor(`!!document.querySelector('.calendar-slot--booked')`);
        await click('.calendar-slot--booked');
        await waitFor(`document.querySelector('[data-detail-name]').textContent === 'Тестовый клиент'`);
        await screenshot('appointment-390');
        await click('[data-start-cancel]');
        await waitFor(`!document.querySelector('[data-cancel-panel]').hidden`);
        await click('[data-cancel-back]'); await click('[data-close-appointment]');
        await mobileNav('[data-console-view="services"]');
        await waitFor(`!!document.querySelector('[data-service-list] form [name="price_rubles"]')`);
        const servicePrice = await evaluate(`(() => {const e=document.querySelector('[data-service-list] form [name="price_rubles"]');return {id: e.form.querySelector('h3').textContent, rubles: Math.round(Number(e.value.replace(',', '.'))*100)/100+1};})()`);
        await fill('[data-service-list] form [name="price_rubles"]', servicePrice.rubles); await submit('[data-service-list] form');
        await waitFor(`document.querySelector('[data-console-notification]')?.textContent.includes('Изменения сохранены')`);
        const savedPrice = await evaluate(`fetch('/api/admin/services').then(r=>r.json()).then(x=>(x.services||[]).some(s=>s.title===${JSON.stringify(servicePrice.id)} && Number(s.price_cents)===${Math.round(servicePrice.rubles * 100)}))`);
        if (!savedPrice) throw Error('Service price was not visible after reloading services API');
        await mobileNav('[data-console-view="programs"]');
        await waitFor(`!!document.querySelector('[data-template-create] [name="title"]')`);
        await fill('[data-template-create] [name="title"]', 'Тестовый шаблон'); await submit('[data-template-create]');
        await waitFor(`document.querySelector('[data-template-list] form [name="title"]')?.value === 'Тестовый шаблон'`);
        const templateSaved = await evaluate(`fetch('/api/admin/task-templates').then(r=>r.json()).then(x=>(x.templates||[]).some(t=>t.title==='Тестовый шаблон'))`);
        if (!templateSaved) throw Error('Created template was not visible after reloading templates API');
        await fill('[data-template-list] form [name="title"]', 'Изменённый шаблон'); await submit('[data-template-list] form');
        await waitFor(`document.querySelector('[data-template-list] h3')?.textContent.includes('Изменённый шаблон')`);
        const updatedTemplate = await evaluate(`fetch('/api/admin/task-templates').then(r=>r.json()).then(x=>(x.templates||[]).some(t=>t.title==='Изменённый шаблон'))`);
        if (!updatedTemplate) throw Error('Edited template was not visible after reloading templates API');
        await mobileNav('[data-console-view="materials"]');
        await waitFor(`!!document.querySelector('[data-material-create] [name="title"]')`);
        await fill('[data-material-create] [name="title"]', 'Тестовый материал');
        await fill('[data-material-create] [name="content"]', 'Тест'); await submit('[data-material-create]');
        await waitFor(`document.querySelector('[data-material-list] form [name="title"]')?.value === 'Тестовый материал'`);
        const materialSaved = await evaluate(`fetch('/api/admin/materials').then(r=>r.json()).then(x=>(x.materials||[]).some(m=>m.title==='Тестовый материал'))`);
        if (!materialSaved) throw Error('Created material was not visible after reloading materials API');
        await fill('[data-material-list] form [name="title"]', 'Изменённый материал'); await submit('[data-material-list] form');
        await waitFor(`document.querySelector('[data-material-list] h3')?.textContent.includes('Изменённый материал')`);
        const updatedMaterial = await evaluate(`fetch('/api/admin/materials').then(r=>r.json()).then(x=>(x.materials||[]).some(m=>m.title==='Изменённый материал'))`);
        if (!updatedMaterial) throw Error('Edited material was not visible after reloading materials API');
        await mobileNav('[data-console-view="settings"]');
        await waitFor(`!!document.querySelector('[data-settings-form] [name="contact_phone"]')`);
        if (await evaluate(`!!document.querySelector('[data-settings-form] [name="clinic_timezone"]')`)) throw Error('Timezone must be fixed');
        await submit('[data-settings-form]');
        await waitFor(`fetch('/api/admin/settings').then(r=>r.json()).then(x=>x.clinic_timezone === 'Europe/Moscow')`);
        await evaluate(`localStorage.setItem('qa-platform','android')`);
        await navigate('/miniapp/');
        await waitFor(`!!document.querySelector('.miniapp-service-grid button')`);
        if (await evaluate('Telegram.WebApp.platform') !== 'android') throw Error('Android emulation failed');
        await click('.miniapp-service-grid button');
        await waitFor(`!!document.querySelector('.miniapp-date.is-available')`);
        await click('.miniapp-date.is-available');
        await waitFor(`!!document.querySelector('.miniapp-slot')`);
        await screenshot('client-available-android-390');
        await evaluate(`localStorage.removeItem('qa-platform')`);
      }
      await navigate('/miniapp/'); await waitFor(`!!document.querySelector('a[href="/admin/"]')`);
    }
    await evaluate(`localStorage.setItem('qa-no-telegram','1')`);
    for (const width of [375, 1024]) {
      await send('Emulation.setDeviceMetricsOverride', { width, height: 844, deviceScaleFactor: 1, mobile: width < 600 });
      await send('Emulation.setTouchEmulationEnabled', width < 600 ? { enabled: true, maxTouchPoints: 1 } : { enabled: false });
      await navigate('/admin/');
      await waitFor(`typeof state !== 'undefined' && !!state.csrf`);
      if (await evaluate(`document.documentElement.classList.contains('telegram-webapp')`)) throw Error('Browser mode failed');
      await screenshot('browser-admin-' + width);
    }
    await evaluate(`localStorage.removeItem('qa-no-telegram')`);
    console.log('Browser smoke passed. Screenshots: ' + output);
  } finally {
    if (ws) ws.close();
    chrome.kill();
  }
})().catch(error => { console.error(error); process.exitCode = 1; });
