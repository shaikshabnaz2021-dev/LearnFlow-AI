// Run from the repository root. See README.md for local runtime settings.
const assert = require("node:assert/strict");
const { spawn } = require("node:child_process");
const { mkdir } = require("node:fs/promises");
const { createServer } = require("node:http");
const path = require("node:path");
const { setTimeout: wait } = require("node:timers/promises");
const { chromium } = require("playwright-core");

const sizes = { desktop: [1440, 1024], tablet: [820, 1180], mobile: [390, 844] };
const screens = path.join(__dirname, "screenshots");
const processes = [];
const requests = [];
// Hold the real client in its loading state, then return a service failure.
// This server never supplies a successful learner response.
const unavailable = createServer((req, res) => {
  requests.push(req.method + " " + req.url);
  setTimeout(() => res.writeHead(503).end(), 3500);
});

async function serve(mode, port) {
  const env = { ...process.env, API_BASE_URL: "http://127.0.0.1:" + unavailable.address().port };
  delete env.LEARNFLOW_COACH_DEV_FIXTURES;
  if (mode) env.LEARNFLOW_COACH_DEV_FIXTURES = mode;
  const child = spawn(env.PYTHON || "python", [
    "-B", "-m", "streamlit", "run", "streamlit_app/main.py",
    "--server.headless=true", "--server.address=127.0.0.1", "--server.port=" + port,
    "--server.fileWatcherType=none", "--browser.gatherUsageStats=false",
  ], { env, windowsHide: true, stdio: ["ignore", "pipe", "pipe"] });
  processes.push(child);
  let log = "";
  child.stdout.on("data", chunk => { log += chunk; });
  child.stderr.on("data", chunk => { log += chunk; });
  const origin = "http://127.0.0.1:" + port;
  for (let i = 0; i < 100 && child.exitCode === null; i++) {
    await wait(150);
    if (log.includes("URL:") && await fetch(origin + "/_stcore/health").then(r => r.ok).catch(() => false))
      return origin + "/study_coach";
  }
  throw new Error("Streamlit startup failed: " + log);
}

async function capture(browser, urls, device) {
  const [width, height] = sizes[device];
  const touch = device !== "desktop";
  const page = await browser.newPage({ viewport: { width, height }, hasTouch: touch });
  page.setDefaultTimeout(15000);
  const errors = [];
  page.on("pageerror", error => errors.push(error.message));
  const button = name => page.getByRole("button", { name });
  const visible = text => page.getByText(text).first().waitFor();
  const activate = async locator => {
    if (touch) await locator.tap();
    else { await locator.focus(); await page.keyboard.press("Enter"); }
  };
  const shot = async state => {
    await page.evaluate(() => document.fonts.ready);
    await wait(300);
    assert.equal(await page.locator('[data-testid="stException"]').count(), 0);
    assert.ok(await page.locator("main").evaluate(el => el.scrollWidth <= el.clientWidth + 1));
    assert.deepEqual(errors, []);
    const target = state === "advice" ? page.locator(".st-key-coach_advice") : page;
    await target.screenshot({ path: path.join(screens, device + "-" + state + ".png"),
                            animations: "disabled" });
    console.log(device, state);
  };
  try {
    await page.goto(urls[0]);
    await visible("Development fixture");
    await visible("Neural networks");
    await visible("45 min");
    await visible("Pick one key idea from Neural networks");
    assert.equal(await page.locator(".coach-stages li").count(), 5);
    await visible("Not yet assessed");
    await visible("110 min");
    await visible("You have 3 cards due");
    await shot("context");
    const refresh = button("Refresh advice");
    await refresh.scrollIntoViewIfNeeded();
    if (device === "mobile")
      await page.locator("main").evaluate(el => { el.scrollTop = el.scrollHeight; });
    await shot("advice");
    await activate(refresh);
    await visible("Advice refreshed");
    await shot("refresh");
    await page.goto(urls[1]);
    await visible("No active topic yet");
    await visible("Development fixture");
    assert.equal(await refresh.count(), 0);
    await shot("empty");
    await page.goto(urls[2]);
    await visible("Loading your study advice");
    await shot("loading");
    await visible("HTTP 503");
    assert.equal(await page.getByText("Development fixture").count(), 0);
    assert.equal(await page.locator(".coach-stages").count(), 0);
    await shot("error");
    await activate(button("Try again"));
    await visible("Loading your study advice");
    await page.getByText(/Loading your study advice/).first().waitFor({ state: "hidden" });
    await visible("HTTP 503");
    assert.equal(await refresh.count(), 0);
  } catch (error) {
    console.error(device, await page.locator("body").innerText());
    throw error;
  } finally {
    await page.close();
  }
}

(async () => {
  let browser;
  try {
    await mkdir(screens, { recursive: true });
    await new Promise(resolve => unavailable.listen(0, "127.0.0.1", resolve));
    const urls = await Promise.all([serve("sample", 8625), serve("empty", 8626), serve(null, 8627)]);
    browser = await chromium.launch({ executablePath: process.env.CHROMIUM_PATH || undefined });
    await Promise.all(Object.keys(sizes).map(device => capture(browser, urls, device)));
    assert.deepEqual(requests, Array(6).fill("GET /api/v1/sessions/today"));
    console.log("Verified two fixture-off requests per device.");
  } finally {
    await browser?.close();
    for (const child of processes) child.kill();
    unavailable.close();
    unavailable.closeAllConnections();
  }
})().catch(error => { console.error(error); process.exitCode = 1; });
