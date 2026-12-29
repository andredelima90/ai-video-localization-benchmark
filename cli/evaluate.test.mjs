import assert from 'node:assert/strict';
import { mkdtemp, readFile, rm, stat, writeFile } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import test from 'node:test';
import { evaluateReviews, parseReviews, runCli } from './evaluate.mjs';

const fixture = new URL('./sample-reviews.jsonl', import.meta.url);
const sample = await readFile(fixture, 'utf8');
const record = () => JSON.parse(sample.split('\n')[0]);
const jsonl = (...reviews) => reviews.map(review => JSON.stringify(review)).join('\n');
const evaluate = (...reviews) => evaluateReviews(parseReviews(jsonl(...reviews)));
const silent = { write() {} };

test('realigns swapped A/B slots, breaks down results, and flags disagreement on shared pairs', () => {
  const report = evaluateReviews(parseReviews(sample));
  assert.equal(report.data, 'synthetic');
  assert.equal(report.overall.submissions, 8);
  assert.equal(report.overall.uniquePairs, 5);
  assert.equal(report.byScene['two-speakers'].submissions, 3);
  assert.equal(report.byLanguageGroup.L01.submissions, 4);
  assert.deepEqual(report.overall.preference, {
    win: { count: 4, rate: 0.5 }, tie: { count: 2, rate: 0.25 }, loss: { count: 2, rate: 0.25 },
  });
  assert.deepEqual(report.byScene['two-speakers'].byCriterion.lipSync,
    { n: 3, modular: 4, endToEnd: 3, delta: 1 });
  const { sharedItems, comparisons, matches, preferenceRate, flags } = report.overall.agreement;
  assert.deepEqual([sharedItems, comparisons, matches, preferenceRate], [2, 4, 2, 0.5]);
  assert.deepEqual(report.byScene['single-presenter'].agreement.preferenceRate, null);
  assert.ok(flags.some(flag => flag.pairId === 'pair-a' && flag.criterion === 'lipSync' && flag.deltaRange === 4));
});

test('rejects malformed lines and a file with no submissions', () => {
  assert.throws(() => parseReviews(jsonl(record()) + '\r\n\r\n{"scores":'), /Line 3: invalid JSON/);
  assert.throws(() => parseReviews('  \n '), /no reviews/);
});

const invalidCases = [
  ['missing required field', r => { delete r.preference; }, /missing preference/],
  ['unknown field', r => { r.extra = true; }, /unexpected fields/],
  ['scene', r => { r.scene = 'other'; }, /allowed scene/],
  ['language group', r => { r.languageGroup = 'L15'; }, /L01–L14/],
  ['synthetic identifiers', r => { r.reviewerId = 'Rater A'; }, /lowercase synthetic identifier/],
  ['fractional score', r => { r.scores.A.translation = 3.5; }, /integer from 1 to 5/],
  ['out-of-range score', r => { r.scores.B.lipSync = 6; }, /integer from 1 to 5/],
  ['missing variant criterion', r => { delete r.scores.A.lipSync; }, /missing lipSync/],
  ['invalid order', r => { r.order = ['modular','modular']; }, /each workflow exactly once/],
  ['invalid preference', r => { r.preference = 'modular'; }, /A, B or tie/],
];
for (const [label, mutate, message] of invalidCases) {
  test(`rejects ${label}`, () => {
    const review = record();
    mutate(review);
    assert.throws(() => parseReviews(jsonl(review)), error =>
      error.message.startsWith('Line 1:') && message.test(error.message));
  });
}

test('rejects duplicate reviewer pairs and inconsistent pair metadata', () => {
  assert.throws(() => parseReviews(jsonl(record(), record())), /Line 2: duplicate pairId/);
  const second = { ...record(), reviewerId: 'rater-other', languageGroup: 'L02' };
  assert.throws(() => parseReviews(jsonl(record(), second)), /Line 2: pairId must keep/);
});

test('narration omits lip sync and contributes equally to overall scores', () => {
  const narration = {
    ...record(), scene: 'narration', pairId: 'pair-z',
    scores: { A: { translation: 1, intonation: 1, voiceFit: 1 }, B: { translation: 5, intonation: 5, voiceFit: 5 } },
  };
  const report = evaluate(record(), narration);
  assert.equal(report.overall.pairedScores.n, 2);
  assert.equal(report.overall.pairedScores.modular, 2.625);
  assert.equal(report.overall.byCriterion.lipSync.n, 1);
  assert.deepEqual(report.byScene.narration.byCriterion.lipSync,
    { n: 0, modular: null, endToEnd: null, delta: null });
  narration.scores.A.lipSync = null;
  assert.throws(() => parseReviews(jsonl(narration)), /lipSync must be omitted/);
});

test('explicit ties are counted independently of numeric score differences', () => {
  const review = { ...record(), preference: 'tie' };
  const report = evaluate(review);
  assert.ok(report.overall.pairedScores.delta > 0);
  assert.deepEqual(report.overall.preference.tie, { count: 1, rate: 1 });
  assert.equal(report.overall.agreement.preferenceRate, null);
});

test('CLI prints report formats and writes both outputs to a new directory', async t => {
  const directory = await mkdtemp(join(tmpdir(), 'dubbing-cli-'));
  t.after(() => rm(directory, { recursive: true, force: true }));
  const input = join(directory, 'sample.jsonl');
  await writeFile(input, sample);
  const destination = join(directory, 'reports');
  const chunks = [];
  const output = { write: chunk => chunks.push(chunk) };
  await runCli([input, '--format', 'json'], output);
  assert.equal(JSON.parse(chunks.join('')).overall.submissions, 8);
  chunks.length = 0;
  await runCli([input], output);
  assert.match(chunks.join(''), /# Synthetic blind review report/);
  await runCli([input, '--out', destination], silent);
  assert.equal(JSON.parse(await readFile(join(destination, 'report.json'), 'utf8')).overall.submissions, 8);
  assert.match(await readFile(join(destination, 'summary.md'), 'utf8'), /50\.0% exact preference agreement/);
  await assert.rejects(runCli([input, '--out', destination], silent), /Cannot write both reports/);
  const malformed = join(directory, 'invalid.jsonl');
  await writeFile(malformed, '{}\n');
  const unused = join(directory, 'invalid-output');
  await assert.rejects(runCli([malformed, '--out', unused], silent), /Line 1/);
  await assert.rejects(stat(unused), { code: 'ENOENT' });
});
