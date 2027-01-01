// node --test tests/card.test.mjs
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";

const file = new URL("../custom_components/resa_fotovoltaico/frontend/resa-fotovoltaico-card.js", import.meta.url);
const { ResaFotovoltaicoCard, changes, language, model, parts, ticks } = await import(`data:text/javascript;base64,${readFileSync(file).toString("base64")}`);

const month = (year, number, gse = 5) => ({ year, month: number, savings: 10, gse, total: 10 + (gse ?? 0), not_bought: 40, exported: 60, produced: 100, whole: true, estimated: false });
const year = (number, settled, gse = 60) => ({ ...month(number, 0, gse), settled });
const report = { months: [month(2024, 12), month(2025, 1), month(2025, 3)], years: [year(2024, true), year(2025, false)] };

test("the axis reaches the value with clean steps", () => {
  assert.deepEqual(ticks(74), [0, 20, 40, 60, 80]);
  assert.deepEqual(ticks(0.7), [0, 0.2, 0.4, 0.6, 0.8]);
  assert.deepEqual(ticks(0), [0, 1]);
  for (const top of [1, 3.3, 99, 101, 250, 12345]) assert.ok(ticks(top).at(-1) >= top);
});

test("a year always has twelve months, with those of the year before", () => {
  const { rows, sum, hasGse } = model(report, "months", 2025);
  assert.equal(rows.length, 12);
  assert.deepEqual(rows.map((r) => Boolean(r.none)), [false, true, false, ...Array(9).fill(true)]);
  assert.equal(rows[11].before.year, 2024);
  assert.ok(hasGse && sum.guessed && rows[0].guessed);
  assert.equal(model(report, "months", 2024).rows[11].guessed, false);
});

test("years", () => {
  const { rows } = model(report, "years");
  assert.deepEqual(rows.map((r) => [r.key, r.guessed, r.before?.year]), [[2024, false, undefined], [2025, true, undefined]]);
  assert.deepEqual(rows.map((r) => r.from), [12, 1]);
  const whole = { ...report, months: [month(2024, 1), ...report.months] };
  assert.equal(model(whole, "years").rows[1].before.year, 2024);
});

test("differences only between whole months that both years have", () => {
  const more = (m, kwh, total) => ({ ...m, produced: m.produced + kwh, total: m.total + total });
  const two = {
    months: [month(2024, 1), month(2024, 2, null), month(2024, 3), month(2024, 4), more(month(2025, 1), 20, -3), more(month(2025, 2), 5, 1), { ...more(month(2025, 3), 9, 9), whole: false }, month(2025, 5)],
    years: [year(2024, true), year(2025, false)],
  };
  const change = changes(two, 2025);
  assert.deepEqual(change.map(Boolean), [true, true, ...Array(10).fill(false)]);
  assert.deepEqual(change[0], { produced: 20, not_bought: 0, exported: 0, total: -3 });
  assert.equal(change[1].total, null); // one of the two has no GSE
  const { rows, sum } = model(two, "months", 2025);
  assert.equal(rows[0].change.produced, 20);
  assert.deepEqual([sum.change.produced, sum.change.total], [25, -3]);
  assert.deepEqual(model(two, "years").rows.map((r) => r.change?.produced), [undefined, 25]);
  assert.equal(model(report, "months", 2024).sum.change, undefined);
});

test("without a contract there is no GSE", () => {
  const only = { months: [month(2025, 1, null)], years: [year(2025, false, null)] };
  const { hasGse, rows } = model(only, "months", 2025);
  assert.equal(hasGse, false);
  assert.equal(rows[0].guessed, false);
  assert.deepEqual(parts(rows[0], "money"), [10, 0]);
  assert.deepEqual(parts(rows[0], "energy"), [40, 60]);
  assert.deepEqual(parts(rows[1], "money"), [0, 0]);
});

test("language and wrong settings", () => {
  assert.equal(language({ locale: { language: "it" } }), "it");
  assert.equal(language({ language: "de" }), "en");
  const card = new ResaFotovoltaicoCard();
  assert.throws(() => card.setConfig({ unit: "dollars" }), /unit/);
});
