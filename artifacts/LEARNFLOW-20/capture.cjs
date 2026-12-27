// From the repository root, run node artifacts/LEARNFLOW-20/capture.cjs.
const assert = require("node:assert/strict");
const { spawn } = require("node:child_process");
const { mkdir } = require("node:fs/promises");
const path = require("node:path");
const { setTimeout: wait } = require("node:timers/promises");
const { chromium } = require("playwright");

const screens = path.join(__dirname, "screenshots");
const sizes = { desktop: [1440, 1024], tablet: [820, 1180], mobile: [390, 844] };
const processes = [];

async function serve(mode, port) {
  const env = { ...process.env, API_BASE_URL: "http://127.0.0.1:1" };
  delete env.LEARNFLOW_REVISION_DEV_FIXTURES;
  if (mode) env.LEARNFLOW_REVISION_DEV_FIXTURES = mode;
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
    const ok = await fetch(origin + "/_stcore/health").then(r => r.ok).catch(() => false);
    if (ok && log.includes("URL:")) return origin + "/smart_revision";
  }
  throw new Error("Streamlit startup failed: " + log);
}

async function capture(browser, urls, device) {
  const [width, height] = sizes[device];
  const touch = device !== "desktop";
  const page = await browser.newPage({ viewport: { width, height }, hasTouch: touch });
  page.setDefaultTimeout(12000);
  const errors = [];
  page.on("pageerror", e => errors.push(e.message));
  const button = name => page.getByRole("button", { name });
  const activate = locator => touch ? locator.tap() : locator.click();
  const visible = pattern => page.getByText(pattern).first().waitFor();
  const shot = async state => {
    await page.evaluate(() => document.fonts.ready);
    await page.mouse.move(0, 0);
    await wait(350);
    assert.equal(await page.locator('[data-testid="stException"]').count(), 0);
    assert.equal(await page.locator("main").evaluate(el => el.scrollWidth <= el.clientWidth + 1), true);
    assert.deepEqual(errors, []);
    await page.screenshot({ path: path.join(screens, device + "-" + state + ".png"),
                            animations: "disabled" });
    console.log(device, state);
  };
  await page.goto(urls[0]);
  await visible("Development fixture");
  await visible("Not yet assessed");
  await visible("4 due across all topics");
  const reveal = button(/Reveal answer/);
  const hide = button(/Show question/);
  await reveal.waitFor();
  assert.equal(await button("Good").count(), 0);
  assert.equal(await page.getByText(/As the Moon orbits/).count(), 0);
  await shot("card-front");
  if (touch) await activate(reveal);
  else await page.keyboard.press("f");
  await visible(/As the Moon orbits/);
  await button("Easy").waitFor();
  await shot("card-back");
  await hide.focus();
  await page.keyboard.press("Enter");
  await reveal.waitFor();
  await activate(reveal);
  const ratings = ["Good", "Again", "Hard", "Easy"];
  for (const [index, rating] of ratings.entries()) {
    await hide.waitFor();
    if (index === 1) {
      await visible("3 due across all topics");
      await visible(/Card 1 .*Good .*Next review/);
      await button("Again").focus();
      await shot("rating-buttons");
    }
    await activate(button(rating));
    await visible(new RegExp((index + 1) + " reviewed"));
    if (index < 3) {
      await reveal.waitFor();
      await activate(reveal);
    }
  }
  await visible("Session summary");
  await visible("2.50 / 4");
  await visible("0 due across all topics");
  await visible("Estimated next reviews");
  if (device === "mobile") {
    // Fit the whole distribution below the page title on a short phone viewport.
    await page.locator("main").evaluate(el => { el.scrollTop = 65; });
    assert.ok((await page.getByText("Development fixture").boundingBox()).y >= 60);
  }
  await shot("session-summary");
  await page.goto(urls[1]);
  await visible(/No cards due right now/);
  await visible("Development fixture");
  await shot("empty");
  await page.goto(urls[2]);
  await visible(/memory service could not be reached/);
  await shot("error");
  await activate(button(/Try again/));
  await wait(3000);
  await visible(/memory service could not be reached/);
  assert.equal(await page.getByText("Development fixture").count(), 0);
  assert.equal(await reveal.count(), 0);
  await page.close();
}

(async () => {
  let browser;
  try {
    await mkdir(screens, { recursive: true });
    const urls = await Promise.all([serve("sample", 8620), serve("empty", 8621), serve(null, 8622)]);
    browser = await chromium.launch({ executablePath: process.env.CHROMIUM_PATH || undefined });
    await Promise.all(Object.keys(sizes).map(device => capture(browser, urls, device)));
  } finally {
    await browser?.close();
    for (const child of processes) child.kill();
  }
})().catch(error => { console.error(error); process.exitCode = 1; });
