import { chromium } from '@playwright/test';
import { preview } from 'vite';
import assert from 'node:assert/strict';
const server = await preview({ preview: { host: '127.0.0.1', port: 4173, strictPort: true } });
let browser;
try {
  browser = await chromium.launch({ headless: true });
  const page = await browser.newPage();
  const errors = [];
  page.on('pageerror', e => errors.push(String(e)));
  await page.route('**/bridge', async route => {
    const req = route.request().postDataJSON();
    const data = req.name === 'info' ? { version: 'preview', root: '' } :
      req.name === 'models' ? { models: [], ready: 0, provider: 'offline fixture' } : null;
    await route.fulfill({ json: data === null ? { error: 'needs the app', app: false } : { data, app: false } });
  });
  for (const hash of ['models', 'firstlight', 'crforge', 'training', 'simulation']) {
    await page.goto('http://127.0.0.1:4173/#/' + hash);
    await page.getByRole('heading', { name: 'AI Models', exact: true }).waitFor();
    await page.getByText('RoyaleMind integration status', { exact: true }).waitFor();
    assert.equal(await page.getByRole('button', { name: 'FirstLight', exact: true }).count(), 0);
    assert.equal(await page.getByRole('button', { name: 'CRForge', exact: true }).count(), 0);
  }
  assert.deepEqual(errors, []);
  console.log('Offline navigation smoke test passed.');
} finally {
  if (browser) await browser.close();
  await new Promise(resolve => server.httpServer.close(resolve));
}
