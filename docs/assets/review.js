(function () {
  'use strict';
  var cfg = window.SRD_REVIEW;
  if (!cfg || !cfg.items || !cfg.items.length) return;
  var items = cfg.items;
  var total = items.length;
  var KEY_POS = cfg.storageKey + ':current';
  var KEY_DONE = cfg.storageKey + ':reviewed';
  var bySlug = {};
  items.forEach(function (it, i) { bySlug[it.slug] = i; });
  Object.keys(cfg.aliases || {}).forEach(function (old) {
    var target = cfg.aliases[old];
    if (!(old in bySlug) && target in bySlug) bySlug[old] = bySlug[target];
  });
  Object.keys(cfg.removed || {}).forEach(function (old) {
    var target = cfg.removed[old];
    if (!(old in bySlug) && target in bySlug) bySlug[old] = bySlug[target];
  });

  var groups = [];
  var groupIndex = {};
  items.forEach(function (it, i) {
    if (!(it.group in groupIndex)) {
      groupIndex[it.group] = groups.length;
      groups.push({ key: it.group, label: it.groupLabel, first: i, count: 0 });
    }
    groups[groupIndex[it.group]].count++;
  });

  function $(id) { return document.getElementById(id); }
  var el = {
    prev: [$('rv-prev'), $('rv-prev-bottom')],
    next: [$('rv-next'), $('rv-next-bottom')],
    pos: [$('rv-pos'), $('rv-pos-bottom')],
    content: $('rv-content'),
    search: $('rv-search'),
    list: $('rv-list'),
    group: $('rv-group'),
    done: $('rv-reviewed'),
    doneCount: $('rv-reviewed-count'),
    open: $('rv-open'),
    stage: $('rv-stage')
  };

  function load(key, fallback) {
    try { var v = localStorage.getItem(key); return v === null ? fallback : v; } catch (e) { return fallback; }
  }
  function save(key, value) {
    try { localStorage.setItem(key, value); } catch (e) { /* storage unavailable */ }
  }
  var reviewed = {};
  try {
    var arr = JSON.parse(load(KEY_DONE, '[]'));
    if (Array.isArray(arr)) arr.forEach(function (s) {
      if (s in (cfg.removed || {})) return;
      if (s in bySlug) reviewed[items[bySlug[s]].slug] = true;
    });
  } catch (e) { reviewed = {}; }

  function hashSlug() {
    var h = location.hash.replace(/^#/, '');
    try { h = decodeURIComponent(h); } catch (e) { /* keep raw */ }
    return h;
  }

  var current = 0;
  var h = hashSlug();
  if (h && h in bySlug) current = bySlug[h];
  else {
    var saved = load(KEY_POS, '');
    if (saved in bySlug) current = bySlug[saved];
  }

  function ordinal(n) {
    var s = ['th', 'st', 'nd', 'rd'], v = n % 100;
    return n + (s[(v - 20) % 10] || s[v] || s[0]);
  }

  function positionInGroup(i) {
    var g = groups[groupIndex[items[i].group]];
    return { group: g, n: i - g.first + 1 };
  }

  function reviewedCount() {
    var c = 0;
    for (var k in reviewed) if (reviewed[k]) c++;
    return c;
  }

  function render(scroll) {
    var it = items[current];
    el.content.innerHTML = it.html;
    var pg = positionInGroup(current);
    var text = pg.group.label + ', ' + pg.n + ' of ' + pg.group.count + ' · ' + (current + 1) + ' of ' + total + ' overall';
    el.pos.forEach(function (p) { if (p) p.textContent = text; });
    el.prev.forEach(function (b) { if (b) b.disabled = current === 0; });
    el.next.forEach(function (b) { if (b) b.disabled = current === total - 1; });
    el.group.value = it.group;
    el.done.checked = !!reviewed[it.slug];
    el.doneCount.textContent = 'Reviewed: ' + reviewedCount() + ' of ' + total;
    el.open.href = '../' + it.url;
    el.stage.classList.toggle('rv-is-reviewed', !!reviewed[it.slug]);
    document.title = it.name + ' · ' + cfg.title + ' · SRD 5.2.1';
    save(KEY_POS, it.slug);
    if (hashSlug() !== it.slug) {
      try { history.replaceState(null, '', '#' + it.slug); }
      catch (e) { location.hash = it.slug; }
    }
    if (scroll) {
      var top = el.stage.getBoundingClientRect().top + window.pageYOffset - 70;
      if (window.pageYOffset > top) window.scrollTo(0, Math.max(0, top));
    }
  }

  function go(i, scroll) {
    if (i < 0 || i >= total) return;
    current = i;
    render(scroll !== false);
    closeList();
  }

  el.content.addEventListener('click', function (e) {
    var link = e.target.closest ? e.target.closest('a.homebrew-original-link') : null;
    if (!link) return;
    var original = el.content.querySelector('#original-srd');
    if (original) {
      e.preventDefault();
      original.open = true;
      original.scrollIntoView({block:'start'});
    }
  });

  el.prev.forEach(function (b) { if (b) b.addEventListener('click', function () { go(current - 1); }); });
  el.next.forEach(function (b) { if (b) b.addEventListener('click', function () { go(current + 1); }); });

  document.addEventListener('keydown', function (e) {
    if (e.altKey || e.ctrlKey || e.metaKey || e.shiftKey) return;
    var t = e.target;
    var tag = t && t.tagName ? t.tagName.toLowerCase() : '';
    var typing = tag === 'input' || tag === 'select' || tag === 'textarea' || (t && t.isContentEditable);
    if (e.key === 'ArrowLeft' && !typing) { e.preventDefault(); go(current - 1); }
    else if (e.key === 'ArrowRight' && !typing) { e.preventDefault(); go(current + 1); }
  });

  window.addEventListener('hashchange', function () {
    var s = hashSlug();
    if (s in bySlug && bySlug[s] !== current) { current = bySlug[s]; render(true); }
  });

  // Group selector: jump to the first entry of that group.
  groups.forEach(function (g) {
    var o = document.createElement('option');
    o.value = g.key;
    o.textContent = g.label + ' (' + g.count + ')';
    el.group.appendChild(o);
  });
  el.group.addEventListener('change', function () {
    var g = groups[groupIndex[el.group.value]];
    if (g) go(g.first);
  });

  // Searchable jump list, in review order.
  var active = -1;
  var shown = [];
  function norm(s) { return s.toLowerCase().replace(/[’']/g, ''); }
  function closeList() {
    el.list.hidden = true;
    el.search.setAttribute('aria-expanded', 'false');
    active = -1;
  }
  function openList(filter) {
    var q = norm(filter || '').trim();
    shown = [];
    el.list.innerHTML = '';
    var lastGroup = null;
    items.forEach(function (it, i) {
      if (q && norm(it.name).indexOf(q) === -1) return;
      if (it.group !== lastGroup) {
        var hd = document.createElement('li');
        hd.className = 'rv-list-group';
        hd.setAttribute('role', 'presentation');
        hd.textContent = it.groupLabel;
        el.list.appendChild(hd);
        lastGroup = it.group;
      }
      var li = document.createElement('li');
      li.setAttribute('role', 'option');
      li.id = 'rv-opt-' + i;
      li.dataset.index = i;
      li.textContent = it.name;
      if (reviewed[it.slug]) li.classList.add('rv-done');
      if (i === current) li.classList.add('rv-current');
      el.list.appendChild(li);
      shown.push(li);
    });
    if (!shown.length) {
      var none = document.createElement('li');
      none.className = 'rv-list-empty';
      none.textContent = 'No matches';
      el.list.appendChild(none);
    }
    el.list.hidden = false;
    el.search.setAttribute('aria-expanded', 'true');
    active = -1;
    var cur = el.list.querySelector('.rv-current');
    if (cur && !q) el.list.scrollTop = cur.offsetTop - el.list.clientHeight / 2;
  }
  function highlight(n) {
    if (!shown.length) return;
    if (active >= 0 && shown[active]) shown[active].classList.remove('rv-active');
    active = (n + shown.length) % shown.length;
    shown[active].classList.add('rv-active');
    shown[active].scrollIntoView({ block: 'nearest' });
    el.search.setAttribute('aria-activedescendant', shown[active].id);
  }
  el.search.addEventListener('focus', function () { openList(el.search.value); });
  el.search.addEventListener('input', function () { openList(el.search.value); });
  el.search.addEventListener('keydown', function (e) {
    if (e.key === 'ArrowDown') { e.preventDefault(); if (el.list.hidden) openList(el.search.value); highlight(active + 1); }
    else if (e.key === 'ArrowUp') { e.preventDefault(); if (el.list.hidden) openList(el.search.value); highlight(active - 1); }
    else if (e.key === 'Enter') {
      e.preventDefault();
      var pick = active >= 0 ? shown[active] : shown[0];
      if (pick) { go(parseInt(pick.dataset.index, 10)); el.search.value = ''; el.search.blur(); }
    } else if (e.key === 'Escape') { closeList(); el.search.blur(); }
  });
  el.list.addEventListener('mousedown', function (e) {
    var li = e.target.closest('li[data-index]');
    if (!li) return;
    e.preventDefault();
    go(parseInt(li.dataset.index, 10));
    el.search.value = '';
  });
  el.search.addEventListener('blur', function () { setTimeout(closeList, 120); });
  document.addEventListener('click', function (e) {
    if (!el.list.contains(e.target) && e.target !== el.search) closeList();
  });

  el.done.addEventListener('change', function () {
    var slug = items[current].slug;
    if (el.done.checked) reviewed[slug] = true; else delete reviewed[slug];
    save(KEY_DONE, JSON.stringify(Object.keys(reviewed).filter(function (k) { return reviewed[k]; })));
    el.doneCount.textContent = 'Reviewed: ' + reviewedCount() + ' of ' + total;
    el.stage.classList.toggle('rv-is-reviewed', !!reviewed[slug]);
  });

  render(false);

  // The hash names the entry, and entry headings share that id, so undo the browser's anchor scroll.
  if ('scrollRestoration' in history) history.scrollRestoration = 'manual';
  window.scrollTo(0, 0);
  window.addEventListener('load', function () { window.scrollTo(0, 0); });
})();
