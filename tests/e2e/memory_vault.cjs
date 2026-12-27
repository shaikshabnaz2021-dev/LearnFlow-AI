// Streamlit and Playwright harness adapted from LEARNFLOW-16 (todays_learning.cjs).
// Run from the repository root with Node 20+ and playwright-core.
// Optional arguments: Python executable, Chromium executable, screenshot directory.
const assert = require("node:assert/strict");
const { spawn } = require("node:child_process");
const { mkdir } = require("node:fs/promises");
const { createServer } = require("node:http");
const { join } = require("node:path");
const { setTimeout: delay } = require("node:timers/promises");
const { chromium } = require(process.env.PLAYWRIGHT_CORE || "playwright-core");

const [, , python = "python", executablePath, output = "artifacts/LEARNFLOW-19/screenshots"] = process.argv;
const sizes = { desktop: [1440, 1000], tablet: [820, 1024], mobile: [390, 844] };

const local = "127.0.0.1";
const children = [];
const calls = [];
const concept = { id: "00000000-0000-4000-8000-000000000011", name: "Browser test concept", mastery_score: 0 };
const card = { id: "00000000-0000-4000-8000-000000000012", concept_id: concept.id,
  status: "review", front_md: "Browser test question", back_md: "Browser test answer",
  fsrs_due: "2026-11-22T07:00:00Z", fsrs_reps: 1, fsrs_lapses: 0 };
const snapshot = { concept_id: concept.id, concept_name: concept.name, mastery_score: 0 };
const pageOf = items => ({ items, pagination: { has_more: false } });
let failure = 503;
let holdCards;
let masteryStatus = "absent";
let reviewStatus = 200;
const api = createServer(async (req, res) => {
  calls.push(req.url);
  const send = (data, status = 200) => {
    res.writeHead(status, { "Content-Type": "application/json" });
    res.end(JSON.stringify(data));
  };
  if (failure === "transport") return req.socket.destroy();
  if (failure) return send({}, failure);
  switch (req.url) {
    case "/api/v1/memory/cards?limit=100":
      if (holdCards) await holdCards;
      return send(pageOf([card]));
    case "/api/v1/concepts?limit=100":
      return send(pageOf([concept]));
    case "/api/v1/memory/mastery/weak?limit=100":
      return send({ items: [] });
    case "/api/v1/concepts/" + concept.id + "/mastery":
      if (masteryStatus === "absent") return send({ error_code: "RESOURCE_NOT_FOUND",
        detail: "Mastery data '" + concept.id + "' not found" }, 404);
      return send(snapshot, masteryStatus);
    case "/api/v1/memory/reviews?limit=100":
      return send(pageOf([{ card_id: card.id, rating: 4, reviewed_at: "2026-11-20T10:00:00Z" },
        { card_id: concept.id, rating: 2, reviewed_at: "2026-11-19T10:00:00Z" }]), reviewStatus);
    default: return send({}, 404);
  }
});

async function listen(server) {
  await new Promise(resolve => server.listen(0, local, resolve));
  return "http://" + local + ":" + server.address().port;
}

async function start(mode, base) {
  const probe = createServer();
  const url = await listen(probe);
  await new Promise(resolve => probe.close(resolve));
  const child = spawn(python, [
    "-m", "streamlit", "run", "streamlit_app/main.py", "--server.headless=true",
    "--server.address=" + local, "--server.port=" + new URL(url).port,
    "--server.fileWatcherType=none", "--browser.gatherUsageStats=false",
  ], {
    windowsHide: true, stdio: "inherit",
    env: { ...process.env, API_BASE_URL: base, LEARNFLOW_VAULT_DEV_FIXTURES: mode === "error" ? undefined : mode },
  });
  children.push(child);
  for (let i = 0; i < 120 && child.exitCode === null; i++) {
    const response = await fetch(url + "/_stcore/health").catch(() => null);
    if (response?.ok) return url + "/memory_vault";
    await delay(250);
  }
  throw Error("Streamlit failed to start for " + mode);
}

async function openPage(browser, [width, height]) {
  const page = await browser.newPage({ viewport: { width, height } });
  page.setDefaultTimeout(20000);
  await page.route("**/*", route => new URL(route.request().url()).hostname === local
    ? route.continue() : route.abort());
  return page;
}


const wait = (page, text) => page.getByText(text, { exact: false }).first().waitFor();
const click = (page, text) => page.getByText(text, { exact: true }).first().click();
const refresh = page => page.getByRole("button", { name: "Refresh" }).click();

async function capture(page, name) {
  const { width, height } = page.viewportSize();
  const main = page.getByRole("main");
  await page.evaluate(() => document.fonts.ready);
  await page.locator('[data-testid="stStatusWidget"]').waitFor({ state: "hidden" });
  await main.evaluate(m => Promise.all(m.getAnimations({ subtree: true })
    .filter(a => a.effect.getTiming().iterations !== Infinity).map(a => a.finished.catch(() => {}))));
  await page.evaluate(() => new Promise(done => requestAnimationFrame(() => requestAnimationFrame(done))));
  assert.doesNotMatch(await main.innerText(), /Traceback|Exception|StreamlitAPIError/);
  const [visible, content, full] = await main.evaluate(m => [m.clientWidth, m.scrollWidth, m.scrollHeight]);
  assert.ok(content <= visible + 1, name + " horizontal overflow");
  for (const [first, second] of [["browser", "weak"], ["related", "history"]]) {
    const a = page.locator(".st-key-vault_" + first);
    if (!await a.count()) continue;
    const left = await a.boundingBox();
    const right = await page.locator(".st-key-vault_" + second).boundingBox();
    assert.ok(right.width >= 280 && right.x + right.width <= width + 1, name + " clipped");
    assert.equal(right.y >= left.y + left.height - 1, width < 1000, name + " stacking");
  }
  // Capture Streamlit's inner scroll area after testing at the actual viewport size.
  await page.setViewportSize({ width, height: full + 3 });
  await main.evaluate(m => m.scrollTo(0, 0));
  await page.screenshot({ path: join(output, name + ".png"), animations: "disabled" });
  await page.setViewportSize({ width, height });
  await page.evaluate(() => new Promise(done => requestAnimationFrame(() => requestAnimationFrame(done))));
  console.log("PASS", name, width, height, "capture height", full + 3);
}

async function exercise(page, device) {
  const rail = page.locator(".st-key-vault_weak");
  assert.deepEqual(await rail.locator(".lf-mono").allTextContents(), ["0% mastery", "28% mastery", "44% mastery"]);
  const search = page.getByLabel("Search cards", { exact: true });
  await search.fill("STEP SIZE");
  await wait(page, "1 of 6 cards");
  await page.locator(".st-key-vault_state [role=combobox]").click();
  await page.getByRole("option", { name: "New", exact: true }).click();
  await wait(page, "No cards match");
  await click(page, "Clear filters");
  await wait(page, "6 of 6 cards");
  assert.equal(await search.inputValue(), "");
  await page.getByText("Which way does gradient descent move?").first().click();
  await wait(page, "In the direction of the negative gradient.");
  await wait(page, "Review state · Learning · 2 reviews · 1 lapse");
  await capture(page, "card-" + device);
  const sourceLink = page.getByRole("link", { name: /Source concept · Gradient descent/ });
  await sourceLink.scrollIntoViewIfNeeded();
  await sourceLink.click();
  await wait(page, "Concept cards (2)");
  await wait(page, "Again");
  const history = page.locator(".st-key-vault_history");
  assert.deepEqual(await history.locator(".lf-chip").allTextContents(), ["Hard", "Good", "Again"]);
  assert.doesNotMatch(await history.innerText(), /residual|overfitting/);
  await capture(page, "mastery-" + device);
  await click(page, "Back to all cards");
  await wait(page, "Explore any concept");
  await click(rail, "Overfitting");
  await wait(page, "Concept cards (1)");
  await wait(page, "0% mastery");
  assert.doesNotMatch(await page.getByRole("main").innerText(), /Not yet assessed/);
  await click(page, "Back to all cards");
  await wait(page, "Explore any concept");
  await page.locator(".st-key-vault_mastery").waitFor({ state: "hidden" });
  const picker = page.locator(".st-key-vault_explore [role=combobox]");
  await picker.scrollIntoViewIfNeeded();
  await picker.fill("Cross");
  await page.getByRole("option", { name: "Cross-validation" }).click();
  await click(page, "View mastery · Cross-validation");
  await wait(page, "Not yet assessed");
  await wait(page, "No reviews for this concept yet.");
  assert.doesNotMatch(await page.getByRole("main").innerText(), /0% mastery/);
  if (device === "desktop") await capture(page, "unassessed-desktop");
}

async function verifyHttp(browser, url) {
  const page = await openPage(browser, sizes.desktop);
  const main = page.getByRole("main");
  let release;
  failure = null;
  holdCards = new Promise(resolve => { release = resolve; });
  await page.goto(url, { waitUntil: "domcontentloaded" });
  try {
    await wait(page, "Browse cards and check");
    await main.locator('[aria-busy="true"]').first().waitFor();
    await page.screenshot({ path: join(output, "loading-desktop.png") });
  } finally {
    release();
    holdCards = null;
  }
  await wait(page, "Browser test question");
  await page.getByText("Browser test question", { exact: true }).first().click();
  await wait(page, "Browser test answer");
  await click(page, "Source concept · Browser test concept");
  await wait(page, "Not yet assessed");
  await wait(page, "Easy");
  assert.doesNotMatch(await main.innerText(), /0% mastery|Hard|Development data/);
  masteryStatus = 200;
  await refresh(page);
  await wait(page, "0% mastery");
  masteryStatus = 404;
  reviewStatus = 501;
  await refresh(page);
  await wait(page, "HTTP 404");
  await wait(page, "HTTP 501");
  assert.doesNotMatch(await main.innerText(), /Not yet assessed|Development data|Easy/);
  for (const status of [404, 501, 503, "transport"]) {
    failure = status;
    await refresh(page);
    await wait(page, status === "transport" ? "could not be reached" : "HTTP " + status);
    await page.locator(".st-key-vault_related").waitFor({ state: "hidden" });
    assert.doesNotMatch(await main.innerText(), /Development data|Browser test question|Gradient descent|Overfitting/);
  }
  await page.close();
  console.log("PASS loading, HTTP client, OD-2, scoped history, HTTP 404/501/503 and transport loss");
}

async function run() {
  await mkdir(output, { recursive: true });
  const base = await listen(api);
  const browser = await chromium.launch({ executablePath, headless: true, args: ["--disable-logging"] });
  try {
    console.log("Chromium", browser.version());
    for (const [mode, expected] of Object.entries({
      sample: "Explore any concept", empty: "No assessed concepts", error: "HTTP 503",
    })) {
      const url = await start(mode, base);
      await Promise.all(Object.entries(sizes).map(async ([device, size]) => {
        const page = await openPage(browser, size);
        await page.goto(url, { waitUntil: "domcontentloaded" });
        await wait(page, expected);
        const text = await page.getByRole("main").innerText();
        assert.match(await page.title(), /Memory Vault/);
        assert.equal(text.includes("Development data"), mode !== "error");
        if (mode !== "sample") assert.doesNotMatch(text, /Overfitting|Gradient descent/);
        if (mode === "empty") assert.match(text, /vault has no cards/);
        await capture(page, mode + "-" + device);
        if (mode === "sample") await exercise(page, device);
        await page.close();
      }));
      if (mode !== "error") assert.equal(calls.length, 0, "Development mode touched API");
      else await verifyHttp(browser, url);
    }
    console.log("PASS fixture isolation, search, filters, details, concept links and layout");
  } finally {
    await browser.close();
  }
}

run().catch(error => { console.error(error); process.exitCode = 1; }).finally(() => {
  for (const child of children) child.kill();
  api.close();
});
