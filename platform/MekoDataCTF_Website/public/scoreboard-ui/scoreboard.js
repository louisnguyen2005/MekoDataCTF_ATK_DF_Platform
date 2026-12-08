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
    const rankSize = Math.max(26, Math.min(108, Math.floor(rowHeight * 0.9), Math.floor(108 - (visibleRows - 3) * 5.5)));
    const rowFont = Math.max(21, Math.min(49, Math.floor(rowHeight * 0.48), Math.floor(49 - (visibleRows - 3) * 3.15)));
    rowsNode.style.setProperty('--n', visibleRows);
    rowsNode.style.setProperty('--rank-px', `${rankSize}px`);
    rowsNode.style.setProperty('--row-font-px', `${rowFont}px`);
  }

  function rankNode(rank) {
    if (rank > 3) {
      const text = document.createElement('span');
      text.className = 'plain-rank';
      text.textContent = rank;
      return text;
    }
    const image = document.createElement('span');
    image.className = `rank-art rank-${rank}`;
    image.setAttribute('role', 'img');
    image.setAttribute('aria-label', `Rank ${rank}`);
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
    }).sort((a, b) => number(b.total) - number(a.total) || String(a.team).localeCompare(String(b.team)))
      .reduce((ranked, team, index) => {
        const previous = ranked[ranked.length - 1];
        const rank = previous && number(team.total) === number(previous.total) ? previous.rank : index + 1;
        ranked.push({ ...team, rank });
        return ranked;
      }, []);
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
