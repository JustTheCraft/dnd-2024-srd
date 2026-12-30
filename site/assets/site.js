
(function(){
  const root = document.documentElement;
  const saved = localStorage.getItem('theme');
  if (saved) root.setAttribute('data-theme', saved);
  else if (window.matchMedia && matchMedia('(prefers-color-scheme: dark)').matches) root.setAttribute('data-theme','dark');
  const t = document.getElementById('theme-toggle');
  if (t) t.onclick = () => {
    const next = root.getAttribute('data-theme') === 'dark' ? 'light' : 'dark';
    root.setAttribute('data-theme', next);
    localStorage.setItem('theme', next);
  };
  const n = document.getElementById('nav-toggle');
  if (n) n.onclick = () => document.getElementById('sidenav').classList.toggle('open');
})();
