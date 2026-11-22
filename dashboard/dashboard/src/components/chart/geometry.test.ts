import { test } from 'node:test';
import assert from 'node:assert/strict';
import { barGeometry, sharedScale, trendGeometry, waterfallGeometry, weekLabel } from './geometry.ts';

const box = { width: 120, height: 100, left: 10, right: 10, top: 10, bottom: 10 };
const scale = { min: 0, max: 100 };

test('shared scale spans every value of every card and skips gaps', () => {
  assert.deepEqual(sharedScale([[5, null, 40], [100, 2]]), { min: 2, max: 100 });
});

test('a week label is the W number, or the text as sent', () => {
  assert.equal(weekLabel('2026-W46'), 'W46');
  assert.equal(weekLabel('Tuần 46'), 'Tuần 46');
});

test('points spread over the plot width and a higher value sits higher on the page', () => {
  const g = trendGeometry({ actual: [0, 50, 100], baseline: null, expected: [], scale, box });
  assert.deepEqual(g.xs, [10, 60, 110]);
  assert.deepEqual(g.actual, [[[10, 90], [60, 50], [110, 10]]]);
});

test('a missing week breaks the line instead of being drawn as a value', () => {
  const g = trendGeometry({ actual: [10, null, 30, 40], baseline: [10, 10, null, 10], expected: [], scale, box });
  assert.equal(g.actual.length, 2);
  assert.equal(g.actual[0].length, 1);
  assert.equal(g.actual[1].length, 2);
  assert.equal(g.baseline.length, 2);
});

test('the circle sits on the last week that has a reading', () => {
  const g = trendGeometry({ actual: [10, 20, 30, null], baseline: null, expected: [], scale, box });
  assert.ok(g.reading);
  assert.deepEqual([g.reading.index, g.reading.cx, g.reading.cy], [2, g.xs[2], 10 + (100 - 30) * 0.8]);
});

test('the band runs from the lowest to the highest expected value, darker where baselines agree', () => {
  const g = trendGeometry({
    actual: [50, 50, 50],
    baseline: null,
    expected: [{ value: 20, agrees: false }, { value: 60, agrees: true }, { value: 80, agrees: true }],
    scale,
    box,
  });
  assert.ok(g.band);
  assert.equal(g.band.top, 10 + (100 - 80) * 0.8);
  assert.equal(g.band.bottom, 10 + (100 - 20) * 0.8);
  assert.ok(g.agreeBand);
  assert.equal(g.agreeBand.top, g.band.top);
  assert.equal(g.agreeBand.bottom, 10 + (100 - 60) * 0.8);
});

test('no band when the data gives no expected value, and no dark part when none agree', () => {
  assert.equal(trendGeometry({ actual: [1, 2], baseline: null, expected: [], scale, box }).band, null);
  const g = trendGeometry({ actual: [1, 2], baseline: null, expected: [{ value: 5, agrees: false }], scale, box });
  assert.ok(g.band);
  assert.equal(g.agreeBand, null);
});

test('the band is drawn only at the alert week', () => {
  const g = trendGeometry({ actual: [1, 2, 3], baseline: null, expected: [{ value: 5, agrees: true }], scale, box });
  assert.ok(g.band);
  assert.ok(g.band.x + g.band.width <= box.width);
  assert.ok(g.band.x > g.xs[1]);
});

test('the deviation label sits on the side away from the line that leads into the circle', () => {
  const fell = trendGeometry({ actual: [90, 40], baseline: null, expected: [], scale, box });
  assert.ok(fell.reading);
  assert.ok(fell.reading.labelY > fell.reading.cy);
  const rose = trendGeometry({ actual: [20, 60], baseline: null, expected: [], scale, box });
  assert.ok(rose.reading);
  assert.ok(rose.reading.labelY < rose.reading.cy);
});

test('the deviation label stays inside the plot', () => {
  const g = trendGeometry({ actual: [90, 0], baseline: null, expected: [], scale, box });
  assert.ok(g.reading);
  assert.ok(g.reading.labelY <= box.height - box.bottom);
});

// The Hanoi alert of the demo: the last weeks sit near the bottom and the week before the last peaks.
test('the deviation label does not sit on the line, also when the line runs near the bottom of the plot', () => {
  const m = 1e6;
  const real = { width: 320, height: 150, left: 8, right: 16, top: 14, bottom: 24 };
  const g = trendGeometry({
    actual: [3189, 3301, 3255, 3410, 3365, 3432, 1605, 1715, 1675, 1984, 1627, 1651].map((v) => v * m),
    baseline: null,
    expected: [],
    scale: { min: 1503 * m, max: 4850 * m },
    box: real,
  });
  assert.ok(g.reading);
  const { labelX, labelY } = g.reading;
  const [x0, x1, y0, y1] = [labelX, labelX + 52, labelY - 11, labelY + 2];
  for (const run of g.actual) {
    for (let i = 1; i < run.length; i++) {
      const [[ax, ay], [bx, by]] = [run[i - 1], run[i]];
      for (let s = 0; s <= 50; s++) {
        const x = ax + ((bx - ax) * s) / 50;
        const y = ay + ((by - ay) * s) / 50;
        assert.ok(!(x >= x0 && x <= x1 && y >= y0 && y <= y1), `line point ${x},${y} is inside the label box`);
      }
    }
  }
  assert.ok(y0 >= real.top && y1 <= real.height);
});

test('bars start at zero, and a negative value reaches below it', () => {
  assert.deepEqual(barGeometry([50, 100, null]), { zero: 0, bars: [{ from: 0, to: 0.5 }, { from: 0, to: 1 }, null] });
  const g = barGeometry([-50, 50]);
  assert.equal(g.zero, 0.5);
  assert.deepEqual(g.bars, [{ from: 0, to: 0.5 }, { from: 0.5, to: 1 }]);
});

test('a waterfall starts at the first total, steps carry on from where the last one ended, and the last total stands on zero', () => {
  const g = waterfallGeometry([100, null, null, 60], [null, -30, -10, null]);
  const near = (a: number, b: number) => assert.ok(Math.abs(a - b) < 1e-9, `${a} != ${b}`);
  assert.deepEqual(g.map((b) => b?.kind), ['total', 'delta', 'delta', 'total']);
  near(g[0]!.from, 0); near(g[0]!.to, 1);
  near(g[1]!.from, 0.7); near(g[1]!.to, 1);
  near(g[2]!.from, 0.6); near(g[2]!.to, 0.7);
  near(g[3]!.from, 0); near(g[3]!.to, 0.6);
  assert.deepEqual(g.map((b) => Math.round(b!.level * 10) / 10), [1, 0.7, 0.6, 0.6]);
});

test('a waterfall leaves a position with no value empty', () => {
  assert.deepEqual(waterfallGeometry([null, 5], [null, null]).map((b) => b?.kind ?? null), [null, 'total']);
});
