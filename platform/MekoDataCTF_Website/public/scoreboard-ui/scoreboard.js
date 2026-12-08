(() => {
  'use strict';

  const rowsNode = document.getElementById('score-rows');
  const roundNode = document.querySelector('[data-round]');
  const tickNode = document.querySelector('[data-tick]');
  const maxTeams = 10;
  let etag = null;
  let source = null;
  let failures = 0;
  let pollTimer = null;

  const normalize = value => String(value || '').trim().toLocaleLowerCase();
  const number = value => Number.isFinite(Number(value)) ? Number(value) : 0;
  const format = value => new Intl.NumberFormat('en-US', { maximumFractionDigits: 2 }).format(number(value));
  const formatPercent = value => `${new Intl.NumberFormat('en-US', { maximumFractionDigits: 2 }).format(value)}%`;

  function sizeRows(count) {
    const visibleRows = Math.min(maxTeams, Math.max(4, count || 4));
    const rowHeight = Math.max(28, (window.innerHeight * 0.825 - 224) / visibleRows);
    const rankSize = Math.max(24, Math.min(88, Math.floor(rowHeight * 0.78), Math.floor(window.innerWidth * 0.055)));
    const rowFont = Math.max(21, Math.min(49, Math.floor(rowHeight * 0.48), Math.floor(49 - (visibleRows - 3) * 3.15)));
    rowsNode.style.setProperty('--n', visibleRows);
    rowsNode.style.setProperty('--rank-px', `${rankSize}px`);
    rowsNode.style.setProperty('--row-font-px', `${rowFont}px`);
  }

  function medalSvg(rank) {
    const metals = {
      1: ['#7e4400', '#e2a723', '#fff1a0'],
      2: ['#475361', '#bec8d4', '#ffffff'],
      3: ['#71391e', '#ce8051', '#ffd2a3'],
    };
    const [dark, middle, light] = metals[rank];
    const leaves = [
      [77, 180, -48], [64, 164, -56], [54, 147, -67], [49, 129, -78],
      [50, 111, -94], [55, 94, -109], [65, 79, -123],
    ].map(([x, y, turn]) => `
      <ellipse cx="${x - 7}" cy="${y - 5}" rx="8" ry="17" transform="rotate(${turn} ${x - 7} ${y - 5})"/>
      <ellipse cx="${x + 9}" cy="${y - 10}" rx="7" ry="15" transform="rotate(${turn + 69} ${x + 9} ${y - 10})"/>`).join('');
    return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 240 240" aria-hidden="true">
      <defs><linearGradient id="metal" x1="0" y1="1" x2="1" y2="0">
        <stop stop-color="${dark}"/><stop offset=".48" stop-color="${middle}"/><stop offset=".72" stop-color="${light}"/><stop offset="1" stop-color="${middle}"/>
      </linearGradient></defs>
      <g fill="url(#metal)" stroke="${dark}" stroke-width="1.5" stroke-linejoin="round">
        <g id="wreath-half">
          <path d="M97 201 C58 180 40 146 48 111 C51 94 59 80 70 69" fill="none" stroke="url(#metal)" stroke-width="5"/>
          ${leaves}
        </g>
        <use href="#wreath-half" transform="translate(240 0) scale(-1 1)"/>
        <path d="M67 77 54 41 84 55 120 19 156 55 186 41 173 77 Z"/>
        <path d="M67 77 H173 V85 H67 Z"/>
        <circle cx="54" cy="40" r="5"/><circle cx="120" cy="18" r="5"/><circle cx="186" cy="40" r="5"/>
        <text x="120" y="174" text-anchor="middle" font-family="Arial,DejaVu Sans,sans-serif"
          font-size="111" font-weight="900" stroke="${dark}" stroke-width="2.5" paint-order="stroke">${rank}</text>
        <g id="star"><path d="M0 -10 2.8 -3.4 10 -3.1 4.6 1.6 6.3 8.7 0 4.6 -6.3 8.7 -4.6 1.6 -10 -3.1 -2.8 -3.4 Z"/></g>
        <use href="#star" transform="translate(90 215) scale(.72)"/>
        <use href="#star" transform="translate(120 215) scale(.92)"/>
        <use href="#star" transform="translate(150 215) scale(.72)"/>
      </g>
    </svg>`;
  }

  function rankNode(rank) {
    if (rank > 3) {
      const text = document.createElement('span');
      text.className = 'plain-rank';
      text.textContent = rank;
      return text;
    }
    const image = document.createElement('img');
    image.className = `rank-art rank-${rank}`;
    image.alt = `Rank ${rank}`;
    image.src = `data:image/svg+xml,${encodeURIComponent(medalSvg(rank))}`;
    return image;
  }

  function addCell(row, value, className, { isRank = false } = {}) {
    const cell = document.createElement('div');
    cell.className = `cell${className ? ` ${className}` : ''}`;
    if (isRank) cell.append(rankNode(value));
    else cell.textContent = value;
    row.append(cell);
  }

  function skeleton() {
    const fragment = document.createDocumentFragment();
    sizeRows(4);
    for (let rank = 1; rank <= 4; rank += 1) {
      const row = document.createElement('div');
      row.className = 'row loading';
      row.setAttribute('role', 'row');
      addCell(row, rank, 'rank', { isRank: true });
      addCell(row, '—', 'team');
      addCell(row, '—', 'flagpoints');
      addCell(row, '—', 'scores');
      addCell(row, '—', 'sla');
      addCell(row, '—', 'attack');
      addCell(row, '—', 'defense');
      fragment.append(row);
    }
    rowsNode.replaceChildren(fragment);
  }

  function slaPercent(score, game) {
    const sla = number(score.sla);
    const slaTicks = number(game.sla_ticks || game.ticks_per_round);
    if (slaTicks > 0) return Math.max(0, (sla / (slaTicks * 0.1)) * 100);
    return Math.max(0, sla <= 1 ? sla * 100 : sla);
  }

  function standings(state) {
    const scores = Array.isArray(state.scores) ? state.scores : [];
    const activeTeams = Array.isArray(state.teams) && state.teams.length
      ? state.teams.slice(0, maxTeams)
      : scores.map(score => ({ id: score.team_id, name: score.name, registered_name: score.registered_name }));
    const byId = new Map(scores.map(score => [String(score.team_id), score]));
    const byName = new Map();
    for (const score of scores) {
      byName.set(normalize(score.name), score);
      if (score.registered_name) byName.set(normalize(score.registered_name), score);
    }
    return activeTeams.map(team => {
      const score = byId.get(String(team.id)) || byName.get(normalize(team.name)) || {};
      return {
        rank: 0,
        team: team.registered_name || team.display_name || score.registered_name || team.name || score.name || '—',
        flagpoints: score.flag_points ?? score.total_raw ?? 0,
        total: score.total ?? 0,
        sla: slaPercent(score, state.game || {}),
        attack: score.attack ?? 0,
        defense: score.defense ?? 0,
      };
    }).sort((a, b) => number(b.total) - number(a.total)
      || number(b.flagpoints) - number(a.flagpoints)
      || String(a.team).localeCompare(String(b.team), undefined, { numeric: true }))
      .map((team, index) => ({ ...team, rank: index + 1 }));
  }

  function render(state) {
    if (!state || !state.ok) return;
    const game = state.game || {};
    const teams = standings(state);
    sizeRows(teams.length);
    roundNode.textContent = String(number(game.round) || '—').padStart(2, '0');
    const tick = game.tick == null ? '—' : String(game.tick);
    tickNode.textContent = game.ticks_per_round ? `${tick} / ${game.ticks_per_round}` : tick;

    const fragment = document.createDocumentFragment();
    for (const team of teams) {
      const row = document.createElement('div');
      row.className = `row${team.rank === 1 ? ' leader' : ''}`;
      row.setAttribute('role', 'row');
      addCell(row, team.rank, 'rank', { isRank: true });
      addCell(row, team.team, 'team');
      addCell(row, format(team.flagpoints), 'flagpoints');
      addCell(row, format(team.total), 'scores');
      addCell(row, formatPercent(team.sla), 'sla');
      addCell(row, format(team.attack), `attack${number(team.attack) < 0 ? ' negative' : ''}`);
      addCell(row, format(team.defense), `defense${number(team.defense) < 0 ? ' negative' : ''}`);
      fragment.append(row);
    }
    rowsNode.replaceChildren(fragment);
    if (!teams.length) skeleton();
  }

  function poll() {
    clearTimeout(pollTimer);
    fetch('/scoreboard/state', {
      cache: 'no-store',
      headers: etag ? { 'If-None-Match': etag } : {},
      signal: AbortSignal.timeout(8000),
    }).then(async response => {
      if (response.status === 304) return;
      if (!response.ok) throw new Error(`scoreboard HTTP ${response.status}`);
      etag = response.headers.get('ETag');
      render(await response.json());
      failures = 0;
    }).catch(() => { failures = Math.min(failures + 1, 5); })
      .finally(() => { pollTimer = setTimeout(poll, Math.min(1000 * (2 ** failures), 8000)); });
  }

  function connect() {
    if (!window.EventSource) return poll();
    source = new EventSource('/scoreboard/stream');
    source.addEventListener('state', event => {
      try { render(JSON.parse(event.data)); failures = 0; }
      catch (_) { /* ignore a malformed event and keep the last visible scores */ }
    });
    source.onopen = () => { failures = 0; };
    source.onerror = () => {
      failures += 1;
      if (failures >= 3 || source.readyState === EventSource.CLOSED) {
        source.close();
        poll();
      }
    };
  }

  skeleton();
  let resizeFrame = 0;
  window.addEventListener('resize', () => {
    cancelAnimationFrame(resizeFrame);
    resizeFrame = requestAnimationFrame(() => sizeRows(rowsNode.querySelectorAll('.row').length));
  }, { passive: true });
  connect();
})();
