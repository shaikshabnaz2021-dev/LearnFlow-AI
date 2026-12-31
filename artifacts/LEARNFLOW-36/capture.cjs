// Run against the three local Streamlit instances described in README.md.
const assert = require('node:assert/strict');
const http = require('node:http');
const path = require('node:path');
const {chromium} = require(process.argv[2] || 'playwright');
const out = path.join(__dirname, 'screenshots');
const devices = {desktop: [1280, 800], tablet: [768, 1024], mobile: [375, 812]};
const routes = ['dashboard', 'todays_learning', 'knowledge_bank', 'memory_vault',
  'smart_revision', 'active_recall_coach', 'study_coach', 'learning_history',
  'memory_analytics', 'profile_settings', 'subscription_billing'];

let state;
let saved = false;
const server = http.createServer(async (req, res) => {
  const pro = state === 'pro-tier';
  const tier = pro ? 'pro' : 'free';
  const user = {
    id: '00000000-0000-0000-0000-000000000002', display_name: 'Alex Kim',
    email: 'alex@example.com', subscription_tier: tier, daily_new_cards: 10,
    daily_review_target: 40, timezone: 'UTC', created_at: '2026-06-14',
  };
  const data = {
    '/users/me': user,
    '/billing/subscription': {
      tier, renews_at: pro ? '2027-01-15' : null,
      features: pro ? ['Unlimited study sessions', 'AI study coaching', 'Memory analytics']
                    : ['Smart revision', 'Memory Vault', 'Daily study plans'],
      limits: {daily_new_cards: pro ? 50 : 10, daily_review_target: pro ? 200 : 40,
               sources_per_month: pro ? 50 : 5},
    },
    '/billing/usage': {
      period_start: '2026-12-15', cards_reviewed: pro ? 3420 : 1128,
      sources_ingested: pro ? 46 : 3, api_calls: pro ? 4550 : 1270,
      limits: {cards_reviewed: pro ? 6000 : 1200},
    },
    '/billing/history': {items: pro ? ['pending', 'paid', 'failed'].map((status, i) => ({
      date: '2026-' + (12 - i) + '-15', description: 'Pro Plan — Monthly',
      amount: '9.99', currency: 'USD', status,
    })) : []},
  };
  const route = req.url.replace('/api/v1', '');
  if (req.method === 'PATCH' && route === '/users/me') {
    let body = '';
    for await (const chunk of req) body += chunk;
    const patch = JSON.parse(body);
    assert.deepEqual(patch, {display_name:'Alex Rivera', daily_new_cards:10,
                             daily_review_target:40, timezone:'UTC'});
    Object.assign(user, patch);
    saved = true;
  } else assert.equal(req.method, 'GET');
  res.writeHead(state === 'error' ? 503 : data[route] ? 200 : 404,
                {'Content-Type':'application/json'});
  res.end(JSON.stringify(state === 'error' ? {} : data[route]));
});

async function capture(browser, screen, device, port) {
  const [width,height] = devices[device];
  const page = await browser.newPage({viewport:{width,height}});
  const billing = screen === 'billing';
  const prefix = screen + '-' + state + '-' + device;
  try {
    await page.route('**/*', route => route.request().url().startsWith('http://127.0.0.1:')
      ? route.continue() : route.abort());
    const url = 'http://127.0.0.1:' + port + '/' + (billing ? 'subscription_billing' : 'profile_settings');
    await page.goto(url);
    const target = state === 'error' ? 'HTTP 503' : billing
      ? (state === 'empty' || state === 'free-tier' ? 'No billing history' : '9.99 USD')
      : (state === 'empty' ? 'No profile available' : 'Export my data');
    await page.getByText(target).first().waitFor({timeout:30000});
    await page.evaluate(() => document.fonts.ready);
    await page.waitForTimeout(550);
    const main = page.locator('[data-testid="stMain"]');
    assert.equal(await page.locator('[data-testid="stException"]').count(), 0);
    assert.equal(await main.evaluate(el => el.scrollWidth <= el.clientWidth + 1), true);
    assert.equal((await main.innerText()).includes('Development data'), port !== 18538);
    if (device === 'desktop') {
      const nav = await page.locator('[data-testid="stSidebarNav"] a').evaluateAll(
        links => links.map(a => new URL(a.href).pathname.slice(1) || 'dashboard'));
      assert.deepEqual(nav, routes);
    }
    if (billing && state !== 'error') {
      const pro = state === 'loaded' || state === 'pro-tier';
      assert.equal(await main.getByRole('progressbar').count(), 2);
      assert.equal(await main.getByText('Upgrade to Pro').count(), pro ? 0 : 1);
      if (pro) assert(await main.getByRole('button', {name:/Already Pro/}).isDisabled());
    }
    await page.screenshot({path:path.join(out, prefix+'.png')});
    if (await main.evaluate(el => el.scrollHeight > el.clientHeight + 10)) {
      await main.evaluate(el => el.scrollTop = el.scrollHeight);
      await page.waitForTimeout(300);
      await page.screenshot({path:path.join(out, prefix+'-bottom.png')});
    }
    if (billing && state === 'free-tier') {
      await main.getByRole('button',{name:/Upgrade to Pro/}).click();
      await main.getByText('Payment integration coming soon').waitFor();
      await page.waitForTimeout(350);
      await page.screenshot({path:path.join(out, prefix+'-notice.png')});
    }
    if (!billing && state === 'free-tier' && device === 'desktop') {
      await main.getByLabel('Display name').fill('Alex Rivera');
      await main.getByRole('button',{name:/Save changes/}).click();
      await main.getByText('Your profile and study preferences have been saved.').waitFor();
      assert(saved);
      await main.getByRole('link', {name:/Upgrade to Pro/}).last().click();
      await page.waitForURL('**/subscription_billing');
      await main.getByText('No billing history').waitFor();
    }
    console.log('PASS', prefix);
  } catch (err) {
    console.error(prefix, (await page.locator('body').innerText()).slice(-800));
    throw err;
  } finally { await page.close(); }
}

(async () => {
  const browser = await chromium.launch({executablePath:process.argv[3]});
  try {
    server.listen(18436, '127.0.0.1');
    for (const [scenario, port] of Object.entries({
      loaded:18536, empty:18537, error:18538, 'free-tier':18538, 'pro-tier':18538,
    })) {
      state = scenario;
      for (const screen of ['billing','profile']) {
        await Promise.all(Object.keys(devices).map(device => capture(browser, screen, device, port)));
      }
    }
  } finally { server.close(); await browser.close(); }
})().catch(err => {console.error(err); process.exitCode = 1;});
