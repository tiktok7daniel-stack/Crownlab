// Offline-only UI performance probe. No desktop bridge or live game is used.
import assert from 'node:assert/strict';
import { performance } from 'node:perf_hooks';

function summary(samples) {
  assert(samples.length && samples.every(n => Number.isFinite(n) && n >= 0));
  const sorted = [...samples].sort((a,b) => a-b);
  const mid = Math.floor(sorted.length/2);
  return { count: sorted.length, min_ms: sorted[0],
    median_ms: sorted.length % 2 ? sorted[mid] : (sorted[mid-1]+sorted[mid])/2,
    p95_ms: sorted[Math.ceil(sorted.length*.95)-1], max_ms: sorted.at(-1) };
}
if (process.argv.includes('--self-test')) {
  assert.deepEqual(summary([815,41,51,41,18,100]), {count:6,min_ms:18,median_ms:46,p95_ms:815,max_ms:815});
  assert.equal(summary([7]).median_ms, 7);
  assert.throws(() => summary([]));
  assert.throws(() => summary([NaN]));
  assert.throws(() => summary([-1]));
  console.log('UI metrics: 5 self-tests passed');
} else {
  const { chromium } = await import('@playwright/test');
  const { preview } = await import('vite');
  const server = await preview({ preview: { host: '127.0.0.1', port: 4174, strictPort: true } });
  let browser;
  try {
    browser = await chromium.launch({headless:true});
    const page = await browser.newPage({viewport:{width:1440,height:900}});
    const base = 'http://127.0.0.1:4174';
    const errors = [];
    page.on('pageerror', e => errors.push(String(e)));
    // Block external resources and supply a deliberately offline bridge fixture.
    await page.route('**/*', async route => {
      const url = new URL(route.request().url());
      if (url.origin !== base) return route.abort();
      if (url.pathname !== '/bridge') return route.continue();
      const request = route.request().postDataJSON();
      return route.fulfill({json: request?.name === 'info'
        ? {data:{version:'perf-fixture',root:''},app:false}
        : {error:'needs the app',app:false}});
    });
    const start = performance.now();
    await page.goto(base+'/#/settings');
    await page.getByRole('heading',{name:'Settings',exact:true}).waitFor();
    const initial_render_ms = Math.round(performance.now()-start);
    const routes = [['setup','Setup'],['settings','Settings']];
    const samples = Object.fromEntries(routes.map(([key]) => [key,[]]));
    for (let i=0;i<6;i++) {
      for (const [key,heading] of routes) {
        const t = performance.now();
        await page.evaluate(key => { window.location.hash='/'+key; },key);
        await page.getByRole('heading',{name:heading,exact:true,level:1}).waitFor();
        samples[key].push(Math.round(performance.now()-t));
      }
    }
    const cdp = await page.context().newCDPSession(page);
    await cdp.send('Performance.enable');
    const metrics = async () => Object.fromEntries((await cdp.send('Performance.getMetrics')).metrics.map(m=>[m.name,m.value]));
    const before = await metrics();
    const idleStart = performance.now();
    await new Promise(resolve=>setTimeout(resolve,3000));
    const after = await metrics();
    const idleSeconds = (performance.now()-idleStart)/1000;
    const metric = (name, scale=1) => Number.isFinite(after[name]) ? Math.round(after[name]*scale*100)/100 : null;
    const delta = name => Number.isFinite(before[name]) && Number.isFinite(after[name]) ? Math.max(0,after[name]-before[name]) : null;
    const task = delta('TaskDuration');
    const report = {
      scope:'Offline Chromium fixture only; not Windows launch time, process RAM, or OS CPU.',
      initial_render_ms,
      navigation: Object.fromEntries(Object.entries(samples).map(([key,v])=>[key,{first_visit_ms:v[0],repeat:summary(v.slice(1)),samples_ms:v}])),
      idle_seconds:idleSeconds, renderer_js_heap_mib:metric('JSHeapUsedSize',1/1048576),
      renderer_task_busy_pct: task===null?null:Math.round(task/idleSeconds*10000)/100,
      renderer_layout_seconds:delta('LayoutDuration'), renderer_script_seconds:delta('ScriptDuration')
    };
    console.log('Crownlab offline performance report:',JSON.stringify(report,null,2));
    assert.deepEqual(errors,[]);
  } finally {
    if(browser) await browser.close();
    await new Promise(resolve=>server.httpServer.close(resolve));
  }
}
