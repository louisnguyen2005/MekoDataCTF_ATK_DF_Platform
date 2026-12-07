const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

test('ForcAD capture fires a ship and a complete SLA tick fires the boss exactly once', () => {
  class Element {
    constructor() { this.listeners = new Map(); this.children = []; this.textContent = ''; }
    addEventListener(name, fn) { this.listeners.set(name, fn); }
    dispatchEvent(event) { this.listeners.get(event.type)?.(event); }
    replaceChildren(...items) { this.children = items; }
    append(...items) { this.children.push(...items); }
  }
  const root = new Element();
  const elements = new Map();
  const published = [];
  const document = {
    hidden: false,
    querySelector(selector) {
      if (selector === '[data-arena]') return root;
      if (selector === '#world-submit') return null;
      if (!elements.has(selector)) elements.set(selector, new Element());
      return elements.get(selector);
    },
    createElement: () => new Element(),
    addEventListener() {},
    dispatchEvent(event) { if (event.type === 'crypto-range:state') published.push(event.detail); },
  };
  const window = { createShipHealth: () => () => ({}), cryptoArena: { mode: '3d' } };
  const context = { window, document, clearTimeout, setTimeout,
    CustomEvent: class { constructor(type, options) { this.type = type; this.detail = options.detail; } } };
  for (const filename of ['checker-batches.js', 'scoreboard-ui.js']) {
    vm.runInNewContext(fs.readFileSync(path.join(__dirname, '../public/js', filename), 'utf8'), context);
  }
  const teams = Array.from({ length: 4 }, (_, i) => ({ id: i + 1, name: `team${i + 1}` }));
  const base = { game: { phase: 'running', round: 1, tick: 1, ticks_per_round: 10 }, teams,
    scores: teams.map(team => ({ name: team.name, total: 2400 })), captures: [], checks: [], services: [] };
  root.dispatchEvent({ type: 'arena-state', detail: base });
  assert.equal(published.at(-1).captures.length, 0);
  const capture = { capture_flag_id: 17, attacker: 'team1', victim: 'team2', service: 'backup', tick: 1,
    submit_time: '2026-12-03T00:00:00Z' };
  const checks = teams.map((team, index) => ({ team: team.name, tick: 1,
    status: index === 3 ? 104 : 101, points: index === 3 ? 0 : 1 }));
  root.dispatchEvent({ type: 'arena-state', detail: { ...base, captures: [capture], checks } });
  const signal = published.at(-1);
  assert.equal(signal.captures.length, 1);
  assert.equal(signal.captures[0].attacker_id, '1');
  assert.equal(signal.captures[0].victim_id, '2');
  assert.equal(signal.captures[0].task, 'backup');
  assert.equal(signal.checker.length, 4);
  assert.equal(signal.checker.filter(hit => hit.failed).length, 1);
  root.dispatchEvent({ type: 'arena-state', detail: { ...base, captures: [capture], checks } });
  assert.equal(published.at(-1).captures.length, 1);
  assert.equal(published.at(-1).checker.length, 4);
  assert.equal(published.at(-1).captures[0].id, signal.captures[0].id);
  assert.equal(published.at(-1).checker[0].id, signal.checker[0].id);
});
