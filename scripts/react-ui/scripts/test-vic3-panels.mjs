// Optional real-resource smoke test. Pass exact GUI instance or type names as arguments.
import assert from 'node:assert/strict';
import { mkdir, writeFile } from 'node:fs/promises';
import { basename, join } from 'node:path';
import { expect } from '@playwright/test';
import {
  fixtureRoot, installLocalPicker, launchBrowser, selectWindow, OUTPUT, PAGE_URL, TIMEOUT, NETWORK_URL,
} from './vic3-browser-fixture.mjs';

const names = process.argv.slice(2);
const flags = JSON.parse(process.env.VIC3_TEST_FLAGS || '{}');
const expected = JSON.parse(process.env.VIC3_EXPECT_TEXT || '{}');
const testMetrics = process.env.VIC3_TEST_METRICS === 'all';
const language = process.env.VIC3_LANGUAGE || 'english';
const dir = process.env.VIC3_REPORT_NAME || 'panels';
assert(names.length && names.every(s => /^[\w-]+$/.test(s)), 'Pass one or more GUI names, e.g. magic_panel');
assert(/^[\w-]+$/.test(dir) && /^\w+$/.test(language));
const output = join(OUTPUT, dir);
await mkdir(output, { recursive: true });

async function verifyRankings(page, canvas, name) {
  const metric = page.getByTestId('ranking-metric');
  if (!testMetrics) return undefined;
  await expect(metric).toBeVisible();
  const choices = await metric.locator('option').evaluateAll(options => options.map(option => option.value));
  assert(choices.length > 1 && choices.length <= 100 && choices.every(id => /^[\w-]+$/.test(id)));
  const reading = page.getByTestId('gui-reading');
  const enabled = reading.getByLabel('用例值试读', { exact: true });
  const badge = page.getByText(/示例数据 · \d+ 个国家/);
  await expect(badge).toBeVisible();
  const count = await reading.locator('small').count();
  await enabled.uncheck();
  await expect(badge).not.toBeVisible();
  const rows = count - await reading.locator('small').count();
  assert(rows > 0 && rows <= 20);
  await enabled.check();
  const titles = [];
  for (const id of choices) {
    if (await metric.inputValue() !== id) {
      const previous = await canvas.elementHandle();
      await metric.selectOption(id);
      await previous.waitForElementState('hidden', { timeout: 5000 });
    }
    await expect(metric).toHaveValue(id, { timeout: TIMEOUT });
    await expect(canvas).toBeVisible();
    await expect(badge).toBeVisible();
    await expect(reading.locator('small')).toHaveCount(count);
    await expect(reading.locator('[data-unknown=true]')).toHaveCount(0);
    const first = reading.locator('small').first().locator('..');
    const title = await first.innerText();
    titles.push(title);
    if (['03', '06'].includes(id)) {
      await page.screenshot({ animations: 'disabled', path: join(output, name + '-' + id + '.png') });
    }
  }
  assert.equal(new Set(titles).size, choices.length);
  return { rows, choices: choices.length, distinctTitles: new Set(titles).size };
}

async function renderPanel(page, name) {
  await selectWindow(page, name);
  const canvas = page.locator('canvas[data-window="' + name + '"][data-language="' + language + '"]');
  await expect(canvas.or(page.getByRole('alert')).first()).toBeVisible({ timeout: 30000 });
  if (!await canvas.count()) throw new Error(await page.getByRole('alert').innerText());
  if (Object.hasOwn(flags, name)) {
    const settings = page.getByTestId('gui-reading').locator('details').filter({ hasText: '预览界面条件' });
    await settings.locator('summary').click();
    for (const [key, value] of Object.entries(flags[name])) {
      const control = settings.getByLabel(key, { exact: true });
      if (typeof value === 'boolean') await control.setChecked(value);
      else await control.selectOption('=' + value);
    }
    const previous = await canvas.elementHandle();
    await settings.getByRole('button', { name: '应用条件' }).click();
    await previous.waitForElementState('hidden', { timeout: 5000 });
    await expect(canvas).toBeVisible({ timeout: TIMEOUT });
    await expect(settings.locator('summary')).toContainText('· ' + Object.keys(flags[name]).length + ' /');
  }
  const stats = await canvas.evaluate(element => {
    const { width, height } = element;
    const sample = document.createElement('canvas');
    sample.width = 96;
    sample.height = 96;
    const ctx = sample.getContext('2d');
    ctx.drawImage(element, 0, 0, 96, 96);
    const pixels = ctx.getImageData(0, 0, 96, 96).data;
    let opaque = 0;
    const colors = new Set();
    for (let i = 0; i < pixels.length; i += 4) {
      if (pixels[i + 3] < 10) continue;
      opaque++;
      colors.add((pixels[i] << 16) | (pixels[i + 1] << 8) | pixels[i + 2]);
    }
    return { width, height, opaque, colors: colors.size };
  });
  const reading = page.getByTestId('gui-reading');
  if (Object.hasOwn(expected, name)) {
    for (const text of expected[name]) await expect(reading).toContainText(text);
  }
  const labels = await reading.locator('small').count();
  const unknown = await reading.locator('[data-unknown=true]').count();
  const status = await page.getByRole('status').allTextContents();
  await page.screenshot({ animations: 'disabled', path: join(output, name + '.png') });
  const ranking = await verifyRankings(page, canvas, name);
  await page.getByRole('button', { name: /^诊断/ }).click();
  const issues = await page.locator('aside small:visible').allTextContents();
  const diagnostics = {};
  for (const key of issues) diagnostics[key] = (diagnostics[key] || 0) + 1;
  await page.getByRole('button', { name: '试读', exact: true }).click();
  return { name, flags: flags[name], verified: expected[name], ...stats, labels, unknown, diagnostics, status, ranking };
}

const mod = await fixtureRoot('VIC3_MOD_DIR');
const fixtures = new Map([['game', await fixtureRoot('VIC3_GAME_DIR')], ['mod', mod]]);
if (process.env.VIC3_TRANSLATION_DIR) fixtures.set('translation', await fixtureRoot('VIC3_TRANSLATION_DIR'));
const browser = await launchBrowser();
try {
  const page = await browser.newPage({
    offline: true, serviceWorkers: 'block', locale: 'zh-CN',
    viewport: { width: 1650, height: 1100 }, deviceScaleFactor: 1,
  });
  page.setDefaultTimeout(10000);
  const errors = [];
  await page.route(NETWORK_URL, route => { errors.push('Unexpected network request'); return route.abort(); });
  await page.routeWebSocket(NETWORK_URL, socket => { errors.push('Unexpected web socket'); return socket.close(); });
  page.on('pageerror', err => errors.push(err.message));
  page.on('console', entry => { if (entry.type() === 'error') errors.push(entry.text().slice(0, 240)); });
  const modLabel = process.env.VIC3_MOD_LABEL || basename(mod);
  await installLocalPicker(page, fixtures, modLabel);
  await page.goto(PAGE_URL, { waitUntil: 'load', timeout: TIMEOUT });
  const labels = { game: 'game', mod: modLabel, translation: '译文 · Translation' };
  for (const id of fixtures.keys()) {
    await page.getByTestId('open-' + id).click({ timeout: TIMEOUT });
    const mounted = page.getByText(labels[id], { exact: true }).first();
    await expect(mounted.or(page.getByRole('alert')).first()).toBeVisible({ timeout: TIMEOUT });
    const messages = await page.getByRole('alert').allTextContents();
    assert.deepEqual(messages, [], 'Mount ' + id + ' failed. ' + messages.join(' '));
    await expect(mounted).toBeVisible({ timeout: TIMEOUT });
  }
  await page.getByTestId('gui-language').selectOption(language);
  const results = [];
  for (const name of names) {
    try {
      const result = await renderPanel(page, name);
      results.push(result);
      if (!result.opaque) errors.push(name + ' is blank');
      console.log(name, result.width, result.height, result.opaque, result.colors, result.labels, result.unknown);
    } catch (err) {
      console.log('selection', await page.getByTestId('gui-root').inputValue(),
        await page.getByTestId('gui-language').inputValue(), await page.getByTestId('gui-canvas').count());
      errors.push(name + ' ' + err.message.slice(0, 240));
    }
  }
  await writeFile(join(output, 'report.json'), JSON.stringify({ language, results, errors }, null, 2), 'utf8');
  assert.deepEqual(errors, []);
} finally {
  await browser.close();
}
