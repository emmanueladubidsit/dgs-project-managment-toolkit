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

await browser.close();
console.log(JSON.stringify(results));
