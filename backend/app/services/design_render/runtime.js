/* DGS prototype runtime. Fixed, dependency-free and identical in every generated file.
   It only reads attributes written by the renderer; it never evaluates text, builds markup
   from strings or contacts the network. */
(function () {
  'use strict';
  var doc = document, root = doc.documentElement;
  var state = {};
  var ctrl = { theme: 'auto', density: 'comfortable', scenario: 'populated', motion: 'system', speed: 'normal', wireframe: root.getAttribute('data-wireframe') === 'true' };
  var SPEED = { slow: 2, normal: 1, fast: 0.5, instant: 0 };
  var PATTERNS = {
    digits: /^[0-9]+$/, letters: /^[A-Za-z][A-Za-z '\-]*$/, alphanumeric: /^[A-Za-z0-9]+$/,
    email: /^[^\s@]+@[^\s@]+\.[^\s@]+$/, phone: /^\+?[0-9 ()\-]{7,20}$/, https_url: /^https:\/\/\S+$/
  };
  var PREF_KEY = 'dgs-prototype-controls';
  var currentScreen = '';
  var visited = [];
  var openers = {};
  var timers = [];
  var $ = function (sel, ctx) { return (ctx || doc).querySelector(sel); };
  var $$ = function (sel, ctx) { return Array.prototype.slice.call((ctx || doc).querySelectorAll(sel)); };
  var node = function (id) { return doc.getElementById('n-' + id); };
  var frame = doc.getElementById('dgs-frame');

  function el(tag, cls, text) {
    var e = doc.createElement(tag);
    if (cls) { e.className = cls; }
    if (text !== undefined) { e.textContent = text; }
    return e;
  }

  /* ---------- preferences (the only use of localStorage) ---------- */
  function loadPrefs() {
    try {
      var raw = window.localStorage.getItem(PREF_KEY);
      return raw ? JSON.parse(raw) : null;
    } catch (e) { return null; }
  }
  function savePrefs(extra) {
    try {
      var data = { theme: ctrl.theme, density: ctrl.density, motion: ctrl.motion, speed: ctrl.speed, hidden: root.getAttribute('data-controls') === 'hidden' };
      if (extra) { for (var k in extra) { data[k] = extra[k]; } }
      window.localStorage.setItem(PREF_KEY, JSON.stringify(data));
    } catch (e) { /* storage unavailable (file or sandbox): the preference is simply not kept */ }
  }

  /* ---------- state and show_if ---------- */
  function truthy(v) { return !(v === undefined || v === '' || v === 'false' || v === '0' || v === false); }
  function applyShowIf() {
    $$('[data-show-if]').forEach(function (e) {
      var key = e.getAttribute('data-show-if'), neg = key.charAt(0) === '!';
      if (neg) { key = key.slice(1); }
      e.hidden = !(neg ? !truthy(state[key]) : truthy(state[key]));
    });
  }
  function setState(key, value) {
    state[key] = value;
    $$('[data-bind]').forEach(function (c) {
      if (c.getAttribute('data-bind') !== key) { return; }
      if (c.type === 'checkbox') { c.checked = truthy(value); }
      else if (c.type === 'radio') { c.checked = c.value === value; }
      else { c.value = value; }
    });
    applyShowIf();
  }
  function readControl(c) {
    if (c.type === 'checkbox') { return c.checked ? 'true' : ''; }
    if (c.type === 'radio') { return c.checked ? c.value : undefined; }
    return c.value;
  }
  function initState() {
    $$('[data-bind]').forEach(function (c) {
      var v = readControl(c);
      if (v !== undefined) { state[c.getAttribute('data-bind')] = v; }
    });
  }

  /* ---------- hash router ---------- */
  function parseHash() {
    var h = (window.location.hash || '').replace(/^#/, '');
    var parts = h.split('?'), params = {};
    (parts[1] || '').split('&').forEach(function (kv) {
      if (!kv) { return; }
      var i = kv.indexOf('=');
      try { params[decodeURIComponent(i < 0 ? kv : kv.slice(0, i))] = i < 0 ? '' : decodeURIComponent(kv.slice(i + 1)); } catch (e) { /* ignore bad escape */ }
    });
    var name = '';
    try { name = decodeURIComponent(parts[0]); } catch (e) { name = ''; }
    return { screen: name, params: params };
  }
  function screens() { return $$('.dgs-screen[data-screen-view]'); }
  function hasScreen(id) { return screens().some(function (s) { return s.getAttribute('data-screen-view') === id; }); }

  function refreshCurrent() {
    $$('a[data-screen]').forEach(function (a) {
      if (a.getAttribute('data-screen') === currentScreen) { a.setAttribute('aria-current', 'page'); }
      else if (a.getAttribute('aria-current') === 'page') { a.removeAttribute('aria-current'); }
    });
  }
  function runLoadActions(view) {
    $$('[data-actions]', view).forEach(function (e) {
      runActions(e, 'load');
    });
  }
  function showScreen(id, focus) {
    if (!hasScreen(id)) { id = root.getAttribute('data-start'); }
    if (id === currentScreen) { return; }
    if (currentScreen) { visited.push(currentScreen); }
    closeAllModals(true);
    screens().forEach(function (s) { s.hidden = s.getAttribute('data-screen-view') !== id; });
    currentScreen = id;
    refreshCurrent();
    var view = $('.dgs-screen[data-screen-view="' + id + '"]');
    if (focus && view) { view.focus({ preventScroll: true }); window.scrollTo(0, 0); }
    if (view) { runLoadActions(view); }
    fbSchedule();
  }
  function go(id) {
    try { window.location.hash = '#' + id; } catch (e) { /* ignore */ }
    showScreen(id, true);
  }
  function back() {
    var prev = visited.pop();
    if (!prev) { return; }
    currentScreen = '';
    try { window.location.hash = '#' + prev; } catch (e) { /* ignore */ }
    showScreen(prev, true);
  }
  function onHash() {
    var h = parseHash();
    if (h.screen && h.screen !== currentScreen && hasScreen(h.screen)) { showScreen(h.screen, true); }
    applyHashState(h.params);
  }

  /* ---------- toast ---------- */
  function toast(text, kind) {
    var box = $('[data-toasts]');
    if (!box) { return; }
    var k = ['info', 'success', 'warning', 'danger'].indexOf(kind) >= 0 ? kind : 'info';
    var t = el('div', 'dgs-toast tone-' + k);
    t.setAttribute('role', 'status');
    t.appendChild(el('span', '', text));
    var x = el('button', '', '×');
    x.type = 'button';
    x.setAttribute('aria-label', 'Dismiss message');
    x.addEventListener('click', function () { if (t.parentNode) { t.parentNode.removeChild(t); } });
    t.appendChild(x);
    box.appendChild(t);
    while (box.children.length > 4) { box.removeChild(box.firstChild); }
    window.setTimeout(function () { if (t.parentNode) { t.parentNode.removeChild(t); } }, 4500);
  }

  /* ---------- modals ---------- */
  var FOCUSABLE = 'a[href],button:not([disabled]),input:not([disabled]):not([type=hidden]),select:not([disabled]),textarea:not([disabled]),[tabindex]:not([tabindex="-1"])';
  function openModals() { return $$('.dgs-modal-wrap[data-modal]').filter(function (m) { return !m.hidden; }); }
  function openModal(id) {
    var m = $('.dgs-modal-wrap[data-modal="' + id + '"]');
    if (!m || !m.hidden) { return; }
    if (m.getAttribute('data-screen') !== currentScreen) { return; }
    openers[id] = doc.activeElement;
    m.hidden = false;
    if (frame) { frame.inert = true; }
    var d = $('.dgs-dialog', m);
    var f = $$(FOCUSABLE, d).filter(function (e) { return !e.hasAttribute('data-modal-close'); })[0] || d;
    f.focus();
  }
  function closeModal(id, quiet) {
    var m = id ? $('.dgs-modal-wrap[data-modal="' + id + '"]') : openModals().pop();
    if (!m || m.hidden) { return; }
    m.hidden = true;
    var mid = m.getAttribute('data-modal');
    if (!openModals().length && frame) { frame.inert = false; }
    var opener = openers[mid];
    delete openers[mid];
    if (!quiet && opener && doc.contains(opener) && opener.focus) { opener.focus(); }
  }
  function closeAllModals(quiet) { openModals().forEach(function (m) { closeModal(m.getAttribute('data-modal'), quiet); }); }
  function trapKeys(e) {
    var open = openModals();
    if (!open.length) { return; }
    var m = open[open.length - 1];
    if (e.key === 'Escape' && m.getAttribute('data-dismissible') !== 'false') {
      e.preventDefault();
      closeModal(m.getAttribute('data-modal'));
      return;
    }
    if (e.key === 'Tab') {
      var d = $('.dgs-dialog', m);
      var items = $$(FOCUSABLE, d).filter(function (x) { return x.offsetParent !== null; });
      if (!items.length) { e.preventDefault(); d.focus(); return; }
      var first = items[0], last = items[items.length - 1];
      if (!d.contains(doc.activeElement)) { e.preventDefault(); first.focus(); }
      else if (e.shiftKey && (doc.activeElement === first || doc.activeElement === d)) { e.preventDefault(); last.focus(); }
      else if (!e.shiftKey && doc.activeElement === last) { e.preventDefault(); first.focus(); }
    }
  }

  /* ---------- tabs, collapsibles, menus, pagination ---------- */
  function selectTab(tabs, tabId, focus) {
    $$('[role="tab"]', tabs).forEach(function (b) {
      var on = b.getAttribute('data-tab') === tabId;
      b.setAttribute('aria-selected', on ? 'true' : 'false');
      b.tabIndex = on ? 0 : -1;
      var panel = doc.getElementById(b.getAttribute('aria-controls'));
      if (panel) { panel.hidden = !on; }
      if (on && focus) { b.focus(); }
    });
  }
  function tabKeys(e) {
    var t = e.target;
    if (!t.matches || !t.matches('[role="tab"]')) { return; }
    var list = $$('[role="tab"]', t.closest('[data-tabs]'));
    var i = list.indexOf(t), n = list.length, to = -1;
    if (e.key === 'ArrowRight') { to = (i + 1) % n; }
    else if (e.key === 'ArrowLeft') { to = (i - 1 + n) % n; }
    else if (e.key === 'Home') { to = 0; }
    else if (e.key === 'End') { to = n - 1; }
    if (to >= 0) { e.preventDefault(); selectTab(t.closest('[data-tabs]'), list[to].getAttribute('data-tab'), true); }
  }
  function setCollapsible(c, open) {
    var b = $('[data-coll-btn]', c);
    var body = doc.getElementById(b.getAttribute('aria-controls'));
    b.setAttribute('aria-expanded', open ? 'true' : 'false');
    if (body) { body.hidden = !open; }
  }
  function toggleCollapsible(c) {
    var b = $('[data-coll-btn]', c);
    var open = b.getAttribute('aria-expanded') !== 'true';
    var acc = c.closest('[data-accordion][data-single]');
    if (open && acc) { $$('[data-collapsible]', acc).forEach(function (o) { if (o !== c) { setCollapsible(o, false); } }); }
    setCollapsible(c, open);
  }
  function accordionKeys(e) {
    var t = e.target;
    if (!t.matches || !t.matches('[data-coll-btn]') || !t.closest('[data-accordion]')) { return; }
    var list = $$('[data-coll-btn]', t.closest('[data-accordion]'));
    var i = list.indexOf(t), n = list.length, to = -1;
    if (e.key === 'ArrowDown') { to = (i + 1) % n; }
    else if (e.key === 'ArrowUp') { to = (i - 1 + n) % n; }
    else if (e.key === 'Home') { to = 0; }
    else if (e.key === 'End') { to = n - 1; }
    if (to >= 0) { e.preventDefault(); list[to].focus(); }
  }
  function toggleMenu(box) {
    var open = box.hasAttribute('data-open');
    if (open) { box.removeAttribute('data-open'); } else { box.setAttribute('data-open', ''); }
    $$('[data-menu-toggle]', box).forEach(function (b) { b.setAttribute('aria-expanded', open ? 'false' : 'true'); });
  }
  function setPage(nav, button) {
    $$('[data-page]', nav).forEach(function (b) { if (b === button) { b.setAttribute('aria-current', 'page'); } else { b.removeAttribute('aria-current'); } });
  }

  /* ---------- tables ---------- */
  var tableState = new WeakMap();
  function ts(t) {
    var s = tableState.get(t);
    if (!s) { s = { sort: -1, dir: 1, page: 0, q: '' }; tableState.set(t, s); }
    return s;
  }
  function cellText(tr, i) { return (tr.children[i] ? tr.children[i].textContent : '').trim(); }
  function renderTable(t) {
    var s = ts(t), body = $('tbody', t);
    var rows = $$('tr', body).filter(function (r) { return !r.hasAttribute('data-empty-row'); });
    var ths = $$('thead th', t);
    if (s.sort >= 0) {
      var numeric = ths[s.sort] && ths[s.sort].hasAttribute('data-numeric');
      rows.sort(function (a, b) {
        var x = cellText(a, s.sort), y = cellText(b, s.sort);
        if (numeric) { return (parseFloat(x.replace(/[^0-9.\-]/g, '')) - parseFloat(y.replace(/[^0-9.\-]/g, ''))) * s.dir || 0; }
        return x.localeCompare(y, undefined, { numeric: true, sensitivity: 'base' }) * s.dir;
      });
      rows.forEach(function (r) { body.appendChild(r); });
    }
    ths.forEach(function (th, i) {
      if (th.hasAttribute('aria-sort')) { th.setAttribute('aria-sort', i === s.sort ? (s.dir > 0 ? 'ascending' : 'descending') : 'none'); }
    });
    var q = s.q.toLowerCase();
    var match = rows.filter(function (r) { return !q || r.textContent.toLowerCase().indexOf(q) >= 0; });
    var size = parseInt(t.getAttribute('data-page-size') || '0', 10);
    var pages = size > 0 ? Math.max(1, Math.ceil(match.length / size)) : 1;
    if (s.page >= pages) { s.page = pages - 1; }
    var from = size > 0 ? s.page * size : 0, to = size > 0 ? from + size : match.length;
    rows.forEach(function (r) { r.hidden = match.indexOf(r) < from || match.indexOf(r) >= to || match.indexOf(r) < 0; });
    var empty = $('[data-empty-row]', body);
    if (!match.length) {
      if (!empty) {
        empty = el('tr', 'dgs-t-empty'); empty.setAttribute('data-empty-row', '');
        var td = el('td', '', t.getAttribute('data-empty') || 'Nothing to show.');
        td.colSpan = Math.max(1, ths.length);
        empty.appendChild(td); body.appendChild(empty);
      }
    } else if (empty) { body.removeChild(empty); }
    var status = $('[data-pager-status]', t);
    if (status) { status.textContent = 'Page ' + (s.page + 1) + ' of ' + pages; }
    $$('[data-pager]', t).forEach(function (b) {
      var step = parseInt(b.getAttribute('data-pager'), 10);
      b.disabled = step < 0 ? s.page <= 0 : s.page >= pages - 1;
    });
  }
  function addRow(t, cells) {
    var body = $('tbody', t), ths = $$('thead th', t);
    var tr = el('tr');
    ths.forEach(function (th, i) {
      var td = el('td', th.className, cells && cells[i] !== undefined ? String(cells[i]) : '');
      tr.appendChild(td);
    });
    body.appendChild(tr);
    renderTable(t);
  }
  function removeRow(t) {
    var rows = $$('tbody tr', t).filter(function (r) { return !r.hasAttribute('data-empty-row'); });
    if (rows.length) { rows[rows.length - 1].parentNode.removeChild(rows[rows.length - 1]); }
    renderTable(t);
  }

  /* ---------- forms ---------- */
  function fieldControls(f) { return $$('[data-bind]', f); }
  function fieldMessage(f) {
    var label = f.getAttribute('data-label') || 'This field';
    var cs = fieldControls(f);
    if (!cs.length) { return ''; }
    var c = cs[0], isGroup = c.type === 'radio';
    var value = isGroup ? (cs.filter(function (x) { return x.checked; })[0] || {}).value || '' : c.type === 'checkbox' ? (c.checked ? 'on' : '') : c.value;
    var need = cs.some(function (x) { return x.hasAttribute('data-required'); });
    if (need && !value.trim()) { return c.type === 'checkbox' ? 'Tick “' + label + '” to continue.' : label + ' is required.'; }
    if (!value) { return ''; }
    var a = c.getAttribute('data-minlength'), b = c.getAttribute('data-maxlength');
    if (a !== null && value.length < parseInt(a, 10)) { return label + ' must be at least ' + a + ' characters.'; }
    if (b !== null && value.length > parseInt(b, 10)) { return label + ' must be at most ' + b + ' characters.'; }
    var p = c.getAttribute('data-pattern');
    if (p && PATTERNS[p] && !PATTERNS[p].test(value)) { return label + ' is not in the expected format.'; }
    var mn = c.getAttribute('data-min'), mx = c.getAttribute('data-max');
    if (mn !== null || mx !== null) {
      var n = parseFloat(value);
      if (isNaN(n)) { return label + ' must be a number.'; }
      if (mn !== null && n < parseFloat(mn)) { return label + ' must be at least ' + mn + '.'; }
      if (mx !== null && n > parseFloat(mx)) { return label + ' must be at most ' + mx + '.'; }
    }
    var m = c.getAttribute('data-match');
    if (m) {
      var other = doc.getElementById(m);
      if (other && other.value !== value) { return label + ' does not match.'; }
    }
    return '';
  }
  function showFieldError(f, msg) {
    var box = $('[data-error]', f);
    if (box) { box.textContent = msg; }
    fieldControls(f).forEach(function (c) { if (msg) { c.setAttribute('aria-invalid', 'true'); } else { c.removeAttribute('aria-invalid'); } });
  }
  function validateField(f, show) {
    var msg = fieldMessage(f);
    if (show) { showFieldError(f, msg); }
    return !msg;
  }
  function validateForm(form, show) {
    var ok = true;
    $$('[data-field]', form).forEach(function (f) { if (!validateField(f, show)) { ok = false; } });
    return ok;
  }
  function syncSubmit(form) {
    if (!form.hasAttribute('data-disable-invalid')) { return; }
    var ok = validateForm(form, false);
    $$('button[type="submit"]', form).forEach(function (b) { b.disabled = !ok; });
  }

  /* ---------- loading ---------- */
  function wait(ms, fn) {
    var scaled = Math.round(ms * (SPEED[ctrl.speed] === undefined ? 1 : SPEED[ctrl.speed]));
    timers.push(window.setTimeout(fn, scaled));
  }
  function simulateLoading(ms, targetId) {
    var target = targetId ? node(targetId) : $('.dgs-screen[data-screen-view="' + currentScreen + '"]');
    if (!target) { return; }
    target.classList.add('is-loading');
    target.setAttribute('aria-busy', 'true');
    wait(ms, function () { target.classList.remove('is-loading'); target.removeAttribute('aria-busy'); });
  }

  /* ---------- actions ---------- */
  function runActions(source, event) {
    var raw = source.getAttribute('data-actions');
    if (!raw) { return true; }
    var list;
    try { list = JSON.parse(raw); } catch (e) { return true; }
    for (var i = 0; i < list.length; i++) {
      if (list[i].on !== event) { continue; }
      if (run(list[i], source) === false) { return false; }
    }
    return true;
  }
  function run(a, source) {
    var t;
    switch (a.type) {
      case 'navigate': go(a.screen); break;
      case 'back': back(); break;
      case 'open_modal': openModal(a.target); break;
      case 'close_modal': closeModal(a.target); break;
      case 'toggle': t = node(a.target); if (t) { toggleCollapsible(t); } break;
      case 'switch_tab': t = node(a.target); if (t) { selectTab(t, a.tab, false); } break;
      case 'toggle_menu': t = node(a.target); if (t) { toggleMenu(t); } break;
      case 'show_toast': toast(a.text, a.kind); break;
      case 'set_value': setState(a.key, String(a.value)); break;
      case 'toggle_state': setState(a.key, truthy(state[a.key]) ? '' : 'true'); break;
      case 'add_row': t = node(a.target); if (t) { addRow(t, a.cells); } break;
      case 'remove_row': t = node(a.target); if (t) { removeRow(t); } break;
      case 'simulate_loading': simulateLoading(a.ms, a.target); break;
      case 'submit_form': return submitResult(source, a);
      default: break;
    }
    return true;
  }
  function submitResult(form, a) {
    var out = $('[data-form-result]', form);
    if (out) { out.textContent = a.message; out.setAttribute('data-kind', a.outcome === 'error' ? 'error' : 'success'); }
    return a.outcome !== 'error';
  }

  /* ---------- controls ---------- */
  function applyCtrl() {
    if (ctrl.theme === 'auto') { root.removeAttribute('data-theme'); } else { root.setAttribute('data-theme', ctrl.theme); }
    root.setAttribute('data-density', ctrl.density);
    root.setAttribute('data-scenario', ctrl.scenario);
    root.setAttribute('data-motion', ctrl.motion);
    root.setAttribute('data-wireframe', ctrl.wireframe ? 'true' : 'false');
    $$('[data-control]').forEach(function (c) {
      var k = c.getAttribute('data-control');
      if (c.type === 'checkbox') { c.checked = !!ctrl[k]; } else if (ctrl[k] !== undefined) { c.value = ctrl[k]; }
    });
    fbSchedule();
  }
  function shareHash() {
    var parts = [];
    var push = function (k, v) { parts.push(encodeURIComponent(k) + '=' + encodeURIComponent(v)); };
    var m = openModals().pop();
    if (m) { push('modal', m.getAttribute('data-modal')); }
    $$('[data-tabs]').forEach(function (t) {
      var sel = $('[role="tab"][aria-selected="true"]', t);
      if (sel && t.id) { push('tab.' + t.id.slice(2), sel.getAttribute('data-tab')); }
    });
    Object.keys(state).forEach(function (k) { if (truthy(state[k])) { push('s.' + k, state[k]); } });
    if (ctrl.theme !== 'auto') { push('theme', ctrl.theme); }
    if (ctrl.density !== 'comfortable') { push('density', ctrl.density); }
    if (ctrl.scenario !== 'populated') { push('scenario', ctrl.scenario); }
    if (ctrl.wireframe) { push('wireframe', '1'); }
    return '#' + encodeURIComponent(currentScreen) + (parts.length ? '?' + parts.join('&') : '');
  }
  function share() {
    var link = window.location.href.split('#')[0] + shareHash();
    var field = $('[data-share-field]');
    function fallback() {
      if (field) { field.hidden = false; field.value = link; field.focus(); field.select(); }
      toast('Link shown below the controls; copy it.', 'info');
    }
    try {
      if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(link).then(function () { toast('Link copied.', 'success'); }, fallback);
        return;
      }
    } catch (e) { /* fall through */ }
    fallback();
  }
  function applyHashState(params) {
    if (params.theme && ['light', 'dark'].indexOf(params.theme) >= 0 && (params.theme === 'light' || root.getAttribute('data-has-dark') === 'true')) { ctrl.theme = params.theme; }
    if (params.density === 'compact') { ctrl.density = 'compact'; }
    if (['empty', 'loading', 'error'].indexOf(params.scenario) >= 0) { ctrl.scenario = params.scenario; }
    if (params.wireframe === '1') { ctrl.wireframe = true; }
    Object.keys(params).forEach(function (k) {
      if (k.indexOf('s.') === 0) { state[k.slice(2)] = params[k]; }
      if (k.indexOf('tab.') === 0) { var t = node(k.slice(4)); if (t) { selectTab(t, params[k], false); } }
    });
    applyCtrl();
    applyShowIf();
    if (params.modal) { openModal(params.modal); }
  }

  /* ---------- feedback pins: kept in memory and sessionStorage only, never sent anywhere ---------- */
  var FB_MAX = 100, FB_TEXT = 500;
  var FB_UI = '.dgs-fb, .dgs-fb-editor, .dgs-pin, .dgs-fb-dl, .dgs-controls, .dgs-showctl';
  var FB_SKIP = ['stack', 'row', 'columns', 'grid', 'divider', 'spacer'];
  var NODE_ID = /^[a-z0-9_-]{1,40}$/;
  var fb = { on: false, pins: [], key: '', layer: null, panel: null, list: null, live: null, note: null, area: null, count: null, editor: null, hover: null, queued: false, toggle: null };

  function clamp01(x) { return typeof x === 'number' && x >= 0 && x <= 1 ? x : 0.5; }
  function fbSay(msg) {
    if (fb.live) { fb.live.textContent = ''; fb.live.textContent = msg; }
    if (fb.note) { fb.note.textContent = msg; }
  }
  function fbNode(id) { return NODE_ID.test(id) ? $('[data-node="' + id + '"]') : null; }
  function themeNow() {
    if (ctrl.theme === 'light' || ctrl.theme === 'dark') { return ctrl.theme; }
    try { if (root.getAttribute('data-has-dark') === 'true' && window.matchMedia('(prefers-color-scheme: dark)').matches) { return 'dark'; } } catch (e) { /* ignore */ }
    return 'light';
  }
  function fbClean(p) {
    if (!p || typeof p.text !== 'string' || typeof p.node_id !== 'string' || !NODE_ID.test(p.node_id) || typeof p.screen !== 'string') { return null; }
    var vp = p.viewport || {};
    return {
      screen: p.screen.slice(0, 40), node_id: p.node_id, node_type: typeof p.node_type === 'string' ? p.node_type.slice(0, 30) : 'component',
      text: p.text.slice(0, FB_TEXT), fx: clamp01(p.fx), fy: clamp01(p.fy),
      viewport: { w: typeof vp.w === 'number' ? vp.w : 0, h: typeof vp.h === 'number' ? vp.h : 0 },
      theme: p.theme === 'dark' ? 'dark' : 'light', state_hash: typeof p.state_hash === 'string' ? p.state_hash.slice(0, 2000) : ''
    };
  }
  function fbLoad() {
    try {
      var raw = window.sessionStorage.getItem(fb.key);
      var list = raw ? JSON.parse(raw) : [];
      if (!Array.isArray(list)) { return []; }
      return list.slice(0, FB_MAX).map(fbClean).filter(function (p) { return p && p.text; });
    } catch (e) { return []; }
  }
  function fbSave() {
    try { window.sessionStorage.setItem(fb.key, JSON.stringify(fb.pins)); } catch (e) { /* unavailable (file or sandbox): pins stay in memory */ }
  }
  function fbJson() {
    var pins = fb.pins.map(function (p, i) {
      return { n: i + 1, screen: p.screen, node_id: p.node_id, node_type: p.node_type, text: p.text, viewport: { w: p.viewport.w, h: p.viewport.h }, theme: p.theme, state_hash: p.state_hash };
    });
    return JSON.stringify({ version: 1, document_title: doc.title, created_at: new Date().toISOString(), pins: pins }, null, 2);
  }

  /* markers and list */
  function fbPlace() {
    fb.queued = false;
    if (!fb.layer) { return; }
    var sx = window.pageXOffset, sy = window.pageYOffset;
    $$('.dgs-pin', fb.layer).forEach(function (b) {
      var p = fb.pins[parseInt(b.getAttribute('data-pin'), 10)];
      var n = p && fbNode(p.node_id);
      var show = fb.on && !!n && n.getClientRects().length > 0;
      b.hidden = !show;
      if (!show) { return; }
      var r = n.getBoundingClientRect();
      b.style.left = Math.round(r.left + sx + p.fx * r.width) + 'px';
      b.style.top = Math.round(r.top + sy + p.fy * r.height) + 'px';
    });
  }
  function fbSchedule() {
    if (fb.queued || !fb.layer) { return; }
    fb.queued = true;
    window.requestAnimationFrame(fbPlace);
  }
  function fbRender() {
    while (fb.layer.firstChild) { fb.layer.removeChild(fb.layer.firstChild); }
    while (fb.list.firstChild) { fb.list.removeChild(fb.list.firstChild); }
    fb.count.textContent = String(fb.pins.length);
    fb.pins.forEach(function (p, i) {
      var b = el('button', 'dgs-pin', String(i + 1));
      b.type = 'button';
      b.setAttribute('data-pin', String(i));
      b.setAttribute('aria-label', 'Pin ' + (i + 1) + ': ' + p.text + '. Press to edit.');
      fb.layer.appendChild(b);
      var li = el('li');
      li.appendChild(el('span', 'dgs-fb-text', (i + 1) + '. ' + p.node_type + ' (' + p.screen + '): ' + p.text));
      var acts = el('span', 'dgs-fb-actions');
      var ed = el('button', '', 'Edit'); ed.type = 'button'; ed.setAttribute('data-fb-edit', String(i)); ed.setAttribute('aria-label', 'Edit pin ' + (i + 1));
      var del = el('button', '', 'Delete'); del.type = 'button'; del.setAttribute('data-fb-del', String(i)); del.setAttribute('aria-label', 'Delete pin ' + (i + 1));
      acts.appendChild(ed); acts.appendChild(del); li.appendChild(acts);
      fb.list.appendChild(li);
    });
    fbPlace();
  }
  function fbRefocus(o) {
    var t = null;
    if (o && o.kind === 'pin') { t = $('.dgs-pin[data-pin="' + o.i + '"]', fb.layer); if (t && t.hidden) { t = null; } }
    else if (o && o.kind === 'edit') { t = $('[data-fb-edit="' + o.i + '"]', fb.panel); }
    else if (o && o.el && doc.contains(o.el)) { t = o.el; }
    if (!t) { t = fb.panel; }
    if (t && t.focus) { t.focus(); }
  }

  /* the comment editor */
  function fbCloseEditor() {
    if (fb.editor && fb.editor.parentNode) { fb.editor.parentNode.removeChild(fb.editor); }
    fb.editor = null;
  }
  function fbEdit(pin, index, cx, cy, opener) {
    fbCloseEditor();
    var box = el('div', 'dgs-fb-editor');
    box.setAttribute('role', 'dialog');
    box.setAttribute('aria-label', index < 0 ? 'Add a pin' : 'Edit pin ' + (index + 1));
    var label = el('label', '', (index < 0 ? 'Comment on ' : 'Comment for pin ' + (index + 1) + ' on ') + pin.node_type + ' “' + pin.node_id + '”');
    label.htmlFor = 'dgs-fb-text';
    var ta = el('textarea');
    ta.id = 'dgs-fb-text'; ta.rows = 4; ta.maxLength = FB_TEXT; ta.value = pin.text;
    var count = el('div', 'dgs-hint', ta.value.length + ' / ' + FB_TEXT);
    ta.addEventListener('input', function () { count.textContent = ta.value.length + ' / ' + FB_TEXT; });
    var row = el('div', 'dgs-fb-actions');
    var save = el('button', '', 'Save pin'), cancel = el('button', '', 'Cancel');
    save.type = 'button'; cancel.type = 'button';
    row.appendChild(save); row.appendChild(cancel);
    var del = null;
    if (index >= 0) { del = el('button', '', 'Delete pin'); del.type = 'button'; row.appendChild(del); }
    [label, ta, count, row].forEach(function (c) { box.appendChild(c); });
    doc.body.appendChild(box);
    fb.editor = box;
    box.style.left = Math.max(8, Math.min(cx + 12, window.innerWidth - box.offsetWidth - 8)) + 'px';
    box.style.top = Math.max(8, Math.min(cy + 12, window.innerHeight - box.offsetHeight - 8)) + 'px';
    function done() { fbCloseEditor(); }
    save.addEventListener('click', function () {
      var text = ta.value.trim().slice(0, FB_TEXT);
      if (!text) { fbSay('Write a comment before saving the pin.'); ta.focus(); return; }
      pin.text = text;
      if (index < 0) { fb.pins.push(pin); } else { fb.pins[index] = pin; }
      fbSave(); done(); fbRender();
      var at = index < 0 ? fb.pins.length - 1 : index;
      fbSay('Pin ' + (at + 1) + (index < 0 ? ' added.' : ' updated.'));
      fbRefocus(index < 0 ? { kind: 'pin', i: at } : opener);
    });
    cancel.addEventListener('click', function () { done(); fbRefocus(opener); });
    if (del) { del.addEventListener('click', function () { done(); fbDelete(index); }); }
    box.addEventListener('keydown', function (e) {
      if (e.key === 'Escape') { e.preventDefault(); e.stopPropagation(); done(); fbRefocus(opener); return; }
      if (e.key === 'Enter' && (e.ctrlKey || e.metaKey)) { e.preventDefault(); save.click(); return; }
      if (e.key === 'Tab') {
        e.stopPropagation();
        var items = $$('textarea,button', box);
        var first = items[0], last = items[items.length - 1];
        if (e.shiftKey && doc.activeElement === first) { e.preventDefault(); last.focus(); }
        else if (!e.shiftKey && doc.activeElement === last) { e.preventDefault(); first.focus(); }
      }
    });
    ta.focus();
  }
  function fbDelete(i) {
    fb.pins.splice(i, 1);
    fbSave(); fbRender();
    fbSay('Pin deleted. ' + fb.pins.length + (fb.pins.length === 1 ? ' pin' : ' pins') + ' left; the rest were renumbered.');
    fbRefocus(null);
  }
  function fbNew(n, cx, cy) {
    if (fb.pins.length >= FB_MAX) { fbSay('At most ' + FB_MAX + ' pins. Delete one first.'); return; }
    var r = n.getBoundingClientRect();
    var holder = n.closest('.dgs-screen[data-screen-view], .dgs-modal-wrap[data-screen]');
    var pin = {
      screen: holder ? (holder.getAttribute('data-screen-view') || holder.getAttribute('data-screen')) : currentScreen,
      node_id: n.getAttribute('data-node'), node_type: n.getAttribute('data-node-type') || 'component', text: '',
      fx: r.width ? Math.min(1, Math.max(0, (cx - r.left) / r.width)) : 0.5,
      fy: r.height ? Math.min(1, Math.max(0, (cy - r.top) / r.height)) : 0.5,
      viewport: { w: window.innerWidth, h: window.innerHeight }, theme: themeNow(), state_hash: shareHash()
    };
    fbEdit(pin, -1, cx, cy, { kind: 'el', el: doc.activeElement });
  }

  /* export */
  function fbCopy() {
    if (!fb.pins.length) { fbSay('There are no pins to copy yet.'); return; }
    var json = fbJson();
    function fallback() {
      fb.area.hidden = false; fb.area.value = json; fb.area.focus(); fb.area.select();
      var ok = false;
      try { ok = doc.execCommand('copy'); } catch (e) { ok = false; }
      fbSay(ok ? 'Feedback copied.' : 'Copying is not available here. The feedback is shown below; select it and copy it.');
    }
    try {
      if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(json).then(function () { fb.area.hidden = true; fbSay('Feedback copied to the clipboard.'); }, fallback);
        return;
      }
    } catch (e) { /* fall through */ }
    fallback();
  }
  function fbDownload() {
    if (!fb.pins.length) { fbSay('There are no pins to download yet.'); return; }
    try {
      var url = window.URL.createObjectURL(new window.Blob([fbJson()], { type: 'application/json' }));
      var a = el('a', 'dgs-fb-dl');
      a.href = url; a.download = 'feedback.json'; a.hidden = true;
      doc.body.appendChild(a); a.click(); doc.body.removeChild(a);
      window.setTimeout(function () { window.URL.revokeObjectURL(url); }, 1500);
      fbSay('Download started: feedback.json. If nothing downloads (a preview can block it), use Copy feedback.');
    } catch (e) { fbSay('Download is not available here. Use Copy feedback.'); }
  }

  /* mode on/off */
  function fbTabStops(on) {
    if (!on) {
      $$('[data-fb-tab]').forEach(function (e) { e.removeAttribute('tabindex'); e.removeAttribute('data-fb-tab'); });
      return;
    }
    $$('[data-node]').forEach(function (n) {
      if (n.hasAttribute('tabindex') || FB_SKIP.indexOf(n.getAttribute('data-node-type')) >= 0 || n.matches(FOCUSABLE) || $(FOCUSABLE, n) || n.hasAttribute('data-modal')) { return; }
      n.setAttribute('tabindex', '0'); n.setAttribute('data-fb-tab', '');
    });
  }
  function fbHover(n) {
    if (fb.hover === n) { return; }
    if (fb.hover) { fb.hover.classList.remove('dgs-fb-hover'); }
    fb.hover = n;
    if (n) { n.classList.add('dgs-fb-hover'); }
  }
  function fbMode(on) {
    fb.on = on;
    root.setAttribute('data-feedback', on ? 'true' : 'false');
    fb.toggle.setAttribute('aria-pressed', on ? 'true' : 'false');
    fb.panel.hidden = !on; fb.layer.hidden = !on;
    fbTabStops(on);
    if (!on) { fbCloseEditor(); fbHover(null); }
    fbPlace();
    fbSay(on ? 'Feedback mode on. Click a component, or focus it and press Enter, to pin a comment.' : 'Feedback mode off. The prototype works normally again.');
  }
  function fbInit() {
    var toggle = $('[data-feedback-toggle]');
    if (!toggle) { return; }
    fb.toggle = toggle;
    fb.key = 'dgs-feedback:' + doc.title;
    fb.layer = el('div', 'dgs-pins'); fb.layer.hidden = true;
    fb.live = el('div', 'dgs-sr'); fb.live.setAttribute('role', 'status'); fb.live.setAttribute('aria-live', 'polite');
    var p = el('section', 'dgs-fb');
    p.hidden = true; p.tabIndex = -1; p.setAttribute('aria-label', 'Feedback pins');
    var h = el('h2', '', 'Feedback pins (');
    fb.count = el('span', '', '0'); h.appendChild(fb.count); h.appendChild(doc.createTextNode(')'));
    fb.list = el('ol');
    var acts = el('div', 'dgs-fb-actions');
    var copy = el('button', '', 'Copy feedback'), dl = el('button', '', 'Download feedback');
    copy.type = 'button'; dl.type = 'button';
    copy.setAttribute('data-fb-copy', ''); dl.setAttribute('data-fb-download', '');
    acts.appendChild(copy); acts.appendChild(dl);
    fb.area = el('textarea'); fb.area.readOnly = true; fb.area.rows = 8; fb.area.hidden = true; fb.area.setAttribute('aria-label', 'Feedback as JSON');
    fb.note = el('p');
    [h, el('p', '', 'Feedback mode is on: clicks add pins instead of running actions. Switch Feedback off to use the prototype. Pins stay in this browser tab and are never sent anywhere.'), fb.list, acts, fb.area, fb.note].forEach(function (c) { p.appendChild(c); });
    fb.panel = p;
    doc.body.appendChild(fb.layer); doc.body.appendChild(p); doc.body.appendChild(fb.live);
    fb.pins = fbLoad();
    fbRender();
    toggle.addEventListener('click', function () { fbMode(!fb.on); });
    copy.addEventListener('click', fbCopy);
    dl.addEventListener('click', fbDownload);
    p.addEventListener('click', function (e) {
      var b = e.target.closest ? e.target.closest('[data-fb-edit],[data-fb-del]') : null;
      if (!b) { return; }
      if (b.hasAttribute('data-fb-edit')) {
        var i = parseInt(b.getAttribute('data-fb-edit'), 10), r = b.getBoundingClientRect();
        fbEdit(JSON.parse(JSON.stringify(fb.pins[i])), i, r.left - 280, r.top, { kind: 'edit', i: i });
      } else { fbDelete(parseInt(b.getAttribute('data-fb-del'), 10)); }
    });
    p.addEventListener('keydown', function (e) { if (e.key === 'Tab' || e.key === 'Escape') { e.stopPropagation(); } });
    fb.layer.addEventListener('click', function (e) {
      var b = e.target.closest ? e.target.closest('.dgs-pin') : null;
      if (!b) { return; }
      var i = parseInt(b.getAttribute('data-pin'), 10), r = b.getBoundingClientRect();
      fbEdit(JSON.parse(JSON.stringify(fb.pins[i])), i, r.left, r.top, { kind: 'pin', i: i });
    });
    /* While Feedback is on, a click or Enter on a component pins a comment instead of running its action. */
    doc.addEventListener('click', function (e) {
      if (!fb.on) { return; }
      var t = e.target;
      if (!t || !t.closest || t.closest(FB_UI)) { return; }
      e.preventDefault(); e.stopPropagation();
      if (fb.editor) { var ta = $('textarea', fb.editor); if (ta) { ta.focus(); } return; }
      var n = t.closest('[data-node]');
      if (!n) { fbSay('Click a component to pin a comment on it.'); return; }
      var r = n.getBoundingClientRect(), key = e.detail === 0 && e.clientX === 0 && e.clientY === 0;
      fbNew(n, key ? r.left + r.width / 2 : e.clientX, key ? r.top + Math.min(r.height / 2, 40) : e.clientY);
    }, true);
    doc.addEventListener('keydown', function (e) {
      if (!fb.on || fb.editor || e.key !== 'Enter' || e.ctrlKey || e.metaKey || e.altKey) { return; }
      var t = e.target;
      if (!t || !t.closest || t.closest(FB_UI)) { return; }
      var n = t.closest('[data-node]');
      if (!n) { return; }
      e.preventDefault(); e.stopPropagation();
      var r = (t.getBoundingClientRect ? t : n).getBoundingClientRect();
      fbNew(n, r.left + r.width / 2, r.top + Math.min(r.height / 2, 40));
    }, true);
    doc.addEventListener('mouseover', function (e) {
      if (!fb.on) { return; }
      var t = e.target;
      fbHover(t && t.closest && !t.closest(FB_UI) ? t.closest('[data-node]') : null);
    });
    window.addEventListener('resize', fbSchedule);
    doc.addEventListener('click', fbSchedule);
    doc.addEventListener('change', fbSchedule);
  }

  /* ---------- events ---------- */
  doc.addEventListener('click', function (e) {
    var t = e.target;
    if (!t.closest) { return; }
    var b;
    /* A fragment link inside a srcdoc iframe resolves against the PARENT page's address, so let the runtime
       move the hash itself instead of letting the browser follow the link. */
    if ((b = t.closest('a[href^="#"]'))) {
      e.preventDefault();
      try { window.location.hash = b.getAttribute('href'); } catch (err) { /* ignore */ }
    }
    if ((b = t.closest('[data-modal-close]'))) { closeModal(b.closest('[data-modal]').getAttribute('data-modal')); return; }
    if ((b = t.closest('[data-modal-backdrop]'))) {
      var m = b.closest('[data-modal]');
      if (m.getAttribute('data-dismissible') !== 'false') { closeModal(m.getAttribute('data-modal')); }
      return;
    }
    if ((b = t.closest('[role="tab"]'))) { selectTab(b.closest('[data-tabs]'), b.getAttribute('data-tab'), false); }
    if ((b = t.closest('[data-coll-btn]'))) { toggleCollapsible(b.closest('[data-collapsible]')); return; }
    if ((b = t.closest('[data-menu-toggle]'))) { toggleMenu(b.closest('.dgs-sidemenu, .dgs-navbar')); return; }
    if ((b = t.closest('[data-sort]'))) {
      var table = b.closest('[data-table]'), s = ts(table), idx = $$('thead th', table).indexOf(b.closest('th'));
      if (s.sort === idx) { s.dir = -s.dir; } else { s.sort = idx; s.dir = 1; }
      renderTable(table);
      return;
    }
    if ((b = t.closest('[data-pager]'))) { var tb = b.closest('[data-table]'); ts(tb).page += parseInt(b.getAttribute('data-pager'), 10); renderTable(tb); return; }
    if ((b = t.closest('[data-page]'))) { setPage(b.closest('[data-pagination]'), b); return; }
    if ((b = t.closest('[data-page-step]'))) {
      var nav = b.closest('[data-pagination]'), pages = $$('[data-page]', nav);
      var cur = pages.indexOf($('[data-page][aria-current="page"]', nav)), next = cur + parseInt(b.getAttribute('data-page-step'), 10);
      if (next >= 0 && next < pages.length) { setPage(nav, pages[next]); }
      return;
    }
    if ((b = t.closest('[data-retry]'))) { ctrl.scenario = 'populated'; applyCtrl(); return; }
    if ((b = t.closest('[data-share]'))) { share(); return; }
    if ((b = t.closest('[data-controls-hide]'))) { root.setAttribute('data-controls', 'hidden'); var bar = $('[data-controls-bar]'); if (bar) { bar.hidden = true; } var sh = $('[data-controls-show]'); if (sh) { sh.hidden = false; sh.focus(); } savePrefs(); return; }
    if ((b = t.closest('[data-controls-show]'))) { root.setAttribute('data-controls', 'true'); var bar2 = $('[data-controls-bar]'); if (bar2) { bar2.hidden = false; } b.hidden = true; savePrefs(); return; }
    if ((b = t.closest('[data-actions]')) && !b.matches('form')) { runActions(b, 'click'); }
  });
  doc.addEventListener('keydown', function (e) {
    trapKeys(e);
    tabKeys(e);
    accordionKeys(e);
    var t = e.target;
    if (t.matches && t.matches('[data-clickable][role="button"]') && (e.key === 'Enter' || e.key === ' ')) { e.preventDefault(); runActions(t, 'click'); }
  });
  doc.addEventListener('input', function (e) {
    var t = e.target;
    if (t.matches && t.matches('[data-filter]')) { var tb = t.closest('[data-table]'); ts(tb).q = t.value; ts(tb).page = 0; renderTable(tb); return; }
    handleChange(t, false);
  });
  doc.addEventListener('change', function (e) {
    var t = e.target;
    if (t.matches && t.matches('[data-control]')) { onControl(t); return; }
    handleChange(t, true);
  });
  doc.addEventListener('focusout', function (e) {
    var t = e.target;
    if (t.closest && t.closest('[data-field]') && t.hasAttribute && t.hasAttribute('data-bind')) { var f = t.closest('[data-field]'); f.setAttribute('data-touched', ''); validateField(f, true); }
  });
  function handleChange(t, isChange) {
    if (!t.hasAttribute || !t.hasAttribute('data-bind')) { return; }
    var v = readControl(t);
    if (v !== undefined) { setState(t.getAttribute('data-bind'), v); }
    var f = t.closest('[data-field]');
    if (f) { validateField(f, f.hasAttribute('data-touched') || isChange); }
    var form = t.closest('[data-form]');
    if (form) { syncSubmit(form); }
    if (isChange && t.hasAttribute('data-actions')) { runActions(t, 'change'); }
  }
  doc.addEventListener('submit', function (e) {
    var form = e.target;
    e.preventDefault();
    if (!form.hasAttribute || !form.hasAttribute('data-form')) { return; }
    var out = $('[data-form-result]', form);
    if (out) { out.textContent = ''; out.removeAttribute('data-kind'); }
    if (!validateForm(form, true)) {
      var bad = $('[aria-invalid="true"]', form);
      if (bad) { bad.focus(); }
      if (out) { out.textContent = 'Please fix the highlighted fields.'; out.setAttribute('data-kind', 'error'); }
      return;
    }
    var btn = $('button[type="submit"]', form);
    if (btn) { btn.disabled = true; btn.setAttribute('aria-busy', 'true'); }
    wait(600, function () {
      if (btn) { btn.removeAttribute('aria-busy'); }
      runActions(form, 'submit');
      syncSubmit(form);
    });
  });
  function onControl(c) {
    var k = c.getAttribute('data-control');
    ctrl[k] = c.type === 'checkbox' ? c.checked : c.value;
    applyCtrl();
    savePrefs();
  }
  window.addEventListener('hashchange', onHash);

  /* ---------- start ---------- */
  function init() {
    initState();
    var prefs = loadPrefs();
    if (prefs) {
      if (['auto', 'light', 'dark'].indexOf(prefs.theme) >= 0 && (prefs.theme !== 'dark' || root.getAttribute('data-has-dark') === 'true')) { ctrl.theme = prefs.theme; }
      if (prefs.density === 'compact') { ctrl.density = 'compact'; }
      if (['system', 'full', 'reduced'].indexOf(prefs.motion) >= 0) { ctrl.motion = prefs.motion; }
      if (SPEED[prefs.speed] !== undefined) { ctrl.speed = prefs.speed; }
      if (prefs.hidden && root.getAttribute('data-controls') === 'true') {
        root.setAttribute('data-controls', 'hidden');
        var bar = $('[data-controls-bar]'); if (bar) { bar.hidden = true; }
        var sh = $('[data-controls-show]'); if (sh) { sh.hidden = false; }
      }
    }
    if (root.getAttribute('data-has-dark') !== 'true' && ctrl.theme === 'dark') { ctrl.theme = 'auto'; }
    var h = parseHash();
    applyCtrl();
    applyShowIf();
    showScreen(hasScreen(h.screen) ? h.screen : root.getAttribute('data-start'), false);
    $$('[data-table]').forEach(renderTable);
    $$('[data-form]').forEach(syncSubmit);
    applyHashState(h.params);
    fbInit();
  }
  init();
}());
