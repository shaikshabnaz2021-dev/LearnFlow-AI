// From the worktree root: node tests/e2e/active_recall.cjs <python> <chromium>
const assert = require("node:assert/strict");
const { spawn } = require("node:child_process");
const { mkdir } = require("node:fs/promises");
const { createServer } = require("node:http");
const { join } = require("node:path");
const { setTimeout: delay } = require("node:timers/promises");
const { chromium } = require(process.env.PLAYWRIGHT_CORE || "playwright-core");

const [, , python = "python", executablePath] = process.argv;
const output = "artifacts/LEARNFLOW-24/screenshots";
const sizes = { desktop: [1440, 1000], tablet: [820, 1024], mobile: [390, 844] };
const local = "127.0.0.1";
const children = [];
const calls = [];
let failure = 503;
let hold;
let rejectAnswer = true;
const concept = "00000000-0000-4000-8000-000000000011";
const card = "00000000-0000-4000-8000-000000000012";

// Loopback only. The live client must surface failures, including a failed POST.
const api = createServer(async (req, res) => {
  const send = (data, status = 200) => {
    res.writeHead(status, { "Content-Type": "application/json" });
    res.end(JSON.stringify(data));
  };
  calls.push(req.url);
  if (hold) await hold;
  if (failure === "transport") return req.socket.destroy();
  if (failure) return send({}, failure);
  switch (req.url) {
    case "/api/v1/memory/cards?limit=100":
      return send({
        items: [{ id: card, concept_id: concept, status: "new",
          front_md: "Browser test question", back_md: "Browser test reference" }],
        pagination: { has_more: false },
      });
    case "/api/v1/concepts/" + concept + "/mastery":
      return send({ concept_id: concept, concept_name: "Test concept", mastery_score: 0 });
    case "/api/v1/exercises/free-recall/evaluate": {
      let body = "";
      for await (const chunk of req) body += chunk;
      assert.equal(req.method, "POST");
      assert.deepEqual(JSON.parse(body), { concept_id: concept, card_id: card, answer: "Retry me" });
      return rejectAnswer ? send({}, 501) : send({ verdict: "partial", mastery_score: null });
    }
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
  const env = { ...process.env, PYTHONDONTWRITEBYTECODE: "1", API_BASE_URL: base };
  if (mode) env.LEARNFLOW_RECALL_DEV_FIXTURES = mode;
  else delete env.LEARNFLOW_RECALL_DEV_FIXTURES;
  const child = spawn(python, [
    "-B", "-m", "streamlit", "run", "streamlit_app/main.py", "--server.headless=true",
    "--server.address=" + local, "--server.port=" + new URL(url).port,
    "--server.fileWatcherType=none", "--browser.gatherUsageStats=false",
  ], { env, stdio: "inherit", windowsHide: true });
  children.push(child);
  for (let i = 0; i < 160 && child.exitCode === null; i++) {
    const health = await fetch(url + "/_stcore/health").catch(() => null);
    if (health?.ok) return url + "/active_recall";
    await delay(250);
  }
  throw Error("Streamlit failed to start");
}

async function capture(page, state, device) {
  const [width, height] = sizes[device];
  const main = page.locator('[data-testid="stMain"]');
  await page.mouse.move(0, 0);
  await page.evaluate(() => document.fonts.ready);
  await delay(300);
  assert.equal(await page.locator('[data-testid="stException"]').count(), 0);
  const [visible, content, full] = await main.evaluate(m => [m.clientWidth, m.scrollWidth, m.scrollHeight]);
  assert.ok(content <= visible + 1, state + " overflows on " + device);
  if (state === "prompt") {
    const practice = await page.locator(".st-key-recall_practice").boundingBox();
    const queue = await page.locator(".st-key-recall_progress").boundingBox();
    assert.ok(practice.width >= 280 && queue.width >= 280);
    assert.equal(queue.y >= practice.y + practice.height - 1, device !== "desktop");
  }
  // Streamlit scrolls inside main. Expand vertically only after testing the real viewport.
  await page.setViewportSize({ width, height: Math.max(height, full + 2) });
  await main.evaluate(m => m.scrollTop = 0);
  await page.evaluate(() => new Promise(done => requestAnimationFrame(() => requestAnimationFrame(done))));
  const name = state + "-" + device + ".png";
  await page.screenshot({ path: join(output, name), animations: "disabled" });
  await page.setViewportSize({ width, height });
  console.log("PASS", name);
}

const wait = (page, text) => page.getByText(text, { exact: false }).first().waitFor();
const click = (page, name) => page.getByRole("button", { name, exact: true }).click();
const answer = page => page.getByRole("textbox", { name: "Your answer" });

async function sample(page, device) {
  await wait(page, "What is active recall?");
  await wait(page, "Development data");
  await wait(page, "Mastery · 0%");
  await wait(page, "Mastery · not yet assessed");
  await capture(page, "prompt", device);
  await answer(page).fill("I retrieve the idea from memory.\nThen I check my notes.");
  await capture(page, "answer-input", device);
  await click(page, "Submit answer");
  await wait(page, "Retrieve an answer from memory");
  await wait(page, "Mastery after practice · 15%");
  await capture(page, "evaluation-result", device);
  await click(page, "Next prompt");
  await wait(page, "Prompt 2 of 4");
  await answer(page).fill("I connect the idea to something familiar.");
  await click(page, "Submit answer");
  await wait(page, "Mastery after practice · 25%");
  await wait(page, "1.5 / 2");
  await capture(page, "mastery-feedback", device);
  await click(page, "Next prompt");
  await wait(page, "Prompt 3 of 4");
  await wait(page, "2 answered · 2 remaining");
  await capture(page, "session-progress", device);
  await answer(page).fill("Repeat every hour.");
  await click(page, "Submit answer");
  await wait(page, "Incorrect");
  await click(page, "Next prompt");
  await wait(page, "Prompt 4 of 4");
  await answer(page).fill("Mix different kinds of problems.");
  await click(page, "Submit answer");
  await wait(page, "Mastery after practice · not yet assessed");
  await click(page, "View summary");
  await wait(page, "Session complete");
  await wait(page, "2.5 / 4");
  await capture(page, "summary", device);
}

async function live(page, url, device) {
  failure = 503;
  let release;
  hold = new Promise(resolve => { release = resolve; });
  try {
    await page.goto(url);
    await page.locator('[data-testid="stMain"] [aria-busy="true"]').first().waitFor();
    await capture(page, "loading", device);
  } finally {
    hold = null;
    release();
  }
  await wait(page, "HTTP 503");
  await capture(page, "error", device);
  for (const status of [404, 501, "transport"]) {
    failure = status;
    await click(page, "Try again");
    await wait(page, status === "transport" ? "could not be reached" : "HTTP " + status);
    assert.equal(await answer(page).count(), 0);
    assert.doesNotMatch(await page.locator("body").innerText(), /Development data|What is active recall/);
  }
  failure = null;
  rejectAnswer = true;
  await click(page, "Try again");
  await wait(page, "Browser test question");
  await answer(page).fill("Retry me");
  await click(page, "Submit answer");
  await wait(page, "HTTP 501");
  await wait(page, "0 answered · 1 remaining");
  assert.equal(await answer(page).inputValue(), "Retry me");
  assert.doesNotMatch(await page.locator("body").innerText(), /Development data|Browser test reference/);
  rejectAnswer = false;
  await click(page, "Submit answer");
  await wait(page, "Mastery after practice · not yet assessed");
  await wait(page, "Browser test reference");
  await wait(page, "1 answered · 0 remaining");
  console.log("PASS live read failures, submission failure and retry", device);
}

(async () => {
  await mkdir(output, { recursive: true });
  const base = await listen(api);
  const browser = await chromium.launch({ executablePath, headless: true });
  try {
    console.log("Chromium", browser.version());
    for (const mode of ["sample", "empty", null]) {
      const url = await start(mode, base);
      for (const [device, [width, height]] of Object.entries(sizes)) {
        const page = await browser.newPage({ viewport: { width, height } });
        page.setDefaultTimeout(15000);
        try {
          if (!mode) await live(page, url, device);
          else {
            await page.goto(url);
            if (mode === "sample") await sample(page, device);
            else {
              await wait(page, "No concepts with cards yet");
              await wait(page, "Development data");
              await capture(page, "empty", device);
            }
            assert.equal(calls.length, 0, "Fixtures must not contact the API");
          }
        } catch (error) {
          console.error((await page.locator("body").innerText()).slice(-1300));
          throw error;
        } finally {
          await page.close();
        }
      }
      children.at(-1).kill();
    }
  } finally {
    await browser.close();
  }
})().catch(error => {
  console.error(error);
  process.exitCode = 1;
}).finally(() => {
  children.forEach(child => { if (!child.killed) child.kill(); });
  api.close();
  api.closeAllConnections();
});
