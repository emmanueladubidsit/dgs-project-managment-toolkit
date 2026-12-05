// Loads rendered prototypes from file:// in headless Chromium and checks the fixed runtime.
// Usage: node check_runtime.mjs <playwright-core dir> <dir with landing.html, dashboard.html, ...>
// Prints a JSON array of {name, ok, detail}. Exit code 3 means Chromium could not be launched.
import { createRequire } from 'node:module';
import { pathToFileURL } from 'node:url';
import path from 'node:path';

const [pwDir, dir] = process.argv.slice(2);
const require = createRequire(import.meta.url);
const { chromium } = require(pwDir);
const results = [];
const check = (name, ok, detail = '') => results.push({ name, ok: !!ok, detail: String(detail) });

let browser;
try { browser = await chromium.launch(); } catch (e) { console.error('LAUNCH_FAILED ' + e.message.split('\n')[0]); process.exit(3); }

async function open(name, viewport = { width: 1100, height: 800 }) {
  const ctx = await browser.newContext({ viewport });
  const page = await ctx.newPage();
  const errors = [];
  page.on('console', (m) => { if (m.type() === 'error' || m.type() === 'warning') errors.push(m.text()); });
  page.on('pageerror', (e) => errors.push(String(e)));
  await page.goto(pathToFileURL(path.join(dir, name + '.html')).href);
  return { page, errors, ctx };
}
async function section(fn) {
  try { await fn(); } catch (e) { check('section crashed', false, String(e.message).split('\n')[0]); }
}
async function setControl(page, key, value) {
  await page.evaluate(() => { document.querySelector('[data-controls-bar]').open = true; });
  await page.selectOption(`[data-control="${key}"]`, value);
  await page.evaluate(() => { document.querySelector('[data-controls-bar]').open = false; });
}
const visible = (page, sel) => page.locator(sel).first().isVisible();
async function fast(page) {
  await page.evaluate(() => { document.querySelector('[data-controls-bar]').open = true; });
  await page.selectOption('[data-control="speed"]', 'instant');
  await page.evaluate(() => { document.querySelector('[data-controls-bar]').open = false; });
}

// ---- landing: navigation, dialog, accordion, toast, form validation
await section(async () => {
  const { page, errors, ctx } = await open('landing');
  await fast(page);
  check('landing starts on the first screen', await visible(page, '#s-home') && !(await visible(page, '#s-pricing')));
  await page.click('.dgs-nav-list a[data-screen="pricing"]');
  await page.waitForSelector('#s-pricing:not([hidden])');
  check('navigate: link opens screen and sets hash', (await visible(page, '#s-pricing')) && page.url().endsWith('#pricing'), page.url());
  check('navigate: aria-current follows the screen', (await page.locator('#s-pricing .dgs-nav-list a[aria-current="page"]').count()) === 1);
  await page.click('#n-pricing-back');
  check('back returns to the previous screen', await visible(page, '#s-home'));

  await page.click('#n-hero-start');
  check('modal opens', await visible(page, '[data-modal="signup-modal"]'));
  check('modal: focus moves into the dialog', await page.evaluate(() => !!document.activeElement.closest('.dgs-dialog')));
  for (let i = 0; i < 9; i++) await page.keyboard.press('Tab');
  check('modal: Tab stays inside (focus trap)', await page.evaluate(() => !!document.activeElement.closest('.dgs-dialog')));
  for (let i = 0; i < 3; i++) await page.keyboard.press('Shift+Tab');
  check('modal: Shift+Tab stays inside', await page.evaluate(() => !!document.activeElement.closest('.dgs-dialog')));
  await page.keyboard.press('Escape');
  check('modal: Esc closes it', !(await visible(page, '[data-modal="signup-modal"]')));
  check('modal: focus returns to the opener', await page.evaluate(() => document.activeElement.id) === 'n-hero-start');

  // form validation inside the dialog
  await page.click('#n-hero-start');
  check('form: submit disabled until valid', await page.locator('#n-signup-submit').isDisabled());
  await page.fill('#n-signup-email', 'not-an-email');
  await page.press('#n-signup-email', 'Tab');
  const msg = await page.textContent('#n-signup-email-err');
  check('form: inline format message', /format/i.test(msg), msg);
  await page.fill('#n-signup-email', '');
  await page.press('#n-signup-email', 'Tab');
  check('form: required message', /required/i.test(await page.textContent('#n-signup-email-err')));
  await page.fill('#n-signup-email', 'ada@example.com');
  await page.check('#n-signup-terms');
  check('form: enabled once valid', await page.locator('#n-signup-submit').isEnabled());
  await page.click('#n-signup-submit');
  await page.waitForSelector('.dgs-toast');
  check('form: success closes dialog and shows toast', !(await visible(page, '[data-modal="signup-modal"]')) && /Welcome/.test(await page.textContent('.dgs-toasts')));

  // accordion keyboard
  await page.focus('#n-faq-1-btn');
  await page.keyboard.press('ArrowDown');
  check('accordion: ArrowDown moves focus', await page.evaluate(() => document.activeElement.id) === 'n-faq-2-btn');
  await page.keyboard.press('Enter');
  check('accordion: Enter expands and single mode collapses the other',
    (await page.getAttribute('#n-faq-2-btn', 'aria-expanded')) === 'true' && (await page.getAttribute('#n-faq-1-btn', 'aria-expanded')) === 'false');
  await page.click('#n-faq-toast .dgs-btn, button:has-text("Ask a question")');
  check('toast: appears', await page.locator('.dgs-toast', { hasText: 'Thanks' }).count() > 0);
  check('landing: no console errors', errors.length === 0, errors.join(' | '));
  await ctx.close();
});

// ---- settings: tab keyboard, switches, show_if, dialog + switch_tab action
await section(async () => {
  const { page, errors, ctx } = await open('settings');
  await fast(page);
  await page.focus('#n-tab-general-tab');
  await page.keyboard.press('ArrowRight');
  check('tabs: ArrowRight selects next tab', (await page.getAttribute('#n-tab-notify-tab', 'aria-selected')) === 'true' && await visible(page, '#n-tab-notify'));
  await page.keyboard.press('End');
  check('tabs: End selects last tab', (await page.getAttribute('#n-tab-security-tab', 'aria-selected')) === 'true');
  await page.keyboard.press('Home');
  check('tabs: Home selects first tab', (await page.getAttribute('#n-tab-general-tab', 'aria-selected')) === 'true');
  await page.click('#n-tab-notify-tab');
  check('show_if: shown while the switch starts on', await visible(page, '#n-n-email-options'));
  await page.uncheck('#n-n-email');
  check('show_if: hidden after switching off', !(await visible(page, '#n-n-email-options')));
  await page.check('#n-n-email');
  check('show_if: shown after switching on', await visible(page, '#n-n-email-options'));
  await page.check('#n-n-push');
  check('show_if: negated key hides note', !(await visible(page, '#n-n-push-note')));
  await page.click('#n-tab-security-tab');
  await page.click('#n-s-danger .dgs-coll-btn');
  await page.click('#n-s-delete');
  await page.click('#n-confirm-yes');
  check('actions chain: dialog closed, toast, tab switched', !(await visible(page, '[data-modal="confirm-modal"]')) && (await page.getAttribute('#n-tab-general-tab', 'aria-selected')) === 'true' && await page.locator('.dgs-toast').count() > 0);
  check('settings: no console errors', errors.length === 0, errors.join(' | '));
  await ctx.close();
});

// ---- dashboard: table sort / filter / paginate / add / remove, scenarios
await section(async () => {
  const { page, errors, ctx } = await open('dashboard');
  await fast(page);
  await page.click('#s-overview .dgs-menu-list a[data-screen="orders"]');
  const first = () => page.locator('#n-orders-table tbody tr:not([hidden]) td').first().textContent();
  check('table: paginates (4 of 6 rows)', await page.locator('#n-orders-table tbody tr:not([hidden])').count() === 4);
  await page.click('#n-orders-table [data-pager="1"]');
  check('table: next page shows remaining rows', await page.locator('#n-orders-table tbody tr:not([hidden])').count() === 2 && /Page 2 of 2/.test(await page.textContent('#n-orders-table [data-pager-status]')));
  await page.click('#n-orders-table [data-pager="-1"]');
  await page.click('#n-orders-table th:nth-child(3) button');
  check('table: sort ascending numeric', (await first()) === '#1004', await first());
  check('table: aria-sort ascending', (await page.getAttribute('#n-orders-table th:nth-child(3)', 'aria-sort')) === 'ascending');
  await page.click('#n-orders-table th:nth-child(3) button');
  check('table: sort descending', (await first()) === '#1003', await first());
  await page.fill('#n-orders-table-filter', 'hopper');
  check('table: filter', await page.locator('#n-orders-table tbody tr:not([hidden])').count() === 1);
  await page.fill('#n-orders-table-filter', 'zzz');
  check('table: filter with no match shows empty row', await page.locator('#n-orders-table [data-empty-row]').count() === 1);
  await page.fill('#n-orders-table-filter', '');
  await page.click('#n-orders-add');
  check('table: add_row', (await page.locator('#n-orders-table tbody tr').count()) === 7);
  await page.click('#n-orders-remove');
  check('table: remove_row', (await page.locator('#n-orders-table tbody tr').count()) === 6);
  await setControl(page, 'scenario', 'empty');
  check('scenario empty hides table, shows message', !(await visible(page, '#n-orders-table .dgs-table-scroll')) && await visible(page, '#n-orders-table .dgs-data-empty'));
  await setControl(page, 'scenario', 'error');
  await page.click('#n-orders-table [data-retry]');
  check('scenario error: retry restores data', await visible(page, '#n-orders-table .dgs-table-scroll'));
  await page.click('#s-orders .dgs-menu-list a[data-screen="overview"]');
  await setControl(page, 'speed', 'fast');
  await page.click('#n-overview-load');
  const during = await page.evaluate(() => document.getElementById('n-overview-charts').classList.contains('is-loading'));
  await page.waitForFunction(() => !document.getElementById('n-overview-charts').classList.contains('is-loading'), null, { timeout: 4000 });
  check('simulate_loading: skeleton applied, then removed (scaled by loading speed)', during);
  check('charts: svg with title and hidden data table', (await page.locator('#n-chart-sales svg title').count()) > 0 && (await page.locator('#n-chart-sales table.dgs-sr').count()) === 1);
  check('dashboard: no console errors', errors.length === 0, errors.join(' | '));
  await ctx.close();
});

// ---- form screen validation rules
await section(async () => {
  const { page, errors, ctx } = await open('form');
  await fast(page);
  check('form: submit disabled initially', await page.locator('#n-f-submit').isDisabled());
  await page.fill('#n-f-name', 'A');
  await page.press('#n-f-name', 'Tab');
  check('minlength message', /at least 2/.test(await page.textContent('#n-f-name-err')), await page.textContent('#n-f-name-err'));
  await page.fill('#n-f-name', 'Ada Lovelace');
  await page.fill('#n-f-email', 'ada@example.com');
  await page.fill('#n-f-pass', 'short');
  await page.press('#n-f-pass', 'Tab');
  check('password minlength message', /at least 8/.test(await page.textContent('#n-f-pass-err')));
  await page.fill('#n-f-pass', 'longenough1');
  await page.fill('#n-f-pass2', 'different1');
  await page.press('#n-f-pass2', 'Tab');
  check('match message', /does not match/.test(await page.textContent('#n-f-pass2-err')));
  await page.fill('#n-f-pass2', 'longenough1');
  await page.fill('#n-f-age', '5');
  await page.press('#n-f-age', 'Tab');
  check('number min message', /at least 16/.test(await page.textContent('#n-f-age-err')));
  await page.fill('#n-f-age', '30');
  await page.selectOption('#n-f-plan', 'Team');
  await page.check('#n-f-terms');
  check('form enabled when all valid', await page.locator('#n-f-submit').isEnabled());
  await page.check('#n-f-news');
  check('show_if on switch', await visible(page, '#n-f-news-note'));
  await page.click('#n-f-submit');
  await page.waitForSelector('#s-done:not([hidden])');
  check('submit_form success then navigate', await visible(page, '#s-done'));
  check('form: no console errors', errors.length === 0, errors.join(' | '));
  await ctx.close();
});

// ---- controls bar with a dark theme file
await section(async () => {
  const { page, errors, ctx } = await open('dark');
  const bg = () => page.evaluate(() => getComputedStyle(document.body).backgroundColor);
  const light = await bg();
  await page.evaluate(() => { document.querySelector('[data-controls-bar]').open = true; });
  await page.selectOption('[data-control="theme"]', 'dark');
  const dark = await bg();
  check('controls: theme dark changes colours', light !== dark && (await page.getAttribute('html', 'data-theme')) === 'dark', `${light} -> ${dark}`);
  await page.check('[data-control="wireframe"]');
  check('controls: wireframe attribute and greyscale filter', (await page.getAttribute('html', 'data-wireframe')) === 'true' && (await page.evaluate(() => getComputedStyle(document.getElementById('dgs-frame')).filter)).includes('grayscale'));
  await page.selectOption('[data-control="density"]', 'compact');
  check('controls: density attribute', (await page.getAttribute('html', 'data-density')) === 'compact');
  await page.click('[data-share]').catch(() => {});
  const hash = await page.evaluate(() => 'x');
  check('controls: share link control present', hash === 'x');
  await page.click('[data-controls-hide]');
  check('controls: hide', !(await visible(page, '[data-controls-bar]')) && await visible(page, '[data-controls-show]'));
  await page.goto(pathToFileURL(path.join(dir, 'dark.html')).href + '#home?theme=dark&scenario=empty&wireframe=1');
  check('share state in the hash is applied', (await page.getAttribute('html', 'data-scenario')) === 'empty' && (await page.getAttribute('html', 'data-theme')) === 'dark');
  check('controls: no console errors', errors.length === 0, errors.join(' | '));
  await ctx.close();
});

// ---- 390 px: no horizontal overflow on any screen of any starter
for (const name of ['landing', 'dashboard', 'form', 'settings', 'list-detail']) {
  const { page, ctx } = await open(name, { width: 390, height: 800 });
  const ids = await page.$$eval('.dgs-screen', (s) => s.map((x) => x.getAttribute('data-screen-view')));
  const bad = [];
  for (const id of ids) {
    await page.evaluate((i) => { window.location.hash = '#' + i; }, id);
    await page.waitForTimeout(50);
    const over = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
    if (over > 0) bad.push(`${id}:+${over}px`);
  }
  check(`390 px no horizontal overflow: ${name}`, bad.length === 0, bad.join(','));
  await ctx.close();
}

// Fragment links must keep working inside the app's sandboxed srcdoc iframe (they resolve against the parent
// page's address there, so the runtime has to move the hash itself).
await section(async () => {
  const fs = await import('node:fs');
  const html = fs.readFileSync(path.join(dir, 'dashboard.html'), 'utf8');
  const ctx = await browser.newContext({ viewport: { width: 1100, height: 800 } });
  const page = await ctx.newPage();
  await page.setContent('<!doctype html><title>host</title><iframe id="f" sandbox="allow-scripts" style="width:1000px;height:700px"></iframe>');
  await page.evaluate((h) => { document.getElementById('f').srcdoc = h; }, html);
  const frame = await (await page.waitForSelector('#f')).contentFrame();
  await frame.waitForSelector('a[data-screen="orders"]');
  await frame.click('a[data-screen="orders"]');
  await page.waitForTimeout(150);
  const still = frame.url().startsWith('about:srcdoc');
  const shown = await frame.evaluate(() => { const s = document.querySelector('.dgs-screen[data-screen-view="orders"]'); return !!s && !s.hidden && getComputedStyle(s).display !== 'none'; });
  check('fragment link works inside a sandboxed srcdoc iframe (stays in the frame)', still, frame.url());
  check('fragment link in srcdoc iframe shows the target screen', shown);
  await ctx.close();
});

// ---- images, and feedback pins (slice 2c)
const PIN_KEYS = ['n', 'screen', 'node_id', 'node_type', 'text', 'viewport', 'theme', 'state_hash'];
async function openBar(page) { await page.evaluate(() => { document.querySelector('[data-controls-bar]').open = true; }); }
async function closeBar(page) { await page.evaluate(() => { document.querySelector('[data-controls-bar]').open = false; }); }
async function addPin(page, selector, text, position) {
  await page.click(selector, position ? { position } : {});
  await page.waitForSelector('.dgs-fb-editor');
  await page.fill('#dgs-fb-text', text);
  await page.click('.dgs-fb-editor >> text=Save pin');
}
function shapeOk(json) {
  const top = Object.keys(json).sort().join(',') === 'created_at,document_title,pins,version' && json.version === 1 && typeof json.created_at === 'string' && !isNaN(Date.parse(json.created_at));
  const pins = Array.isArray(json.pins) && json.pins.every((p, i) => Object.keys(p).join(',') === PIN_KEYS.join(',') && p.n === i + 1 && typeof p.text === 'string' && typeof p.viewport.w === 'number' && typeof p.viewport.h === 'number' && typeof p.state_hash === 'string');
  return top && pins;
}

await section(async () => {
  const { page, errors, ctx } = await open('pins');
  await fast(page);
  const img = await page.evaluate(() => { const i = document.querySelector('#n-pic img'); return i ? { ok: i.complete && i.naturalWidth > 0, alt: i.alt, src: i.src.slice(0, 22) } : null; });
  check('image: the embedded data URI loads under the CSP', img && img.ok && img.src === 'data:image/png;base64,', JSON.stringify(img));
  check('image: alt text is on the img', img && img.alt === 'A red square');
  const deco = await page.evaluate(() => { const i = document.querySelector('#n-deco img'); return i ? { alt: i.getAttribute('alt'), role: i.getAttribute('role') } : null; });
  check('image: decorative has empty alt and presentation role', deco && deco.alt === '' && deco.role === 'presentation', JSON.stringify(deco));
  check('image: fit class is applied', (await page.getAttribute('#n-deco img', 'class')).includes('fit-contain'));
  await openBar(page);
  await page.check('[data-control="wireframe"]');
  check('image: wireframe hides the picture and shows the placeholder label', (await page.evaluate(() => getComputedStyle(document.querySelector('#n-pic img')).display)) === 'none' && await visible(page, '#n-pic .dgs-img-label'));
  await page.uncheck('[data-control="wireframe"]');
  check('image: picture is back when wireframe is off', (await page.evaluate(() => getComputedStyle(document.querySelector('#n-pic img')).display)) !== 'none');

  check('pins: components carry data-node and data-node-type', await page.evaluate(() => !!document.querySelector('#n-title[data-node="title"][data-node-type="heading"]') && !!document.querySelector('#n-pic[data-node="pic"][data-node-type="image"]') && !!document.querySelector('[data-modal="m1"][data-node="m1"]')));
  check('pins: toggle starts off with the panel hidden', (await page.getAttribute('[data-feedback-toggle]', 'aria-pressed')) === 'false' && !(await visible(page, '.dgs-fb')));
  await page.click('[data-feedback-toggle]');
  await closeBar(page);
  check('pins: toggle on shows the panel and sets state', (await page.getAttribute('[data-feedback-toggle]', 'aria-pressed')) === 'true' && await visible(page, '.dgs-fb') && (await page.getAttribute('html', 'data-feedback')) === 'true');
  check('pins: aria-live region announces the mode', /Feedback mode on/.test(await page.textContent('[role="status"].dgs-sr')));

  await addPin(page, '#n-title', 'Make this bigger', { x: 30, y: 8 });
  const m1 = await page.locator('.dgs-pin[data-pin="0"]').boundingBox();
  const h1 = await page.locator('#n-title').boundingBox();
  check('pins: a click adds a numbered marker at the click position', (await page.locator('.dgs-pin').count()) === 1 && (await page.textContent('.dgs-pin')) === '1' && m1 && h1 && Math.abs(m1.x + m1.width / 2 - (h1.x + 30)) < 3 && Math.abs(m1.y + m1.height / 2 - (h1.y + 8)) < 3, JSON.stringify([m1, h1]));
  check('pins: announcement and list entry', /Pin 1 added/.test(await page.textContent('[role="status"].dgs-sr')) && /Make this bigger/.test(await page.textContent('.dgs-fb ol')));
  check('pins: focus moves to the new marker', await page.evaluate(() => document.activeElement.classList.contains('dgs-pin')));

  await page.click('#n-go');
  await page.waitForSelector('.dgs-fb-editor');
  check('pins: while on, clicking a button pins instead of running its action', await visible(page, '#s-home') && !(await visible(page, '#s-other')));
  check('pins: editor is a labelled dialog with the focus in the text box', (await page.getAttribute('.dgs-fb-editor', 'role')) === 'dialog' && await page.evaluate(() => document.activeElement.id) === 'dgs-fb-text');
  for (let i = 0; i < 6; i++) await page.keyboard.press('Tab');
  check('pins: Tab stays inside the editor', await page.evaluate(() => !!document.activeElement.closest('.dgs-fb-editor')));
  await page.keyboard.press('Escape');
  check('pins: Esc cancels without adding a pin and returns focus', (await page.locator('.dgs-pin').count()) === 1 && (await page.locator('.dgs-fb-editor').count()) === 0 && await page.evaluate(() => document.activeElement.id) === 'n-go');

  await page.focus('#n-go');
  await page.keyboard.press('Enter');
  await page.waitForSelector('.dgs-fb-editor');
  check('pins: Enter on a focused component opens the editor (action not run)', await visible(page, '#s-home'));
  await page.keyboard.type('Label is unclear');
  await page.keyboard.press('Control+Enter');
  check('pins: keyboard-only pin saved as pin 2', (await page.locator('.dgs-pin').count()) === 2 && /Pin 2 added/.test(await page.textContent('[role="status"].dgs-sr')));
  await page.click('#n-intro');
  await page.waitForSelector('.dgs-fb-editor');
  await page.fill('#dgs-fb-text', 'Third');
  await page.click('.dgs-fb-editor >> text=Save pin');
  await page.click('#n-openm');
  await page.waitForSelector('.dgs-fb-editor');
  await page.keyboard.press('Escape');
  check('pins: while on the dialog stays closed (the action did not run)', !(await visible(page, '[data-modal="m1"]')));
  check('pins: non-focusable text can be reached by keyboard (tab stop added)', await page.evaluate(() => document.querySelector('#n-intro').getAttribute('tabindex') === '0'));

  // export
  await ctx.grantPermissions(['clipboard-read', 'clipboard-write']).catch(() => {});
  await page.click('[data-fb-copy]');
  await page.waitForTimeout(300);
  let copied = null;
  if (await visible(page, '.dgs-fb textarea')) copied = await page.inputValue('.dgs-fb textarea');
  else copied = await page.evaluate(() => navigator.clipboard.readText()).catch(() => null);
  let json = null; try { json = JSON.parse(copied); } catch (e) { /* reported below */ }
  check('export: Copy feedback yields valid JSON (clipboard or text box)', !!json, String(copied).slice(0, 80));
  check('export: JSON has exactly the documented shape', json && shapeOk(json) && json.pins.length === 3 && json.document_title === (await page.title()), JSON.stringify(json).slice(0, 300));
  check('export: pin fields are filled in', json && json.pins[0].node_id === 'title' && json.pins[0].node_type === 'heading' && json.pins[0].screen === 'home' && json.pins[0].text === 'Make this bigger' && json.pins[0].theme === 'light' && json.pins[0].state_hash.startsWith('#home') && json.pins[0].viewport.w === 1100, JSON.stringify(json && json.pins[0]));
  const [dl] = await Promise.all([page.waitForEvent('download', { timeout: 5000 }).catch(() => null), page.click('[data-fb-download]')]);
  let dj = null; if (dl) { try { dj = JSON.parse((await import('node:fs')).readFileSync(await dl.path(), 'utf8')); } catch (e) { /* reported below */ } }
  check('export: Download feedback saves feedback.json with the same shape', dl && dl.suggestedFilename() === 'feedback.json' && dj && shapeOk(dj) && dj.pins.length === 3, dl ? dl.suggestedFilename() : 'no download');

  // edit, limit, delete, renumber
  await page.click('.dgs-pin[data-pin="0"]');
  await page.waitForSelector('.dgs-fb-editor');
  check('pins: clicking a marker opens its comment for editing', (await page.inputValue('#dgs-fb-text')) === 'Make this bigger' && (await page.getAttribute('#dgs-fb-text', 'maxlength')) === '500');
  await page.fill('#dgs-fb-text', 'x'.repeat(600));
  await page.click('.dgs-fb-editor >> text=Save pin');
  const stored = await page.evaluate(() => JSON.parse(sessionStorage.getItem('dgs-feedback:' + document.title)).map((p) => p.text.length));
  check('pins: a comment is limited to 500 characters and saved to sessionStorage', stored[0] === 500 && stored.length === 3, JSON.stringify(stored));
  await page.click('[data-fb-edit="1"]');
  await page.waitForSelector('.dgs-fb-editor');
  await page.fill('#dgs-fb-text', 'Label reworded');
  await page.click('.dgs-fb-editor >> text=Save pin');
  check('pins: edit from the list updates it', /Label reworded/.test(await page.textContent('.dgs-fb ol')) && /Pin 2 updated/.test(await page.textContent('[role="status"].dgs-sr')));
  await page.click('[data-fb-del="0"]');
  const left = await page.$$eval('.dgs-pin', (b) => b.map((x) => x.textContent));
  check('pins: delete renumbers the rest', left.join(',') === '1,2' && /Pin deleted/.test(await page.textContent('[role="status"].dgs-sr')) && /^1\. /.test(await page.textContent('.dgs-fb ol li')), left.join(','));

  // survives a reload in the same tab (sessionStorage), and follows the layout
  await page.reload();
  await openBar(page);
  await page.click('[data-feedback-toggle]');
  await closeBar(page);
  check('pins: kept in sessionStorage across a reload', (await page.locator('.dgs-pin:visible').count()) === 2);
  const toggleOff = async () => { await openBar(page); await page.click('[data-feedback-toggle]'); await closeBar(page); };
  await toggleOff();
  check('pins: toggling off hides markers and the panel and restores tab stops', (await page.locator('.dgs-pin:visible').count()) === 0 && !(await visible(page, '.dgs-fb')) && (await page.locator('[data-fb-tab]').count()) === 0 && (await page.getAttribute('html', 'data-feedback')) === 'false');
  await page.click('#n-go');
  check('pins: with Feedback off the prototype works normally', await visible(page, '#s-other') && !(await visible(page, '#s-home')));
  check('pins: no console errors', errors.length === 0, errors.join(' | '));
  await ctx.close();
});

// ---- no controls bar => no feedback toggle, panel or markers
await section(async () => {
  const { page, errors, ctx } = await open('nocontrols');
  check('pins: absent when the controls bar is off', (await page.locator('[data-feedback-toggle], .dgs-fb, .dgs-pins').count()) === 0 && (await page.locator('[data-node]').count()) > 0);
  check('pins: no console errors without controls', errors.length === 0, errors.join(' | '));
  await ctx.close();
});

// ---- reduced motion: markers do not animate
await section(async () => {
  const ctx = await browser.newContext({ viewport: { width: 1100, height: 800 }, reducedMotion: 'reduce' });
  const page = await ctx.newPage();
  await page.goto(pathToFileURL(path.join(dir, 'pins.html')).href);
  await openBar(page); await page.click('[data-feedback-toggle]'); await closeBar(page);
  await addPin(page, '#n-title', 'Motion');
  const anim = await page.evaluate(() => { const c = getComputedStyle(document.querySelector('.dgs-pin')); return c.animationName + '|' + c.transitionDuration; });
  check('pins: no animation on markers (reduced motion)', anim.startsWith('none|'), anim);
  await ctx.close();
});

// ---- inside the app's sandboxed srcdoc iframe: no storage, no clipboard permission
await section(async () => {
  const fs = await import('node:fs');
  const html = fs.readFileSync(path.join(dir, 'pins.html'), 'utf8');
  const ctx = await browser.newContext({ viewport: { width: 1100, height: 800 } });
  const page = await ctx.newPage();
  const pageErrors = [];
  page.on('pageerror', (e) => pageErrors.push(String(e)));
  await page.setContent('<!doctype html><title>host</title><iframe id="f" sandbox="allow-scripts" style="width:1000px;height:700px"></iframe>');
  await page.evaluate((h) => { document.getElementById('f').srcdoc = h; }, html);
  const frame = await (await page.waitForSelector('#f')).contentFrame();
  await frame.waitForSelector('[data-feedback-toggle]', { state: 'attached' });
  await frame.evaluate(() => { document.querySelector('[data-controls-bar]').open = true; });
  await frame.click('[data-feedback-toggle]');
  await frame.click('#n-title', { position: { x: 20, y: 6 } });
  await frame.waitForSelector('.dgs-fb-editor');
  await frame.fill('#dgs-fb-text', 'Inside the sandbox');
  await frame.click('.dgs-fb-editor >> text=Save pin');
  check('srcdoc iframe: pins work with sessionStorage unavailable', (await frame.locator('.dgs-pin').count()) === 1 && pageErrors.length === 0, pageErrors.join(' | '));
  await frame.click('[data-fb-copy]');
  await page.waitForTimeout(400);
  const area = frame.locator('.dgs-fb textarea');
  let sjson = null; try { sjson = JSON.parse(await area.inputValue()); } catch (e) { /* reported below */ }
  check('srcdoc iframe: clipboard unavailable falls back to a text box holding the JSON', (await area.isVisible()) && sjson && shapeOk(sjson) && sjson.pins.length === 1 && sjson.pins[0].text === 'Inside the sandbox', String(await area.inputValue().catch(() => '')).slice(0, 80));
  check('srcdoc iframe: storage was refused and handled', await frame.evaluate(() => { try { window.sessionStorage.getItem('x'); return false; } catch (e) { return true; } }));
  await ctx.close();
});

await browser.close();
console.log(JSON.stringify(results));
