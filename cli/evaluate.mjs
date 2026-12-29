import { mkdir, readFile, writeFile } from 'node:fs/promises';
import { basename, join } from 'node:path';

const scenes = new Set([
  'single-presenter', 'two-speakers', 'three-characters', 'expressive-presenter', 'narration',
]);
const workflows = ['modular', 'end-to-end'];
const criteria = ['translation', 'intonation', 'voiceFit', 'lipSync'];
const outcomes = ['win', 'tie', 'loss'];
const idPattern = /^[a-z][a-z0-9-]{0,31}$/;
const groupPattern = /^L(?:0[1-9]|1[0-4])$/;
const varianceThreshold = 2;

function requireFields(value, fields, label) {
  if (!value || typeof value !== 'object' || Array.isArray(value)) {
    throw new Error(`${label} must be an object`);
  }
  for (const field of fields) {
    if (!Object.hasOwn(value, field)) throw new Error(`${label} is missing ${field}`);
  }
  if (Object.keys(value).length !== fields.length) throw new Error(`${label} has unexpected fields`);
}

function decodeReview(record) {
  requireFields(record, ['reviewerId', 'pairId', 'scene', 'languageGroup', 'order', 'scores', 'preference'], 'record');
  for (const field of ['reviewerId', 'pairId']) {
    if (typeof record[field] !== 'string' || !idPattern.test(record[field])) {
      throw new Error(`${field} must be a lowercase synthetic identifier (1–32 characters)`);
    }
  }
  if (!scenes.has(record.scene)) throw new Error('scene must be an allowed scene type');
  if (typeof record.languageGroup !== 'string' || !groupPattern.test(record.languageGroup)) {
    throw new Error('languageGroup must be L01–L14');
  }
  if (!Array.isArray(record.order) || record.order.length !== 2 ||
      !workflows.every(workflow => record.order.includes(workflow))) {
    throw new Error('order must list each workflow exactly once, in A/B order');
  }
  if (!['A', 'B', 'tie'].includes(record.preference)) throw new Error('preference must be A, B or tie');
  requireFields(record.scores, ['A', 'B'], 'scores');
  const applicable = record.scene === 'narration' ? criteria.slice(0, 3) : criteria;
  const ratings = {};
  for (const [index, slot] of ['A', 'B'].entries()) {
    const scores = record.scores[slot];
    if (record.scene === 'narration' && scores && Object.hasOwn(scores, 'lipSync')) {
      throw new Error(`scores.${slot}.lipSync must be omitted for narration`);
    }
    requireFields(scores, applicable, `scores.${slot}`);
    for (const criterion of applicable) {
      if (!Number.isInteger(scores[criterion]) || scores[criterion] < 1 || scores[criterion] > 5) {
        throw new Error(`scores.${slot}.${criterion} must be an integer from 1 to 5`);
      }
    }
    ratings[record.order[index]] = scores;
  }
  const slot = ['A', 'B'].indexOf(record.preference);
  return {
    reviewerId: record.reviewerId,
    pairId: record.pairId,
    scene: record.scene,
    languageGroup: record.languageGroup,
    ratings,
    outcome: slot === -1 ? 'tie' : record.order[slot] === 'modular' ? 'win' : 'loss',
  };
}

export function parseReviews(text) {
  const reviews = [];
  const pairs = new Map();
  for (const [index, line] of text.replace(/^\uFEFF/, '').split(/\r?\n/).entries()) {
    if (!line.trim()) continue;
    try {
      let record;
      try {
        record = JSON.parse(line);
      } catch {
        throw new Error('invalid JSON');
      }
      const review = decodeReview(record);
      const pair = pairs.get(review.pairId) ?? {
        scene: review.scene, languageGroup: review.languageGroup, reviewers: new Set(),
      };
      if (review.scene !== pair.scene || review.languageGroup !== pair.languageGroup) {
        throw new Error('pairId must keep the same scene and languageGroup across raters');
      }
      if (pair.reviewers.has(review.reviewerId)) throw new Error('duplicate pairId for reviewerId');
      pair.reviewers.add(review.reviewerId);
      pairs.set(review.pairId, pair);
      reviews.push(review);
    } catch (error) {
      throw new Error(`Line ${index + 1}: ${error.message}`);
    }
  }
  if (!reviews.length) throw new Error('input contains no reviews');
  return reviews;
}

function average(values) {
  return values.reduce((sum, value) => sum + value, 0) / values.length;
}

function round(value) {
  return Math.round(value * 1e4) / 1e4;
}

function scoreSummary(pairs) {
  if (!pairs.length) return { n: 0, modular: null, endToEnd: null, delta: null };
  const modular = average(pairs.map(([score]) => score));
  const endToEnd = average(pairs.map(([, score]) => score));
  return { n: pairs.length, modular: round(modular), endToEnd: round(endToEnd), delta: round(modular - endToEnd) };
}

function groupBy(records, field) {
  const groups = new Map();
  for (const record of records) {
    const key = record[field];
    if (!groups.has(key)) groups.set(key, []);
    groups.get(key).push(record);
  }
  return groups;
}

function agreementSummary(pairs) {
  let sharedItems = 0;
  let comparisons = 0;
  let matches = 0;
  const flags = [];
  for (const [pairId, reviews] of pairs) {
    if (reviews.length < 2) continue;
    sharedItems++;
    const votes = outcomes.map(outcome => reviews.filter(review => review.outcome === outcome).length);
    const chooseTwo = n => n * (n - 1) / 2;
    comparisons += chooseTwo(reviews.length);
    matches += votes.reduce((sum, votesForOutcome) => sum + chooseTwo(votesForOutcome), 0);
    for (const criterion of criteria) {
      const deltas = reviews
        .filter(review => Object.hasOwn(review.ratings.modular, criterion))
        .map(review => review.ratings.modular[criterion] - review.ratings['end-to-end'][criterion]);
      if (deltas.length < 2) continue;
      const range = Math.max(...deltas) - Math.min(...deltas);
      if (range >= varianceThreshold) flags.push({ pairId, criterion, raters: deltas.length, deltaRange: range });
    }
  }
  return {
    sharedItems, comparisons, matches,
    preferenceRate: comparisons ? round(matches / comparisons) : null,
    varianceThreshold,
    flags,
  };
}

function summarize(reviews) {
  const pairs = groupBy(reviews, 'pairId');
  const overall = reviews.map(review => workflows.map(workflow => average(Object.values(review.ratings[workflow]))));
  const byCriterion = Object.fromEntries(criteria.map(criterion => [
    criterion,
    scoreSummary(reviews.filter(review => Object.hasOwn(review.ratings.modular, criterion))
      .map(review => workflows.map(workflow => review.ratings[workflow][criterion]))),
  ]));
  const preference = Object.fromEntries(outcomes.map(outcome => {
    const count = reviews.filter(review => review.outcome === outcome).length;
    return [outcome, { count, rate: round(count / reviews.length) }];
  }));
  return {
    submissions: reviews.length,
    uniquePairs: pairs.size,
    pairedScores: scoreSummary(overall),
    byCriterion,
    preference,
    agreement: agreementSummary(pairs),
  };
}

export function evaluateReviews(reviews) {
  const breakdown = field => Object.fromEntries(
    [...groupBy(reviews, field)].sort(([a], [b]) => a.localeCompare(b, 'en'))
      .map(([value, group]) => [value, summarize(group)]),
  );
  return {
    schemaVersion: 1,
    data: 'synthetic',
    overall: summarize(reviews),
    byScene: breakdown('scene'),
    byLanguageGroup: breakdown('languageGroup'),
  };
}

function renderMarkdown(report) {
  const { submissions, uniquePairs, pairedScores, byCriterion, preference, agreement } = report.overall;
  const number = value => value === null ? 'N/A' : value.toFixed(2);
  const percent = value => value === null ? 'N/A' : `${(value * 100).toFixed(1)}%`;
  const recordRow = (label, scores) => `| ${label} | ${scores.n} | ${number(scores.modular)} | ${number(scores.endToEnd)} | ${number(scores.delta)} |`;
  const table = (label, rows) => [
    `| ${label} | n | Modular | End-to-end | Δ |`,
    '| --- | ---: | ---: | ---: | ---: |',
    ...rows,
  ].join('\n');
  const breakdown = groups => Object.entries(groups).map(([label, summary]) => recordRow(label, summary.pairedScores));
  return [
    '# Synthetic blind review report',
    '',
    `${submissions} submissions across ${uniquePairs} distinct pairs. Scores are on a 1–5 scale. Δ is Modular minus End-to-end.`,
    '',
    table('Criterion', [recordRow('Overall', pairedScores), ...criteria.map(key => recordRow(key, byCriterion[key]))]),
    '',
    `Modular preferences (win / tie / loss) · ${outcomes.map(key => `${preference[key].count} (${percent(preference[key].rate)})`).join(' / ')}.`,
    '',
    `Rater agreement · ${percent(agreement.preferenceRate)} exact preference agreement across ${agreement.comparisons} rater comparisons on ${agreement.sharedItems} shared pairs. ${agreement.flags.length} score spread flags (criterion delta range ≥ ${agreement.varianceThreshold}).`,
    '',
    table('Scene', breakdown(report.byScene)),
    '',
    table('Language group', breakdown(report.byLanguageGroup)),
    '',
  ].join('\n');
}

const usage = 'Usage: node cli/evaluate.mjs <reviews.jsonl> [--format json|markdown|both] [--out <new-directory>]';

export async function runCli(args, output = process.stdout) {
  if (args.length === 1 && args[0] === '--help') {
    output.write(usage + '\n');
    return;
  }
  const [input, ...options] = args;
  if (!input || input.startsWith('-')) throw new Error(usage);
  let destination;
  let format;
  for (let index = 0; index < options.length; index += 2) {
    const [option, value] = options.slice(index, index + 2);
    if (!value || value.startsWith('--')) throw new Error(usage);
    if (option === '--out' && destination === undefined) destination = value;
    else if (option === '--format' && format === undefined && ['json', 'markdown', 'both'].includes(value)) format = value;
    else throw new Error(usage);
  }
  if (destination && format && format !== 'both') throw new Error('--out always writes both report formats');
  let data;
  try {
    data = await readFile(input, 'utf8');
  } catch (error) {
    throw new Error(`Cannot read ${basename(input)} (${error.code})`);
  }
  const report = evaluateReviews(parseReviews(data));
  const json = JSON.stringify(report, null, 2) + '\n';
  const markdown = renderMarkdown(report);
  if (destination) {
    // Create a new output directory only after complete validation.
    try {
      await mkdir(destination);
      await writeFile(join(destination, 'report.json'), json, { flag: 'wx' });
      await writeFile(join(destination, 'summary.md'), markdown, { flag: 'wx' });
    } catch (error) {
      throw new Error(`Cannot write both reports (${error.code}). Use a new directory under an existing parent.`);
    }
  } else if (format === 'json') output.write(json);
  else if (format === 'markdown') output.write(markdown);
  else output.write(json + '\n' + markdown);
}

if (import.meta.main) {
  try {
    await runCli(process.argv.slice(2));
  } catch (error) {
    process.stderr.write(`Evaluation failed: ${error.message}\n`);
    process.exitCode = 1;
  }
}
