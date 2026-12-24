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
    ws.onmessage = event => {
      const message = JSON.parse(event.data);
      if (!pending.has(message.id)) return;
      const [resolve, reject] = pending.get(message.id);
      pending.delete(message.id);
      message.error ? reject(message.error) : resolve(message.result);
    };
    const send = (method, params = {}) => new Promise((resolve, reject) => {
      const id = ++sequence; pending.set(id, [resolve, reject]); ws.send(JSON.stringify({ id, method, params }));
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
    const click = async selector => { await evaluate(`document.querySelector(${JSON.stringify(selector)}).click()`); await delay(300); };
    await send('Page.enable');
    await send('Network.enable');
    await send('Network.setBlockedURLs', { urls: ['https://telegram.org/*', 'https://fonts.googleapis.com/*', 'https://fonts.gstatic.com/*'] });
    await send('Page.addScriptToEvaluateOnNewDocument', { source: `if(localStorage.getItem('qa-no-telegram')!=='1'){window.__tgEvents={};window.__tgColors={};window.Telegram={WebApp:{get platform(){return localStorage.getItem('qa-platform') || (innerWidth<600?'ios':'tdesktop')},initData:${JSON.stringify(initData)},get safeAreaInset(){return innerWidth<600?{top:20,bottom:16}:{top:0,bottom:0}},get contentSafeAreaInset(){return innerWidth<600?{top:48,bottom:0}:{top:0,bottom:0}},ready(){},onEvent(n,f){window.__tgEvents[n]=f},requestFullscreen(){this.isFullscreen=true},setHeaderColor(c){window.__tgColors.header=c},setBackgroundColor(c){window.__tgColors.background=c},setBottomBarColor(c){window.__tgColors.bottom=c}}};}` });
    await navigate('/miniapp/');
    await waitFor(`!!document.querySelector('a[href="/admin/"]')`);
    for (const width of [320, 360, 375, 390, 430, 768, 1024, 1440, 1920]) {
      await send('Emulation.setDeviceMetricsOverride', { width, height: width < 600 ? 844 : 900, deviceScaleFactor: 1, mobile: width < 600 });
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
      await click('[data-view-link="schedule"]'); await check('schedule ' + width); await screenshot('schedule-' + width);
      if (width === 390) {
        const mobileNav = async selector => {
          await click('[data-sidebar-toggle]');
          if (await evaluate(`document.querySelector('[data-sidebar-toggle]').getAttribute('aria-expanded')`) !== 'true') throw Error('Mobile menu did not open');
          await click(selector);
        };
        await mobileNav('[data-view-link="overview"]');
        await screenshot('overview-390');
        await mobileNav('[data-view-link="appointments"]');
        await waitFor(`!document.querySelector('[data-view="appointments"]').hidden`);
        await screenshot('appointments-390');
        for (const name of ['clients','orders','consultations','services','programs','materials','payments','settings','analytics','audit']) {
          await mobileNav(`[data-console-view="${name}"]`);
          await waitFor(`!document.querySelector('[data-view="${name}"]').hidden`);
          await check(name);
          await screenshot('admin-' + name + '-390');
        }
        await mobileNav('[data-view-link="schedule"]'); await click('[data-open-add]');
        await check('slot dialog'); await screenshot('slot-dialog-390');
        await evaluate(`(() => { const set=(s,v)=>{const e=document.querySelector(s);e.value=v;e.dispatchEvent(new Event('input',{bubbles:true}))}; document.querySelector('[data-date-chips] button')?.click();set('[data-add-date-input]','2045-06-12');document.querySelector('[data-add-date]').click();set('[data-slot-form] [name="start"]','10:00');set('[data-slot-form] [name="end"]','11:00'); })()`);
        await click('[data-save-slot]'); await waitFor(`!document.querySelector('[data-slot-dialog]').open`);
        await click('[data-open-add]');
        await waitFor(`document.querySelector('[data-slot-dialog]').open`);
        await evaluate(`(() => { const set=(s,v)=>{const e=document.querySelector(s);e.value=v;e.dispatchEvent(new Event('input',{bubbles:true}))}; document.querySelector('[data-date-chips] button')?.click();set('[data-add-date-input]','2045-06-12');document.querySelector('[data-add-date]').click();set('[data-slot-form] [name="start"]','10:00');set('[data-slot-form] [name="end"]','11:00'); })()`);
        await click('[data-save-slot]'); await waitFor(`document.querySelector('[data-slot-error]').textContent.length > 0`);
        if (!await evaluate(`document.querySelector('[data-slot-dialog]').open && !document.querySelector('[data-save-slot]').disabled`)) throw Error('Error recovery failed');
        await click('[data-close-slot]');
        await evaluate(`(() => {const e=document.querySelector('[data-date-picker]');e.value='2045-06-12';e.dispatchEvent(new Event('change',{bubbles:true}));})()`);
        await waitFor(`!!document.querySelector('.calendar-slot--free')`);
        await click('.calendar-slot--free');
        await waitFor(`document.querySelector('[data-slot-dialog]').open`);
        await screenshot('slot-edit-390');
        await evaluate(`(() => {const e=document.querySelector('[data-edit-end]');e.value='11:30';e.dispatchEvent(new Event('input',{bubbles:true}));})()`);
        await click('[data-save-slot]'); await waitFor(`!document.querySelector('[data-slot-dialog]').open`);
        await waitFor(`document.querySelector('.calendar-slot--free')?.textContent.includes('11:30')`);
        await click('.calendar-slot--free');
        await evaluate('window.confirm=()=>true');
        await click('[data-delete-slot]'); await waitFor(`!document.querySelector('[data-slot-dialog]').open`);
        await evaluate(`(() => {const e=document.querySelector('[data-date-picker]');e.value='2045-06-13';e.dispatchEvent(new Event('change',{bubbles:true}));})()`);
        await waitFor(`!!document.querySelector('.calendar-slot--booked')`);
        await click('.calendar-slot--booked');
        await waitFor(`document.querySelector('[data-detail-name]').textContent === 'Тестовый клиент'`);
        await screenshot('appointment-390');
        await click('[data-start-cancel]');
        await waitFor(`!document.querySelector('[data-cancel-panel]').hidden`);
        await click('[data-cancel-back]'); await click('[data-close-appointment]');
        await mobileNav('[data-console-view="services"]');
        await waitFor(`!!document.querySelector('[data-service-list] form [name="price_cents"]')`);
        const newPrice = await evaluate(`(() => {const e=document.querySelector('[data-service-list] form [name="price_cents"]');window.__oldServiceForm=e.form;e.value=String(Number(e.value)+100);e.form.requestSubmit();return Number(e.value);})()`);
        await waitFor(`document.querySelector('[data-service-list] form') !== window.__oldServiceForm && Number(document.querySelector('[data-service-list] form [name="price_cents"]')?.value) === ${newPrice}`);
        await mobileNav('[data-console-view="programs"]');
        await waitFor(`!!document.querySelector('[data-template-create] [name="title"]')`);
        await evaluate(`(() => {const f=document.querySelector('[data-template-create]');f.querySelector('[name="title"]').value='Тестовый шаблон';f.requestSubmit();})()`);
        await waitFor(`document.querySelector('[data-template-list] form [name="title"]')?.value === 'Тестовый шаблон'`);
        await evaluate(`(() => {const f=document.querySelector('[data-template-list] form');f.querySelector('[name="title"]').value='Изменённый шаблон';f.requestSubmit();})()`);
        await waitFor(`document.querySelector('[data-template-list] h3')?.textContent.includes('Изменённый шаблон')`);
        await mobileNav('[data-console-view="materials"]');
        await waitFor(`!!document.querySelector('[data-material-create] [name="title"]')`);
        await evaluate(`(() => {const f=document.querySelector('[data-material-create]');f.querySelector('[name="title"]').value='Тестовый материал';f.querySelector('[name="content"]').value='Тест';f.requestSubmit();})()`);
        await waitFor(`document.querySelector('[data-material-list] form [name="title"]')?.value === 'Тестовый материал'`);
        await evaluate(`(() => {const f=document.querySelector('[data-material-list] form');f.querySelector('[name="title"]').value='Изменённый материал';f.requestSubmit();})()`);
        await waitFor(`document.querySelector('[data-material-list] h3')?.textContent.includes('Изменённый материал')`);
        await mobileNav('[data-console-view="settings"]');
        await waitFor(`!!document.querySelector('[data-settings-form] [name="reservation_ttl_seconds"]')`);
        const ttl = await evaluate(`(() => {const e=document.querySelector('[data-settings-form] [name="reservation_ttl_seconds"]');e.value=String(Number(e.value)+1);e.form.requestSubmit();return Number(e.value);})()`);
        await waitFor(`fetch('/api/admin/settings').then(r=>r.json()).then(x=>x.reservation_ttl_seconds === ${ttl})`);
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
