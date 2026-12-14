import assert from 'node:assert/strict';
import { access, writeFile } from 'node:fs/promises';
import { join } from 'node:path';
import { expect } from '@playwright/test';
import {
  fixtureRoot, installLocalPicker, launchBrowser, selectWindow, OUTPUT, HTML, PAGE_URL, TIMEOUT, NETWORK_URL,
} from './vic3-browser-fixture.mjs';

const LANGUAGE = 'simp_chinese';

async function assertInspectSource(page, canvas) {
  await canvas.click({ timeout: TIMEOUT });
  const heading = page.getByRole('heading', { name: '\u5b9a\u4e49\u4f4d\u7f6e' });
  await expect(heading).toBeVisible({ timeout: 5_000 });
  await expect(heading.locator('xpath=following-sibling::code[1]')).toHaveText(/\.gui:\d+$/, { timeout: 5_000 });
  await page.getByRole('button', { name: '\u8bd5\u8bfb', exact: true }).click();
}

async function verifyScenario(page, { picker, window, event, reading, width, height, minimumHeight, output }) {
  await page.getByTestId(picker).click({ timeout: TIMEOUT });
  const mounted = page.getByText(picker === 'open-game' ? 'game' : 'AADG', { exact: true }).first();
  await expect(mounted.or(page.getByRole('alert')).first()).toBeVisible({ timeout: TIMEOUT });
  await expect(page.getByRole('alert')).toHaveCount(0);
  await selectWindow(page, window);
  await page.locator('select[data-testid="gui-language"]').selectOption(LANGUAGE, { timeout: TIMEOUT });
  await page.locator('select[data-testid="gui-event"]').selectOption(event, { timeout: TIMEOUT });
  const canvas = page.locator(`canvas[data-testid="gui-canvas"][data-window="${window}"][data-event="${event}"][data-language="${LANGUAGE}"]`);
  await expect(canvas).toBeVisible({ timeout: TIMEOUT });
  const readout = page.getByTestId('gui-reading');
  await expect(readout).toBeVisible({ timeout: TIMEOUT });
  await expect(readout).toContainText(reading, { timeout: TIMEOUT });

  const image = await canvas.evaluate(element => element.toDataURL('image/png'));
  assert(image.startsWith('data:image/png;base64,'), 'Could not export the preview canvas as PNG.');
  const png = Buffer.from(image.slice('data:image/png;base64,'.length), 'base64');
  assert(png.subarray(12, 16).toString() === 'IHDR', 'The exported preview is not a PNG.');
  const actualWidth = png.readUInt32BE(16);
  const actualHeight = png.readUInt32BE(20);
  assert.equal(actualWidth, width, `${window} canvas width`);
  if (height) assert.equal(actualHeight, height, `${window} canvas height`);
  else assert(actualHeight >= minimumHeight, `${window} canvas height ${actualHeight} is below ${minimumHeight}.`);

  await writeFile(join(OUTPUT, `${output}.png`), png);
  await page.screenshot({ fullPage: true, animations: 'disabled', path: join(OUTPUT, `${output}-ui.png`) });
  await assertInspectSource(page, canvas);
  await page.getByRole('button', { name: '查阅词条' }).click();
  const documentReader = page.getByTestId('document-reader');
  await documentReader.getByRole('searchbox').fill(event + '.');
  await expect(documentReader).toContainText(reading);
  await page.getByRole('button', { name: '返回窗口' }).click();
  await expect(canvas).toBeVisible();
  console.log(`${window} / ${event}: ${actualWidth} x ${actualHeight}, localized trial reading and widget source verified.`);
}

async function main() {
  await access(HTML).catch(() => { throw new Error('Build build/vic3-preview/Remis-Vic3.html before running the local smoke test.'); });
  const fixtures = new Map([
    ['game', await fixtureRoot('VIC3_GAME_DIR')],
    ['mod', await fixtureRoot('VIC3_MOD_DIR')],
  ]);
  const browser = await launchBrowser();
  try {
    const context = await browser.newContext({
      offline: true, serviceWorkers: 'block', locale: 'zh-CN', deviceScaleFactor: 1,
      viewport: { width: 1600, height: 1100 },
    });
    const unexpected = [];
    await context.route(NETWORK_URL, route => {
      unexpected.push('The preview attempted to access the network.');
      return route.abort('blockedbyclient');
    });
    await context.routeWebSocket(NETWORK_URL, socket => {
      unexpected.push('The preview attempted to open a network socket.');
      return socket.close();
    });
    const page = await context.newPage();
    page.on('pageerror', error => unexpected.push(error.message));
    page.on('console', message => {
      if (message.type() === 'error') unexpected.push(message.text());
    });

    await installLocalPicker(page, fixtures);
    await page.goto(PAGE_URL, { waitUntil: 'load', timeout: TIMEOUT });
    try {
      await verifyScenario(page, {
        picker: 'open-game', window: 'event_window_2char', event: 'character_events.3',
        reading: '\u51b3\u6597', width: 1190, minimumHeight: 721, output: 'vanilla',
      });
      await verifyScenario(page, {
        picker: 'open-mod', window: 'event_window_aadg_story', event: 'aadg_subjects_governor_events.1',
        reading: '\u5019\u9009\u8005', width: 1400, height: 1230, output: 'aadg',
      });
    } finally {
      for (const issue of new Set(unexpected)) console.error(`Browser error: ${issue}`);
    }
    assert.equal(unexpected.length, 0, 'The browser reported errors during the local smoke test.');
  } finally {
    await browser.close();
  }
}

await main();
