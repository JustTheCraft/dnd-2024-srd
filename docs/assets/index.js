
(function(){
  let data = window.INDEX_DATA || [];
  const cols = window.INDEX_COLS || [];
  const tbody = document.querySelector('#index-table tbody');
  const count = document.getElementById('count');
  let sortKey = 'name';
  let sortDir = 1;
  function val(row, key){
    const v = row[key];
    if (Array.isArray(v)) return v.join(', ');
    if (typeof v === 'boolean') return v ? 'Yes' : 'No';
    return v == null ? '' : String(v);
  }
  function matches(row){
    const filters = document.querySelectorAll('[data-filter]');
    for (const f of filters) {
      const key = f.getAttribute('data-filter');
      const q = f.value.trim();
      if (!q) continue;
      if (key === 'q') {
        if (!row.name.toLowerCase().includes(q.toLowerCase())) return false;
        continue;
      }
      if (key === 'components') {
        const c = row.components || '';
        if (!new RegExp('\\b' + q + '\\b').test(c)) return false;
        continue;
      }
      if (key === 'ritual' || key === 'concentration' || key === 'attunement') {
        const yes = !!row[key];
        if ((q === 'Yes') !== yes) return false;
        continue;
      }
      if (key === 'prerequisite' && q === 'None') {
        if (row.prerequisite) return false;
        continue;
      }
      const v = row[key];
      if (Array.isArray(v)) {
        if (!v.includes(q) && !v.join(', ').includes(q)) return false;
      } else if (key === 'skills') {
        if (!(row.skills || '').includes(q)) return false;
      } else if (String(v) !== q) return false;
    }
    return true;
  }
  function cmp(a,b){
    let av = val(a, sortKey), bv = val(b, sortKey);
    const an = parseFloat(av), bn = parseFloat(bv);
    if (!isNaN(an) && !isNaN(bn) && /^[0-9./]+$/.test(av) && /^[0-9./]+$/.test(bv)) {
      const af = av.includes('/') ? eval(av) : an;
      const bf = bv.includes('/') ? eval(bv) : bn;
      return (af - bf) * sortDir;
    }
    return av.localeCompare(bv, undefined, {numeric:true}) * sortDir;
  }
  function render(){
    const rows = data.filter(matches).sort(cmp);
    tbody.innerHTML = rows.map(r => '<tr>' + cols.map(k => {
      const text = val(r,k);
      if (k === 'name') {
        const href = '../' + r.url;
        return '<td><a href="' + href + '">' + text.replace(/</g,'&lt;') + '</a>' + (r.homebrew ? ' <span class="homebrew-badge">Homebrew</span>' : '') + '</td>';
      }
      return '<td>' + text.replace(/</g,'&lt;') + '</td>';
    }).join('') + '</tr>').join('');
    count.textContent = rows.length + ' of ' + data.length;
  }
  document.querySelectorAll('[data-filter]').forEach(f => f.addEventListener('input', render));
  document.querySelectorAll('#index-table th').forEach(th => th.addEventListener('click', () => {
    const k = th.getAttribute('data-key');
    if (sortKey === k) sortDir *= -1; else { sortKey = k; sortDir = 1; }
    render();
  }));
  const reset = document.getElementById('reset-filters');
  if (reset) reset.addEventListener('click', () => {
    document.querySelectorAll('[data-filter]').forEach(f => f.value = '');
    render();
  });
  document.querySelectorAll('#index-table th').forEach(th => th.addEventListener('keydown', e => {
    if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); th.click(); }
  }));
  fetch(document.getElementById('index-table').getAttribute('data-src'))
    .then(r => { if (!r.ok) throw new Error('HTTP ' + r.status); return r.json(); })
    .then(d => { data = d; render(); })
    .catch(e => { count.textContent = 'Unable to load index: ' + e.message; });
})();
