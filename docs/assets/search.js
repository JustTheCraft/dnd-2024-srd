
(function(){
  const input = document.getElementById('search-q');
  const list = document.getElementById('search-results');
  const count = document.getElementById('search-count');
  const params = new URLSearchParams(location.search);
  let index = [];
  fetch('assets/search-index.json').then(r => r.json()).then(d => { index = d; if (params.get('q')) { input.value = params.get('q'); run(); } });
  function run(){
    const q = input.value.trim().toLowerCase();
    if (!q) { list.innerHTML=''; count.textContent=''; return; }
    const hits = [];
    for (const item of index) {
      const title = item.title.toLowerCase();
      const text = (item.text || '').toLowerCase();
      const alias = (item.alias || '').toLowerCase();
      if (title.includes(q) || text.includes(q) || alias.includes(q)) {
        hits.push({item, score: title === q ? 0 : (title.includes(q) || alias.includes(q)) ? 1 : 2});
      }
    }
    hits.sort((a,b) => a.score - b.score || a.item.title.localeCompare(b.item.title));
    count.textContent = hits.length + ' results';
    list.innerHTML = hits.slice(0, 80).map(h => {
      const i = h.item;
      const pos = (i.text || '').toLowerCase().indexOf(q);
      const snip = pos >= 0 ? i.text.slice(Math.max(0,pos-60), pos+120) : (i.text || '').slice(0,140);
      return '<li><a href="' + i.url + '"><strong>' + i.title.replace(/</g,'&lt;') + '</strong>' + (i.homebrew ? ' <span class="homebrew-badge">Homebrew</span>' : '') + '<br><small>' + i.section + ' — ' + snip.replace(/</g,'&lt;') + '</small></a></li>';
    }).join('');
  }
  input.addEventListener('input', run);
})();
