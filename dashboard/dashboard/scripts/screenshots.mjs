// Navigation check + screenshots of the running static export, through headless Edge or Chrome over the DevTools Protocol.
// Usage: node scripts/screenshots.mjs [baseUrl]   (serve out/ first: node scripts/serve-out.mjs)
// Node built-ins only (global WebSocket and fetch). Writes screenshots/*.png and screenshots/index.html.
import { execFileSync, spawn } from 'node:child_process';
import { existsSync, mkdirSync, mkdtempSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const base = process.argv[2] ?? 'http://127.0.0.1:4173';
const outDir = join(dirname(fileURLToPath(import.meta.url)), '..', 'screenshots');
const PORT = 9333;
const W = 1440;
const H = 900;
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

const browser = [
  'C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe',
  'C:\\Program Files\\Microsoft\\Edge\\Application\\msedge.exe',
  'C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe',
].find(existsSync);
if (!browser) throw new Error('No Edge or Chrome found');

mkdirSync(outDir, { recursive: true });
const profile = mkdtempSync(join(tmpdir(), 'dp-shots-'));
const proc = spawn(browser, ['--headless=new', `--remote-debugging-port=${PORT}`, `--user-data-dir=${profile}`, '--no-first-run', '--force-device-scale-factor=1', 'about:blank'], { stdio: 'ignore' });

// ---- DevTools Protocol ----
let ws;
let nextId = 0;
const pending = new Map();
const listeners = new Set();
const send = (method, params = {}) =>
  new Promise((resolve, reject) => {
    const id = ++nextId;
    pending.set(id, { resolve, reject });
    ws.send(JSON.stringify({ id, method, params }));
  });
const once = (method) =>
  new Promise((resolve) => {
    const f = (m) => m.method === method && (listeners.delete(f), resolve(m.params));
    listeners.add(f);
  });
async function evaluate(expression) {
  const r = await send('Runtime.evaluate', { expression, returnByValue: true, awaitPromise: true });
  if (r.exceptionDetails) throw new Error(`page script failed: ${r.exceptionDetails.exception?.description ?? r.exceptionDetails.text}`);
  return r.result.value;
}
async function waitFor(expression, what, ms = 10000) {
  const end = Date.now() + ms;
  while (Date.now() < end) {
    if (await evaluate(expression)) return;
    await sleep(100);
  }
  throw new Error(`timed out waiting for ${what}`);
}

// Console errors, uncaught exceptions and failed requests, listed at the end under the step that caused them.
let where = 'start';
const issues = [];
function watch(m) {
  const p = m.params;
  if (m.method === 'Runtime.exceptionThrown') issues.push({ where, what: `exception: ${p.exceptionDetails.exception?.description ?? p.exceptionDetails.text}` });
  if (m.method === 'Runtime.consoleAPICalled' && p.type === 'error') issues.push({ where, what: `console.error: ${p.args.map((a) => a.value ?? a.description).join(' ')}` });
  if (m.method === 'Network.responseReceived' && p.response.status >= 400) issues.push({ where, what: `HTTP ${p.response.status} ${p.response.url}` });
  if (m.method === 'Network.loadingFailed') issues.push({ where, what: `request failed: ${p.errorText} ${p.requestId}` });
}

async function goto(path) {
  const loaded = once('Page.loadEventFired');
  await send('Page.navigate', { url: base + path });
  await loaded;
}

const readyExpr = (lang) => `(() => {
  const m = document.querySelector('main');
  if (!m || document.documentElement.lang !== '${lang}') return false;
  if (m.querySelector('[aria-busy="true"], .skeleton, .ask-pending')) return false;
  if (!document.querySelector('.topbar-sources span')) return false;
  return !!m.querySelector('h1, .ask-page');
})()`;

// The page has settled: no loading marker, top bar loaded, fonts in. Checked twice, 400 ms apart, so a late re-render is caught.
async function waitReady(lang = 'en', content) {
  for (let i = 0; i < 2; i++) {
    await waitFor(readyExpr(lang), 'the page to finish loading');
    if (content) await waitFor(`!!document.querySelector(${JSON.stringify(content)})`, `content "${content}"`);
    await evaluate('document.fonts.ready.then(() => true)');
    await sleep(400);
  }
}

const probe = () =>
  evaluate(`({
    path: location.pathname + location.search,
    h1: document.querySelector('main h1')?.textContent ?? null,
    error: document.querySelector('main .notice[role=alert], main .ask-error')?.innerText.replace(/\\s+/g, ' ') ?? null,
    theme: document.documentElement.dataset.theme,
    lang: document.documentElement.lang,
  })`);

const click = (sel) => evaluate(`(() => { const e = document.querySelector(${JSON.stringify(sel)}); if (!e) return false; e.click(); return true; })()`);
async function type(sel, text) {
  if (!(await evaluate(`(() => { const e = document.querySelector(${JSON.stringify(sel)}); if (!e) return false; e.focus(); return true; })()`))) throw new Error(`no input ${sel}`);
  await send('Input.insertText', { text });
}

// ---- Navigation check ----
const nav = [];
/** `act` follows the link; the step passes when the address starts with `prefix`, `content` shows, `text` (if any) is in main, and no error panel is up. */
async function step(name, { act, prefix, content, text }) {
  where = `nav: ${name}`;
  try {
    await act();
    await waitFor(`(location.pathname + location.search).startsWith(${JSON.stringify(prefix)})`, `address ${prefix}`);
    await sleep(200);
    await waitReady('en', content);
    const p = await probe();
    const shown = text ? await evaluate(`document.querySelector('main').innerText.includes(${JSON.stringify(text)})`) : true;
    const pass = !p.error && shown;
    nav.push({ name, pass, saw: `${p.path} | h1: ${p.h1} | error panel: ${p.error ?? 'none'}${shown ? '' : ` | text "${text}" missing`}` });
  } catch (e) {
    nav.push({ name, pass: false, saw: `${e.message} | ${JSON.stringify(await probe().catch(() => null))}` });
  }
}
const follow = (sel) => async () => {
  if (!(await click(sel))) throw new Error(`no link ${sel} on the page`);
};
async function openAt(path, lang = 'en') {
  await goto(path);
  await waitReady(lang);
}

async function navigationCheck() {
  const { identifier } = await send('Page.addScriptToEvaluateOnNewDocument', { source: `try{localStorage.setItem('dp-theme','dark');localStorage.setItem('dp-lang','en')}catch(e){}` });
  const alertId = 'W-20261116-0001';

  await openAt('/');
  await step('brief -> alert detail (View explanation on an alert card)', { act: follow('.card a[href^="/alert/?id="]'), prefix: '/alert/?id=W-', content: '.alert-head' });
  const here = await probe();
  const id = new URLSearchParams(here.path.split('?')[1]).get('id') ?? alertId;

  await step('alert detail -> ask (Ask follow-up, alert_id)', { act: follow('a[href^="/ask/?alert_id="]'), prefix: `/ask/?alert_id=${id}`, content: '.ask-page' });
  await step('ask (opened with alert_id) answers a typed question', {
    act: async () => {
      await type('.ask-bar input', 'How is revenue doing in the North this week?');
      await click('.ask-bar button[type=submit]');
    },
    prefix: `/ask/?alert_id=${id}`, content: '.ask-answer',
  });
  await step('ask -> audit log (log ID link in the sources)', { act: follow('.ask-sources a[href^="/log/?id="]'), prefix: '/log/?id=A-', content: '.page.log h1', text: 'A-' });

  await openAt('/');
  await step('brief -> ask (ask bar)', {
    act: async () => {
      await type('.askbar input[name=q]', 'How is revenue doing in the North this week?');
      await click('.askbar button[type=submit]');
    },
    prefix: '/ask/?q=', content: '.ask-answer',
  });

  await step('side nav -> /report/', { act: follow('.rail a[href="/report/"]'), prefix: '/report/', content: '.report-tile' });
  await step('side nav -> /log/', { act: follow('.rail a[href="/log/"]'), prefix: '/log/', content: '.log-table' });
  await step('side nav -> /ask/', { act: follow('.rail a[href="/ask/"]'), prefix: '/ask/', content: '.ask-page' });
  await step('side nav -> /', { act: follow('.rail a[href="/"]'), prefix: '/', content: '.cards' });
  await step('side nav -> /alert/', { act: follow('.rail a[href^="/alert"]'), prefix: '/alert/', content: '.alert-head' });

  await openAt('/log/');
  await step('log list: log ID link -> its record (/log/?id=)', { act: follow('.log-table a[href^="/log/?id="]'), prefix: '/log/?id=', content: '.page.log h1', text: '-2026' });
  await openAt(`/alert/?id=${alertId}`);
  await step('alert detail -> audit log (log ID link)', { act: follow('a[href^="/log/?id="]'), prefix: '/log/?id=', content: '.page.log h1', text: alertId });
  await send('Page.removeScriptToEvaluateOnNewDocument', { identifier });
}

// ---- Screenshots ----
const written = [];
async function fullShot(file, media) {
  await send('Emulation.setEmulatedMedia', { media: media ?? '' });
  const metrics = (h) => send('Emulation.setDeviceMetricsOverride', { width: W, height: h, deviceScaleFactor: 1, mobile: false });
  // Only main scrolls (and the ask thread inside it), so grow the window by what they hide.
  const measure = () =>
    evaluate(`(() => { let extra = 0; for (const el of document.querySelectorAll('main, main *')) { const s = getComputedStyle(el);
      if ((s.overflowY === 'auto' || s.overflowY === 'scroll') && el.scrollHeight > el.clientHeight) extra = Math.max(extra, el.scrollHeight - el.clientHeight); }
      return Math.max(document.documentElement.scrollHeight, innerHeight + extra); })()`);
  await metrics(H);
  await sleep(200);
  let h = Math.max(H, await measure());
  await metrics(h);
  await sleep(500);
  const again = await measure();
  if (again > h) {
    h = again;
    await metrics(h);
    await sleep(500);
  }
  const { data } = await send('Page.captureScreenshot', { format: 'png' });
  writeFileSync(join(outDir, file), Buffer.from(data, 'base64'));
  written.push(file);
  await send('Emulation.setEmulatedMedia', { media: '' });
  console.log(`  ${file}  ${W}x${h}`);
}

const all = [['dark', 'en'], ['dark', 'vi'], ['light', 'en'], ['light', 'vi']];
const darkOnly = [['dark', 'en'], ['dark', 'vi']];
const ask = {
  answered: { en: 'How is revenue doing in the North this week?', vi: 'Doanh thu miền Bắc tuần này thế nào?' },
  refused: { en: 'What will the share price forecast be?', vi: 'Dự báo cổ phiếu Nestlé thế nào?' },
  insufficient: { en: 'Why did market share fall?', vi: 'Vì sao thị phần giảm?' },
  clarify: { en: 'How many days of cover do we have?', vi: 'Tồn kho còn bao nhiêu ngày?' },
};
const askUrl = (kind, lang) => `/ask/?q=${encodeURIComponent(ask[kind][lang])}`;
// [screen-state, combos, address (per language), content to wait for, emulated media]
const shots = [
  ['brief-default', all, () => '/', '.cards'],
  ['alert-W-20261116-0001', all, () => '/alert/?id=W-20261116-0001', '.alert-head'],
  ['alert-W-20261116-0003', all, () => '/alert/?id=W-20261116-0003', '.alert-head'],
  ['ask-answered', all, (l) => askUrl('answered', l), '.ask-answer'],
  ['log-list', all, () => '/log/', '.log-table'],
  ['log-record', all, () => '/log/?id=W-20261116-0001', '.page.log h1'],
  ['report-default', all, () => '/report/', '.report-tile'],
  ['ask-refused', darkOnly, (l) => askUrl('refused', l), '.ask-refusal'],
  ['ask-insufficient', darkOnly, (l) => askUrl('insufficient', l), '.ask-evidence'],
  ['ask-clarify', darkOnly, (l) => askUrl('clarify', l), '.ask-clarify'],
  ['brief-quiet', darkOnly, () => '/?mock=quiet', '.notice'],
  ['brief-data_error', darkOnly, () => '/?mock=data_error', '.notice .tag'],
  ['report-printed', darkOnly, () => '/report/', '.report-tile', 'print'],
];

async function screenshots() {
  for (const [theme, lang] of all) {
    const { identifier } = await send('Page.addScriptToEvaluateOnNewDocument', { source: `try{localStorage.setItem('dp-theme','${theme}');localStorage.setItem('dp-lang','${lang}')}catch(e){}` });
    for (const [name, combos, url, content, media] of shots) {
      if (!combos.some(([t, l]) => t === theme && l === lang)) continue;
      const file = `${name}-${theme}-${lang}.png`;
      where = file;
      await goto(url(lang));
      await waitReady(lang, content);
      const p = await probe();
      if (p.theme !== theme || p.lang !== lang) throw new Error(`${file}: page shows theme ${p.theme}, lang ${p.lang}`);
      await fullShot(file, media);
    }
    await send('Page.removeScriptToEvaluateOnNewDocument', { identifier });
  }
}

function writeIndex() {
  const groups = {};
  for (const f of written) (groups[f.split('-')[0]] ??= []).push(f);
  const body = ['brief', 'alert', 'ask', 'log', 'report']
    .filter((g) => groups[g])
    .map((g) => `<h2>${g}</h2>\n<div class="grid">\n${groups[g].map((f) => `<figure><a href="${f}"><img src="${f}" alt="${f}" loading="lazy"></a><figcaption>${f}</figcaption></figure>`).join('\n')}\n</div>`)
    .join('\n');
  writeFileSync(join(outDir, 'index.html'), `<!doctype html>
<html lang="en"><head><meta charset="utf-8"><title>DataPulse dashboard screenshots</title>
<style>
body{font:14px/1.4 system-ui,sans-serif;margin:24px;background:#f4f4f4;color:#111}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(420px,1fr));gap:16px;align-items:start}
figure{margin:0;background:#fff;border:1px solid #ccc;padding:8px}
img{width:100%;height:auto;display:block;border:1px solid #ddd}
figcaption{margin-top:6px;font-family:ui-monospace,monospace;word-break:break-all}
</style></head><body>
<h1>DataPulse dashboard screenshots (${written.length})</h1>
${body}
</body></html>
`);
}

// ---- Run ----
let failed = null;
try {
  let targets;
  for (let i = 0; i < 100 && !targets; i++) {
    targets = await fetch(`http://127.0.0.1:${PORT}/json/list`).then((r) => r.json()).catch(() => null);
    if (!targets) await sleep(100);
  }
  const page = targets?.find((t) => t.type === 'page');
  if (!page) throw new Error('browser did not start');
  ws = new WebSocket(page.webSocketDebuggerUrl);
  await new Promise((resolve, reject) => ((ws.onopen = resolve), (ws.onerror = reject)));
  ws.onmessage = (e) => {
    const m = JSON.parse(e.data);
    if (m.id) {
      const p = pending.get(m.id);
      pending.delete(m.id);
      m.error ? p.reject(new Error(`${m.error.message}`)) : p.resolve(m.result);
    } else {
      watch(m);
      for (const f of [...listeners]) f(m);
    }
  };
  for (const d of ['Page', 'Runtime', 'Network']) await send(`${d}.enable`);
  await send('Emulation.setDeviceMetricsOverride', { width: W, height: H, deviceScaleFactor: 1, mobile: false });

  console.log('NAVIGATION CHECK');
  await navigationCheck();
  for (const n of nav) console.log(`${n.pass ? 'PASS' : 'FAIL'}  ${n.name}\n      ${n.saw}`);
  console.log('SCREENSHOTS');
  await screenshots();
  writeIndex();
  console.log(`${written.length} PNG files, ${join(outDir, 'index.html')}`);
  const seen = new Set();
  console.log('BROWSER ISSUES (console errors, exceptions, requests with status >= 400)');
  for (const i of issues) if (!seen.has(i.what) && seen.add(i.what)) console.log(`  [${i.where}] ${i.what}`);
} catch (e) {
  failed = e;
} finally {
  try {
    ws?.close();
  } catch {}
  try {
    execFileSync('taskkill', ['/PID', String(proc.pid), '/T', '/F'], { stdio: 'ignore' });
  } catch {}
  await sleep(500);
  try {
    rmSync(profile, { recursive: true, force: true });
  } catch {}
}
if (failed) {
  console.error(failed);
  process.exit(1);
}
process.exit(0);
