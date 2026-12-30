
(function(){
  const ABILITIES = [
    { key: 'STR', name: 'Strength' },
    { key: 'DEX', name: 'Dexterity' },
    { key: 'CON', name: 'Constitution' },
    { key: 'INT', name: 'Intelligence' },
    { key: 'WIS', name: 'Wisdom' },
    { key: 'CHA', name: 'Charisma' }
  ];
  const COST_TABLE = { 8: 0, 9: 1, 10: 2, 11: 3, 12: 4, 13: 5, 14: 7, 15: 9 };
  const MAX_POINTS = 27;
  const MAX_TOTAL = 20;

  let scores = Object.fromEntries(ABILITIES.map(a => [a.key, 8]));
  let bgBonus = Object.fromEntries(ABILITIES.map(a => [a.key, 0]));
  let backgrounds = Array.isArray(window.SRD_BACKGROUNDS) ? window.SRD_BACKGROUNDS : [];

  const tbody = document.getElementById('pb-ability-table');
  const bgSelect = document.getElementById('pb-background');
  const modeSelect = document.getElementById('pb-bonus-mode');
  const bgInfo = document.getElementById('pb-bg-info');
  const pointsUsedEl = document.getElementById('pb-points-used');
  const pointsLeftEl = document.getElementById('pb-points-left');
  const resetBtn = document.getElementById('pb-reset');

  function modifier(score) {
    return Math.floor((score - 10) / 2);
  }

  function totalCost(map) {
    return ABILITIES.reduce((sum, a) => sum + COST_TABLE[map[a.key]], 0);
  }

  function selectedBackground() {
    const name = bgSelect.value;
    if (!name) return null;
    return backgrounds.find(b => b.name === name) || null;
  }

  function eligibleKeys() {
    const bg = selectedBackground();
    if (!bg || !Array.isArray(bg.abilities) || !bg.abilities.length) {
      return new Set(ABILITIES.map(a => a.key));
    }
    const allowed = new Set();
    for (const a of ABILITIES) {
      if (bg.abilities.includes(a.name)) allowed.add(a.key);
    }
    return allowed;
  }

  function populateBackgrounds() {
    while (bgSelect.options.length > 1) bgSelect.remove(1);
    backgrounds.forEach(bg => {
      const opt = document.createElement('option');
      opt.value = bg.name;
      opt.textContent = bg.name + ' (' + bg.abilities.join(', ') + ')';
      bgSelect.appendChild(opt);
    });
  }

  function createTable() {
    tbody.innerHTML = '';
    ABILITIES.forEach(a => {
      const tr = document.createElement('tr');
      tr.innerHTML =
        '<td class="pb-ability">' + a.key + '<small>' + a.name + '</small></td>' +
        '<td class="num" id="pb-' + a.key + '-score">8</td>' +
        '<td class="num"><span class="pb-step">' +
          '<button type="button" data-stat="' + a.key + '" data-delta="-1" aria-label="Decrease ' + a.name + '">−</button>' +
          '<button type="button" data-stat="' + a.key + '" data-delta="1" aria-label="Increase ' + a.name + '">+</button>' +
        '</span></td>' +
        '<td><select class="pb-bonus-select" data-stat="' + a.key + '" aria-label="' + a.name + ' background bonus">' +
          '<option value="0">+0</option>' +
          '<option value="1">+1</option>' +
          '<option value="2">+2</option>' +
        '</select></td>' +
        '<td class="num"><strong id="pb-' + a.key + '-total">8</strong></td>' +
        '<td class="num pb-mod" id="pb-' + a.key + '-mod">-1</td>' +
        '<td class="num" id="pb-' + a.key + '-cost">0</td>';
      tbody.appendChild(tr);
    });

    tbody.querySelectorAll('button[data-stat]').forEach(btn => {
      btn.addEventListener('click', () => changeScore(btn.dataset.stat, parseInt(btn.dataset.delta, 10)));
    });
    tbody.querySelectorAll('.pb-bonus-select').forEach(sel => {
      sel.addEventListener('change', updateBackgroundBonus);
    });
    updateBackgroundInfo();
    updateBackgroundBonus();
  }

  function changeScore(stat, delta) {
    const next = scores[stat] + delta;
    if (next < 8 || next > 15) return;
    const trial = Object.assign({}, scores, { [stat]: next });
    if (totalCost(trial) <= MAX_POINTS) {
      scores[stat] = next;
      updateUI();
    }
  }

  function updateBackgroundInfo() {
    const bg = selectedBackground();
    if (!bg) {
      bgInfo.hidden = true;
      bgInfo.innerHTML = '';
      return;
    }
    const href = '../' + bg.url;
    bgInfo.hidden = false;
    bgInfo.innerHTML =
      '<strong><a href="' + href + '">' + bg.name + '</a></strong> — ' +
      'Abilities: ' + bg.abilities.join(', ') +
      (bg.feat ? ' · Origin Feat: ' + bg.feat : '') +
      (bg.skills ? ' · Skills: ' + bg.skills : '');
  }

  function updateBackgroundBonus() {
    const mode = modeSelect.value;
    const allowed = eligibleKeys();
    const selects = tbody.querySelectorAll('.pb-bonus-select');
    const bonusCounts = { 1: 0, 2: 0 };

    selects.forEach(sel => {
      const stat = sel.dataset.stat;
      if (!allowed.has(stat)) {
        sel.value = '0';
        sel.disabled = true;
        bgBonus[stat] = 0;
      } else {
        sel.disabled = false;
        let val = parseInt(sel.value, 10) || 0;
        if (mode === '1-1-1' && val === 2) {
          val = 0;
          sel.value = '0';
        }
        bgBonus[stat] = val;
        if (val > 0) bonusCounts[val]++;
      }
    });

    selects.forEach(sel => {
      const stat = sel.dataset.stat;
      if (!allowed.has(stat)) return;
      const current = parseInt(sel.value, 10) || 0;
      for (const opt of sel.options) {
        const val = parseInt(opt.value, 10);
        opt.disabled = false;
        if (mode === '2-1') {
          if (val === 2 && bonusCounts[2] >= 1 && current !== 2) opt.disabled = true;
          if (val === 1 && bonusCounts[1] >= 1 && current !== 1) opt.disabled = true;
        } else if (mode === '1-1-1') {
          if (val === 2) opt.disabled = true;
          if (val === 1 && bonusCounts[1] >= 3 && current !== 1) opt.disabled = true;
        }
      }
    });

    updateUI();
  }

  function resetBackgroundBonus(autoFillTriple) {
    const allowed = eligibleKeys();
    const mode = modeSelect.value;
    const bg = selectedBackground();
    tbody.querySelectorAll('.pb-bonus-select').forEach(sel => {
      const stat = sel.dataset.stat;
      if (autoFillTriple && bg && mode === '1-1-1' && allowed.has(stat)) {
        sel.value = '1';
      } else {
        sel.value = '0';
      }
    });
    bgBonus = Object.fromEntries(ABILITIES.map(a => [a.key, 0]));
    updateBackgroundBonus();
  }

  function resetAll() {
    scores = Object.fromEntries(ABILITIES.map(a => [a.key, 8]));
    bgSelect.value = '';
    modeSelect.value = '2-1';
    updateBackgroundInfo();
    resetBackgroundBonus(false);
  }

  function updateUI() {
    const used = totalCost(scores);
    const left = MAX_POINTS - used;

    ABILITIES.forEach(a => {
      const base = scores[a.key];
      const bonus = bgBonus[a.key];
      const total = Math.min(MAX_TOTAL, base + bonus);
      const mod = modifier(total);
      const cost = COST_TABLE[base];

      document.getElementById('pb-' + a.key + '-score').textContent = base;
      document.getElementById('pb-' + a.key + '-total').textContent = total;
      document.getElementById('pb-' + a.key + '-mod').textContent = (mod >= 0 ? '+' : '') + mod;
      document.getElementById('pb-' + a.key + '-cost').textContent = cost;

      const decBtn = tbody.querySelector('button[data-stat="' + a.key + '"][data-delta="-1"]');
      const incBtn = tbody.querySelector('button[data-stat="' + a.key + '"][data-delta="1"]');
      if (decBtn) decBtn.disabled = base <= 8;
      if (incBtn) {
        const nextCost = base < 15 ? (COST_TABLE[base + 1] - cost) : Infinity;
        incBtn.disabled = base >= 15 || nextCost > left;
      }
    });

    pointsUsedEl.textContent = used;
    pointsLeftEl.textContent = left;
  }

  bgSelect.addEventListener('change', () => {
    updateBackgroundInfo();
    resetBackgroundBonus(true);
  });
  modeSelect.addEventListener('change', () => resetBackgroundBonus(true));
  resetBtn.addEventListener('click', resetAll);

  populateBackgrounds();
  createTable();
})();
