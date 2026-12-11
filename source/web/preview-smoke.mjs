import { chromium } from '@playwright/test';
import { preview } from 'vite';
import assert from 'node:assert/strict';
const server = await preview({ preview: { host: '127.0.0.1', port: 4173, strictPort: true } });
let browser;
try {
  browser = await chromium.launch({ headless: true });
  const page = await browser.newPage({ viewport: { width: 1600, height: 1000 } });
  const errors = [];
  page.on('pageerror', e => errors.push(String(e)));
  const fixtureNames = ['Cannon', 'Knight', 'Bats', 'Minion Giant', 'Ice Wizard', 'Fireball', 'Skeletons', 'Barbarian Barrel'];
  const pictures = fixtureNames.map((name, i) => ({card: name, name, file: 'fixture/card.svg', cost: 3, variant: i === 1 ? 'hero' : (i === 0 || i === 2 ? 'evo' : 'base'), exact: true, verified: true}));
  await page.route('**/files/fixture/card.svg', route => route.fulfill({ contentType: 'image/svg+xml', body: '<svg xmlns="http://www.w3.org/2000/svg" width="100" height="120"><rect width="100" height="120" fill="#33467a"/></svg>' }));
  await page.route('**/bridge', async route => {
    const req = route.request().postDataJSON();
    const data = req.name === 'info' ? { version: 'preview', root: '' } :
      req.name === 'deck_pictures' ? { pictures, average_elixir: 3, copy_url: null } :
      req.name === 'best_decks' ? { decks: [] } :
      req.name === 'models' ? { models: [], ready: 0, provider: 'offline fixture' } :
      req.name === 'history' ? { rows: [], totals: { sessions: 1, with_result: 4, wins: 3, losses: 1, draws: 0, win_rate: 0.75, crowns_for: 0, crowns_against: 0, plays: 0 } } : null;
    await route.fulfill({ json: data === null ? { error: 'needs the app', app: false } : { data, app: false } });
  });
  // Training and simulation now share one CRForge workspace; old URLs land there.
  for (const [hash, heading] of [
    ['models', 'AI Models'],
    ['firstlight', 'CRForge Simulator'],
    ['crforge', 'CRForge Simulator'],
    ['training', 'CRForge Simulator'],
    ['simulation', 'CRForge Simulator'],
  ]) {
    await page.goto('http://127.0.0.1:4173/#/' + hash);
    await page.getByRole('heading', { name: heading, exact: true }).waitFor();
    if (hash === 'models') {
      await page.getByText('RoyaleMind integration status', { exact: true }).waitFor();
      assert.equal(await page.getByRole('button', { name: 'FirstLight', exact: true }).count(), 0);
      assert.equal(await page.getByRole('button', { name: 'CRForge', exact: true }).count(), 0);
    }
  }
  await page.evaluate(names => localStorage.setItem('crownlab-active-deck', JSON.stringify({name:'Visual fixture',cards:names,playable:false})), fixtureNames);
  await page.goto('http://127.0.0.1:4173/#/play');
  const deck = page.locator('.crown-deck-grid');
  await deck.waitFor();
  await deck.locator('.crown-play-slot img').last().waitFor();
  const columns = () => deck.evaluate(el => getComputedStyle(el).gridTemplateColumns.split(' ').length);
  assert.equal(await columns(), 8);
  assert.equal(await deck.locator('[data-form="evo"]').count(), 2);
  assert.equal(await deck.locator('[data-form="hero"]').count(), 1);
  assert.equal(await deck.locator('[data-form="base"]').count(), 5);
  await page.setViewportSize({width: 850, height: 900});
  assert.equal(await columns(), 4);
  await page.setViewportSize({width: 1600, height: 1000});
  await page.goto('http://127.0.0.1:4173/#/settings');
  await page.getByRole('heading', { name: 'Settings', exact: true }).waitFor();
  const motion = page.getByRole('radiogroup', { name: 'Motion', exact: true });
  await motion.getByRole('radio', { name: 'Reduced', exact: true }).click();
  assert.equal(await page.locator('html').getAttribute('data-motion'), 'reduced');
  const notice = page.getByRole('switch', { name: 'Notice when a session ends', exact: true });
  const initialNotice = await notice.getAttribute('aria-checked');
  await notice.click();
  const changedNotice = await notice.getAttribute('aria-checked');
  assert.notEqual(changedNotice, initialNotice);
  assert.equal(await page.getByRole('switch', { name: 'Full screen', exact: true }).isDisabled(), true);
  await page.reload();
  await notice.waitFor();
  assert.equal(await notice.getAttribute('aria-checked'), changedNotice);
  assert.equal(await page.locator('html').getAttribute('data-motion'), 'reduced');
  await motion.getByRole('radio', { name: 'Full', exact: true }).click();
  await page.getByRole('button', { name: 'Measure UI frames', exact: true }).click();
  const sample = page.getByTestId('frame-sample');
  await sample.waitFor({ timeout: 10000 });
  assert.match(await sample.innerText(), /\d+\.\d+ fps/);
  console.log('Offline frame callback sample:', await sample.innerText());
  await page.getByRole('button', { name: 'Playing', exact: true }).click();
  assert.equal(await page.getByRole('button', { name: 'Playing', exact: true }).getAttribute('aria-pressed'), 'true');
  assert.equal(await page.locator('#settings-playing').getByText('Unavailable', { exact: true }).count(), 3);
  assert.equal(await page.locator('#settings-playing').getByRole('switch').count(), 0);
  await page.getByRole('button', { name: 'General', exact: true }).click();
  await page.getByRole('radiogroup', { name: 'Deck layout' }).getByRole('radio', { name: '1 row', exact: true }).click();
  await page.getByRole('radiogroup', { name: 'Time format' }).getByRole('radio', { name: '7:30 PM', exact: true }).click();
  assert.equal(await page.locator('html').getAttribute('data-deck-layout'), '1');
  await page.reload();
  await page.getByRole('radiogroup', { name: 'Deck layout' }).waitFor();
  assert.equal(await page.getByRole('radio', { name: '1 row', exact: true }).getAttribute('aria-checked'), 'true');
  assert.equal(await page.getByRole('radio', { name: '7:30 PM', exact: true }).getAttribute('aria-checked'), 'true');
  await page.getByRole('button', { name: 'Local results', exact: true }).click();
  await page.getByText('Your local results', { exact: true }).waitFor();
  assert.equal(await page.locator('#settings-leaderboard').getByText('3', { exact: true }).count(), 1);
  assert.equal(await page.getByRole('button', { name: 'Streamer Mode', exact: true }).count(), 0);
  assert.equal(await page.getByText('OBS overlay', { exact: true }).count(), 0);
  await page.getByRole('button', { name: 'Test notification', exact: true }).click();
  await page.getByText('Crownlab notification test', { exact: true }).waitFor();
  await page.getByRole('button', { name: 'Reset appearance', exact: true }).click();
  assert.equal(await page.locator('html').getAttribute('data-deck-layout'), '1');
  // Report actual browser navigation timings; these are not Windows desktop launch timings.
  const navigationSamples = [];
  for (let i = 0; i < 3; i++) {
    for (const [hash, heading] of [['models', 'AI Models'], ['settings', 'Settings']]) {
      const start = performance.now();
      await page.evaluate(hash => { window.location.hash = '/' + hash; }, hash);
      await page.getByRole('heading', { name: heading, exact: true }).waitFor();
      navigationSamples.push({ page: hash, elapsed_ms: Math.round(performance.now() - start) });
    }
  }
  console.log('Offline browser navigation timings:', JSON.stringify(navigationSamples));
  assert.deepEqual(errors, []);
  console.log('Offline navigation smoke test passed.');
} finally {
  if (browser) await browser.close();
  await new Promise(resolve => server.httpServer.close(resolve));
}
