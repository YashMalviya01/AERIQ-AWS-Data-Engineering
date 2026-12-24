/* Offline browser regression runner. Use existing Playwright + Chrome installations.
 * PLAYWRIGHT_MODULE=/absolute/path/to/playwright node tests/browser/verify_reliability.cjs
 * Starts its own loopback-only Vite server; blocks every nonlocal browser request.
 * Production data, authentication and AWS/provider endpoints are never accessed.
 */
const assert = require('node:assert/strict');
const { spawn, execFileSync } = require('node:child_process');
const path = require('node:path');
const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const fixture = require('../fixtures/dashboard_snapshot.json');
const root = path.resolve(__dirname, '../..');
const origin = 'http://127.0.0.1:4176';
const chrome = process.env.CHROME_EXECUTABLE || '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome';
const server = spawn(process.execPath, [path.join(root, 'frontend/node_modules/vite/bin/vite.js'), '--host', '127.0.0.1', '--port', '4176', '--strictPort', '--bypass-lock'], {
  cwd: path.join(root, 'frontend'), stdio: ['ignore', 'pipe', 'pipe'],
  env: { ...process.env, VITE_API_BASE_URL: origin + '/mock', VITE_COGNITO_AUTHORITY: '', VITE_COGNITO_CLIENT_ID: '' },
});
let serverOutput = '';
server.stdout.on('data', (v) => { serverOutput += v; });
server.stderr.on('data', (v) => { serverOutput += v; });
let passed = 0;
function pass(name) { passed++; console.log('PASS', name); }
async function visibleKpis(page) {
  await page.waitForFunction(() => [...document.querySelectorAll('.kpi-card')].every((card) => {
    for (let node = card; node instanceof HTMLElement; node = node.parentElement) {
      if (Number(getComputedStyle(node).opacity) < 0.99) return false;
    }
    const value = card.querySelector('.metric-value');
    return value && value.textContent.trim() && !card.querySelector('.loading-state');
  }));
}
(async () => {
  let browser;
  try {
    for (let attempt = 0; ; attempt++) {
      if (server.exitCode !== null) throw new Error(serverOutput);
      try { await fetch(origin); break; } catch {
        if (attempt > 100) throw new Error('Local test server did not start');
        await new Promise((done) => setTimeout(done, 100));
      }
    }
    browser = await chromium.launch({ executablePath: chrome, headless: true });
    async function session(mode = 'valid', snapshot = fixture) {
      const context = await browser.newContext({ reducedMotion: 'no-preference', viewport: { width: 1440, height: 1100 }, serviceWorkers: 'block' });
      const page = await context.newPage();
      const state = { mode, snapshot, requests: 0, external: [], errors: [], release: null };
      let gate;
      if (mode === 'delayed') gate = new Promise((done) => { state.release = done; });
      page.on('pageerror', (error) => state.errors.push(error.message));
      await context.route('**/*', async (route) => {
        const url = new URL(route.request().url());
        if (url.origin !== origin) { state.external.push(url.origin); return route.abort(); }
        if (!url.pathname.startsWith('/mock/')) return route.continue();
        let data;
        if (url.pathname.endsWith('/dashboard')) {
          state.requests++;
          if (state.mode === 'delayed') await gate;
          if (state.mode === 'network') return route.abort();
          if (state.mode === 'invalid') data = { bad: true };
          else if (state.mode === 'unpublished') return route.fulfill({ status: 503, json: { success: false, error: { code: 'DASHBOARD_NOT_READY', message: 'Snapshot not published.' } } });
          else data = state.snapshot;
        } else if (url.pathname.endsWith('/health')) data = { service: 'AERIQ API', status: 'healthy', environment: 'test', version: '1' };
        else data = { execution_id: 'different-successful-run', status: 'SUCCEEDED', started_at: '2026-12-21T09:00:00Z', completed_at: '2026-12-21T10:00:00Z', duration_seconds: 3600 };
        try { await route.fulfill({ json: { success: true, data } }); } catch { /* StrictMode can abort the first mount's request. */ }
      });
      return { context, page, state };
    }
    {
      const { context, page, state } = await session('delayed');
      await page.goto(origin);
      await page.getByRole('status', { name: 'Loading Observed aircraft', exact: true }).waitFor();
      await page.getByRole('link', { name: 'Traffic Analytics', exact: true }).first().click();
      await page.getByRole('heading', { level: 1, name: 'Traffic Analytics', exact: true }).waitFor();
      assert.ok(await page.locator('.kpi-card .loading-state').count());
      state.mode = 'valid'; state.release();
      await visibleKpis(page);
      const baseline = state.requests;
      for (const title of ['Regional Intelligence', 'Operational Intelligence', 'Flight Radar', 'Aircraft Explorer', 'Pipeline Monitoring', 'Flight Manual', 'Global Overview', 'Traffic Analytics', 'Global Overview']) {
        await page.getByRole('link', { name: title, exact: true }).first().click();
        await page.getByRole('heading', { level: 1, name: title, exact: true }).waitFor();
        if (!['Pipeline Monitoring', 'Flight Manual'].includes(title)) {
          assert.ok(await page.locator('.kpi-card').count());
          await visibleKpis(page);
        }
        if (title === 'Pipeline Monitoring') await page.getByText('different-successful-run', { exact: true }).first().waitFor();
        if (title === 'Flight Manual') assert.equal(await page.locator('.manual-chapter').count(), 13);
      }
      assert.equal(state.requests, baseline, 'Navigation must reuse the shared snapshot');
      assert.deepEqual(state.errors, []);
      assert.deepEqual(state.external, []);
      pass('delayed loading, real Motion, all eight pages, cached navigation and thirteen chapters');
      state.mode = 'invalid';
      await page.getByRole('button', { name: 'Refresh dashboard snapshot' }).click();
      await page.getByText('Snapshot validation failed', { exact: true }).waitFor();
      await visibleKpis(page);
      assert.match(await page.locator('body').textContent(), /previously validated snapshot remains visible/);
      pass('invalid manual refresh retains valid cached KPIs');
      state.mode = 'valid';
      await context.setOffline(true);
      await page.getByRole('button', { name: 'Refresh dashboard snapshot' }).click();
      await page.getByText('Snapshot request paused', { exact: true }).waitFor();
      await visibleKpis(page);
      pass('paused refresh explains offline state and preserves cached values');
      await context.close();
    }
    {
      const { context, page, state } = await session('invalid');
      await page.goto(origin);
      await page.getByText('Snapshot validation failed', { exact: true }).waitFor();
      assert.equal(await page.locator('.kpi-card .loading-state').count(), 0);
      const before = state.requests;
      state.mode = 'valid';
      await page.getByRole('button', { name: 'Refresh dashboard snapshot' }).click();
      await visibleKpis(page);
      assert.equal(state.requests, before + 1);
      pass('invalid initial snapshot exits skeletons and recovers on explicit retry');
      await context.close();
    }
    {
      const { context, page, state } = await session('network');
      await page.goto(origin);
      await page.getByText('Snapshot request failed', { exact: true }).waitFor();
      assert.equal(await page.locator('.kpi-card .loading-state').count(), 0);
      assert.ok(state.requests <= 4, 'One StrictMode cancellation plus at most three attempts');
      pass('network failure has bounded retries and leaves skeleton state');
      await context.close();
    }
    {
      const { context, page } = await session('unpublished');
      await page.goto(origin + '/pipeline');
      await page.getByText('No dashboard snapshot published', { exact: true }).waitFor();
      assert.doesNotMatch(await page.locator('main').textContent(), /publication is disabled|validate-only/i);
      assert.match(await page.locator('main').textContent(), /SUCCEEDED/);
      pass('pipeline success remains separate from missing publication');
      await context.close();
    }
    {
      const snapshot = structuredClone(fixture);
      const start = new Date('2026-12-23T00:04:55Z');
      snapshot.generated_at = '2026-12-23T00:00:00Z';
      const { context, page, state } = await session('valid', snapshot);
      await page.clock.install({ time: start });
      await page.goto(origin);
      await page.locator('.app-header__signal strong').filter({ hasText: 'FRESH' }).waitFor();
      const before = state.requests;
      await page.clock.fastForward(16_000);
      await page.locator('.app-header__signal strong').filter({ hasText: 'AGING' }).waitFor();
      assert.match(await page.locator('.app-header').textContent(), /Age: 5m old/);
      assert.equal(state.requests, before);
      pass('client clock updates freshness without a snapshot request');
      await context.close();
    }
    {
      const snapshot = JSON.parse(execFileSync(path.join(root, '.venv/bin/python'), ['-c',
        "import json,runpy; m=runpy.run_path('tests/unit/test_publication_safeguards.py'); print(json.dumps(m['build_snapshot_without_permissions']()))",
      ], { cwd: root, encoding: 'utf8' }));
      const { context, page, state } = await session('valid', snapshot);
      await page.goto(origin);
      await page.getByText('Public data availability', { exact: true }).waitFor();
      for (const title of ['Global Overview', 'Traffic Analytics', 'Regional Intelligence', 'Operational Intelligence', 'Flight Radar', 'Aircraft Explorer']) {
        if (title !== 'Global Overview') {
          await page.getByRole('link', { name: title, exact: true }).first().click();
          await page.getByRole('heading', { level: 1, name: title, exact: true }).waitFor();
        }
        await visibleKpis(page);
        assert.ok((await page.locator('.kpi-card .metric-value').allTextContents()).every((value) => value === '—'));
      }
      assert.deepEqual(state.errors, []);
      assert.deepEqual(state.external, []);
      pass('publisher-built unconfirmed metrics remain unavailable across every KPI page');
      await context.close();
    }
    console.log(JSON.stringify({ passed, externalProviderRequests: 0, realMotion: true }));
  } finally {
    if (browser) await browser.close();
    server.kill('SIGTERM');
  }
})().catch((error) => { console.error(error); process.exitCode = 1; });
