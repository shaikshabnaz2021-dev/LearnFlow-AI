// Run from the repository root with Node 20+ and playwright-core.
// Optional arguments: Python executable, Chromium executable, screenshot directory.
const assert = require("node:assert/strict");
const { spawn } = require("node:child_process");
const { mkdir } = require("node:fs/promises");
const { createServer } = require("node:http");
const { join } = require("node:path");
const { setTimeout: delay } = require("node:timers/promises");
const { chromium } = require(process.env.PLAYWRIGHT_CORE || "playwright-core");

const [, , python = "python", executablePath, output = "artifacts/LEARNFLOW-16/screenshots"] = process.argv;
const sizes = { desktop: [1440, 1000], tablet: [820, 1024], mobile: [390, 844] };
const expected = { sample: "Current stage · Remember", empty: "No active topic yet", error: "HTTP 503" };
const local = "127.0.0.1";
const children = [];
const calls = [];
// A loopback HTTP server exercises the regular client with the development flag absent.
const topic = { source_id: "00000000-0000-4000-8000-000000000011", user_id: "browser-test",
  topic_name: "Browser test topic" };
const item = { id: "00000000-0000-4000-8000-000000000012", source_id: topic.source_id,
  status: "planned", item_type: "study", title: "Explain the result", description: "Use your own words." };
let failure = 503;
let holdTopic;
let rejectStart = true;
const api = createServer((req, res) => {
  calls.push(req.url);
  const send = (data, status = 200) => {
    res.writeHead(status, { "Content-Type": "application/json" });
    res.end(JSON.stringify(data));
  };
  if (failure === "transport") return req.socket.destroy();
  if (failure) return send({ status: failure }, failure);
  switch (req.url) {
    case "/api/v1/sessions/active-topic":
      if (holdTopic) return holdTopic.then(() => send(topic));
      return send(topic);
    case "/api/v1/memory/cards/due?limit=1":
      return send({ total_due: 43, items: [{}] });
    case "/api/v1/recommendations":
      return send({ items: [
        { enabled: true, title: "Method A", reason: "First reason" },
        { enabled: false, title: "Unavailable method", reason: "Disabled" },
        { enabled: true, title: "Method B", reason: "Second reason" },
      ] });
    case "/api/v1/plans/today":
      return send({ plan_items: [item, { ...item, source_id: null, title: "Unrelated task" }] });
    case "/api/v1/plans/sessions":
      if (rejectStart) return send({}, 501);
      item.status = "in_progress";
      item.actual_session_id = "00000000-0000-4000-8000-000000000013";
      return send({ id: item.actual_session_id, plan_item_id: item.id }, 201);
    case "/api/v1/plans/items/" + item.id:
      item.status = "completed";
      return send(item);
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
    env: { ...process.env, API_BASE_URL: base, LEARNFLOW_TODAY_DEV_FIXTURES: mode === "error" ? undefined : mode },
  });
  children.push(child);
  for (let i = 0; i < 120 && child.exitCode === null; i++) {
    const response = await fetch(url + "/_stcore/health").catch(() => null);
    if (response?.ok) return url + "/todays_learning";
    await delay(250);
  }
  throw Error("Streamlit failed to start for " + mode);
}

async function screenshot(page, name, width, height) {
  const main = page.locator('[data-testid="stMain"]');
  await page.evaluate(() => document.fonts.ready);
  const [visible, content, full] = await main.evaluate(m => [m.clientWidth, m.scrollWidth, m.scrollHeight]);
  const topicBox = await page.locator(".st-key-today_topic").boundingBox();
  const reviewBox = await page.locator(".st-key-today_reviews").boundingBox();
  assert.ok(reviewBox.width >= 280, name + " clipped review rail");
  assert.equal(reviewBox.y > topicBox.y + topicBox.height - 1, width < 1000, name + " wrapping");
  assert.ok(content <= visible + 1, name + " overflow");
  // Streamlit scrolls inside main, so expand vertically after checking the original viewport.
  await page.setViewportSize({ width, height: full + 3 });
  await page.evaluate(() => new Promise(done => requestAnimationFrame(() => requestAnimationFrame(done))));
  await page.screenshot({ path: join(output, name + ".png"), animations: "disabled" });
  console.log("PASS", name, width, height, "capture height", full + 3);
  await page.setViewportSize({ width, height });
}

async function exercise(page) {
  const click = name => page.getByRole("button", { name, exact: true }).click();
  const wait = text => page.getByText(text, { exact: true }).first().waitFor();
  const change = async stage => {
    await page.getByText("Switch topic", { exact: true }).first().click();
    await click("Confirm switch");
    await wait("Current stage · " + stage);
  };
  await wait("Session progress · 2 of 5 activities complete");
  await click("Start session");
  await wait("In progress");
  await screenshot(page, "in-progress-desktop", ...sizes.desktop);
  await click("Complete activity");
  await wait("Current stage · Revise");
  await click("Start session");
  await wait("Complete activity");
  await change("Understand");
  await wait("Linear regression");
  await change("Revise");
  await wait("Session progress · 3 of 5 activities complete");
  await click("Complete activity");
  await wait("Current stage · Apply");
  await click("Start session");
  await click("Complete activity");
  await wait("All activities for this topic are complete.");
  await screenshot(page, "complete-desktop", ...sizes.desktop);
}

async function openPage(browser, [width, height]) {
  const page = await browser.newPage({ viewport: { width, height } });
  page.setDefaultTimeout(30000);
  await page.route("**/*", route => new URL(route.request().url()).hostname === local
    ? route.continue() : route.abort());
  return page;
}

async function verifyHttp(browser, url) {
  const page = await openPage(browser, sizes.desktop);
  const button = name => page.getByRole("button", { name, exact: true });
  const wait = text => page.getByText(text, { exact: false }).first().waitFor();
  const main = page.getByRole("main");
  failure = null;
  let release;
  holdTopic = new Promise(resolve => { release = resolve; });
  await page.goto(url, { waitUntil: "domcontentloaded" });
  try {
    await wait("Active topic");
    await page.locator('.st-key-today_topic [aria-busy="true"]').first().waitFor({ timeout: 5000 });
    await page.screenshot({ path: join(output, "loading-desktop.png") });
  } finally {
    release();
    holdTopic = null;
  }
  await wait("Method B");
  const text = await main.innerText();
  assert.match(text, /Browser test topic/);
  assert.match(text, /Method A/);
  assert.match(text, /43/);
  assert.doesNotMatch(text, /Development data|Unavailable method|Unrelated task/);
  await button("Start session").click();
  await wait("HTTP 501");
  assert.equal(item.status, "planned");
  rejectStart = false;
  await button("Start session").click();
  await wait("Stage 1 of 5");
  for (const stage of ["Understand", "Remember", "Revise", "Apply"]) {
    await button("Next stage · " + stage).click();
    await wait("Current stage · " + stage);
    assert.equal(item.status, "in_progress");
  }
  await button("Complete activity").click();
  await wait("All activities for this topic are complete.");
  assert.equal(item.status, "completed");
  for (const status of [404, 501, 503, "transport"]) {
    failure = status;
    await button("Refresh").click();
    const message = failure === "transport" ? "could not be reached" : "HTTP " + failure;
    await page.locator(".st-key-today_reviews").getByText(message, { exact: false }).first().waitFor();
    await page.getByText("All activities for this topic are complete.").waitFor({ state: "hidden" });
    assert.doesNotMatch(await main.innerText(),
      /Development data|Browser test topic|Neural networks|Start session|Active recall|Method A/);
  }
  await page.close();
  console.log("PASS loading, real client, retry, five stages, HTTP 404/501/503 and connection loss");
}

async function run() {
  await mkdir(output, { recursive: true });
  const base = await listen(api);
  const browser = await chromium.launch({ executablePath, headless: true, args: ["--disable-logging"] });
  try {
    console.log("Chromium", browser.version());
    for (const mode of Object.keys(expected)) {
      const url = await start(mode, base);
      await Promise.all(Object.entries(sizes).map(async ([device, [width, height]]) => {
        const page = await openPage(browser, [width, height]);
        await page.goto(url, { waitUntil: "domcontentloaded" });
        await page.getByRole("button", { name: "Refresh", exact: true }).waitFor();
        await page.getByText(expected[mode], { exact: false }).first().waitFor();
        await page.getByText("Practical exercise", { exact: true }).waitFor();
        const text = await page.locator("body").innerText();
        assert.ok(text.includes(expected[mode]), text);
        assert.equal(text.includes("Development data"), mode !== "error");
        assert.doesNotMatch(text, /Traceback|StreamlitAPIException/);
        if (mode !== "sample") assert.doesNotMatch(text, /Neural networks|Start session/);
        await screenshot(page, mode + "-" + device, width, height);
        if (mode === "sample" && device === "desktop") await exercise(page);
        await page.close();
      }));
      if (mode !== "error") assert.equal(calls.length, 0, "Demo touched live API");
      if (mode === "error") await verifyHttp(browser, url);
    }
    assert.ok(calls.includes("/api/v1/sessions/active-topic"));
    assert.ok(calls.includes("/api/v1/memory/cards/due?limit=1"));
    console.log("PASS fixture isolation, topic switch, resume, completion, HTTP 503");
  } finally {
    await browser.close();
  }
}

run().catch(error => { console.error(error); process.exitCode = 1; }).finally(() => {
  for (const child of children) child.kill();
  api.close();
});
