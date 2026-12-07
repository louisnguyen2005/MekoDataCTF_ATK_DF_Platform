const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

function batchesForRoster(size) {
  const context = { window: {}, document: { hidden: false } };
  const source = fs.readFileSync(path.join(__dirname, '../public/js/checker-batches.js'), 'utf8');
  vm.runInNewContext(source, context);
  const roster = Array.from({ length: size }, (_, i) => ({ id: i + 1, name: `team${i + 1}` }));
  const game = { round: 1, tick: 1, ticks_per_round: 10 };
  return { collect: context.window.createCheckerBatches(), roster, game, context };
}

test('checker waits for the entire active roster, then emits one boss strike per team', () => {
  for (const size of [4, 10]) {
    const { collect, roster, game } = batchesForRoster(size);
    assert.equal(collect([], roster, game).length, 0);
    const checks = roster.map((team, i) => ({
      tick: 1, team: team.name, status: i === size - 1 ? 104 : 101,
      points: i === size - 1 ? 0 : 1,
    }));
    assert.equal(collect(checks.slice(0, -1), roster, game).length, 0);
    const emitted = collect(checks, roster, game);
    assert.equal(emitted.length, 1);
    assert.equal(emitted[0].length, size);
    assert.equal(emitted[0].filter(hit => hit.failed).length, 1);
    assert.equal(emitted[0].find(hit => hit.failed).delta, 0);
    assert.equal(emitted[0].filter(hit => !hit.failed).every(hit => hit.delta === 0.1), true);
    assert.equal(collect(checks, roster, game).length, 0);
  }
});

test('historical and hidden-tab checker results are not replayed on the arena', () => {
  const { collect, roster, game, context } = batchesForRoster(4);
  const checks = roster.map(team => ({ tick: 1, team: team.name, status: 101, points: 1 }));
  assert.equal(collect(checks, roster, game).length, 0);
  context.document.hidden = true;
  const next = roster.map(team => ({ tick: 2, team: team.name, status: 104, points: 0 }));
  assert.equal(collect([...checks, ...next], roster, { ...game, tick: 2 }).length, 0);
  context.document.hidden = false;
  assert.equal(collect([...checks, ...next], roster, { ...game, tick: 2 }).length, 0);
});
