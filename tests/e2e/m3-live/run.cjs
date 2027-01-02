"use strict";

// Deliberately outside the unit suite. No provisioning, fixture server or route interception.
const assert = require("node:assert/strict");
const { mkdir } = require("node:fs/promises");
const path = require("node:path");
const { chromium, request } = require(process.env.PLAYWRIGHT_CORE || "playwright-core");

const screens = [
  "dashboard", "todays-learning", "knowledge-bank", "notes-concepts",
  "memory-vault", "active-recall", "smart-revision", "analytics-history",
];
const sizes = { desktop: [1440, 960], tablet: [768, 1024], mobile: [375, 812] };
const desktop = { width: 1440, height: 960 };

function local(value) {
  const url = new URL(value);
  assert(["http:", "https:"].includes(url.protocol));
  assert(["127.0.0.1", "localhost", "[::1]"].includes(url.hostname), "Local stack only");
  assert(!url.username && !url.password && !url.search && !url.hash);
  return url.href.replace(/\/?$/, "/");
}

async function run() {
  const chosen = process.argv.slice(2);
  const targets = chosen.length ? chosen : screens;
  for (const name of targets) assert(screens.includes(name), "Unknown screen");
  const scenarios = screens.filter(name => targets.includes(name)).map(name => require("./" + name + ".cjs"));
  const { M3_EMAIL: email, M3_PASSWORD: password, M3_SOURCE_ID: sourceId } = process.env;
  assert(email && password, "Set M3_EMAIL and M3_PASSWORD for the existing local learner");
  for (const [key, value] of Object.entries(process.env)) {
    if (/^(LEARNFLOW_.*DEV_FIXTURES|DEV_FIXTURES_ENABLED)$/i.test(key)) {
      assert(!/^(1|true|yes|on|sample|empty)$/i.test(value.trim()), "Disable " + key);
    }
  }
  const site = local(process.env.M3_UI_URL || "http://127.0.0.1:8501/");
  const baseURL = local(process.env.M3_API_URL || "http://127.0.0.1:8080/api/v1/");
  const output = path.resolve(process.env.M3_CAPTURE_DIR || ".agents/tasks/m3-closure-ui/screenshots");
  const api = await request.newContext({ baseURL, timeout: 20000 });
  let browser;
  try {
    const login = await api.post("auth/login", { data: { email, password }, maxRedirects: 0 });
    assert(login.ok(), "API login failed, HTTP " + login.status());
    const { access_token: token } = await login.json();
    assert(token, "Login did not return an access token");
    const get = async route => {
      const response = await api.get(route, {
        headers: { Authorization: "Bearer " + token }, maxRedirects: 0,
      });
      assert(response.ok(), route + " returned HTTP " + response.status());
      return response.json();
    };
    const me = await get("auth/me");
    assert(me.email.toLowerCase() === email.toLowerCase(), "Wrong learner");
    browser = await chromium.launch(process.env.M3_CHROMIUM ? { executablePath: process.env.M3_CHROMIUM } : {});
    const page = await browser.newPage({ viewport: desktop, reducedMotion: "reduce" });
    page.setDefaultTimeout(30000);
    const main = page.getByTestId("stMain");
    const nav = page.getByTestId("stSidebarNav");
    const visible = locator => locator.first().waitFor({ state: "visible" });
    const text = (label, root = main) => {
      assert(String(label || "").trim(), "Missing API label");
      return visible(root === main ? root.getByText(label) : root.filter({ hasText: label }));
    };
    const go = async route => {
      if (new URL(page.url()).pathname.endsWith("/" + route)) return;
      if (await page.locator('[data-testid="stSidebar"][aria-expanded="false"]').count()) {
        await page.getByTestId("stExpandSidebarButton").click();
      }
      await nav.locator('a[href$="/' + route + '"]').click();
      await page.waitForURL("**/" + route);
      await main.evaluate(el => el.scrollTo(0, 0));
    };
    const capture = async (name, verify) => {
      await mkdir(output, { recursive: true });
      for (const [size, [width, height]] of Object.entries(sizes)) {
        await page.setViewportSize({ width, height });
        await page.mouse.move(1, 1);
        if (width < 1000 && await page.locator('[data-testid="stSidebar"][aria-expanded="true"]').count()) {
          await page.getByTestId("stSidebarCollapseButton").click();
        }
        await verify();
        await page.locator('[data-testid="stSpinner"]:visible').first().waitFor({ state: "hidden" });
        await page.evaluate(() => document.fonts.ready);
        // Streamlit scrolls the main panel independently of the document.
        await main.evaluate(el => el.scrollTo(0, 0));
        await page.waitForTimeout(450); // allow drawer transition and chart reflow
        const full = await main.evaluate(el => el.scrollHeight);
        if (full > height) await page.setViewportSize({ width, height: full + 12 });
        await verify();
        await page.waitForTimeout(300);
        assert.equal(await page.locator('[data-testid="stException"], [data-testid="stAlertContentError"]').count(), 0, name + " has an error");
        assert.equal(await main.locator('[data-testid="stAlert"], .lf-placeholder')
          .filter({ hasText: /DEV FIXTURE|Development (data|fixture)/i }).count(), 0, "Fixture data detected");
        assert(await main.evaluate(el => el.scrollWidth <= el.clientWidth + 1), name + " overflows");
        if (width < 1000) assert.equal(await page.locator('[data-testid="stSidebar"][aria-expanded="true"]').count(), 0);
        const file = name + "-" + size + ".png";
        const png = await page.screenshot({
          path: path.join(output, file), animations: "disabled",
          mask: [page.getByTestId("stSidebar").getByTestId("stCaptionContainer"),
            main.locator(".lf-avatar").locator(".."), main.locator(".lf-welcome-text strong")],
        });
        assert.equal(png.readUInt32BE(16), width);
        console.log("Captured", file);
      }
      await page.setViewportSize(desktop);
    };
    let generated;
    async function openSource() {
      if (!generated) {
        const sources = (await get("sources")).items.filter(s => s.status === "ready");
        const source = sourceId ? sources.find(s => s.id === sourceId) : sources[0];
        assert(source, "Need a ready generated source on the first Knowledge Bank page");
        const note = await get("sources/" + source.id + "/notes");
        const concepts = (await get("sources/" + source.id + "/concepts")).items;
        assert(note.id && note.source_id === source.id && note.content_md?.trim(), "Need generated notes");
        assert(concepts.length && concepts.every(c => c.source_id === source.id), "Need linked concepts");
        generated = { source, note, concepts };
      }
      await go("knowledge_bank");
      const row = main.locator(".st-key-kb_source_" + generated.source.id);
      await visible(row);
      if (!(await row.getByRole("tab", { name: /Notes/ }).isVisible())) {
        await row.locator("summary").click();
      }
      await row.getByRole("tab", { name: /Notes/ }).click();
      await visible(row.getByRole("button", { name: /View full notes/ }));
      return { ...generated, row };
    }

    await page.goto(site);
    assert.equal(new URL(page.url()).origin, new URL(site).origin);
    await page.locator(".st-key-sign_in_email input").fill(email);
    await page.locator(".st-key-sign_in_password input").fill(password);
    await page.getByRole("button", { name: "Sign in", exact: true }).click();
    await visible(nav);
    await visible(page.getByTestId("stSidebar").getByText(email, { exact: true }));
    await text("Session Preview");
    for (const scenario of scenarios) {
      await scenario({ page, main, get, go, visible, text, capture, openSource });
    }
  } finally {
    await browser?.close();
    await api.dispose();
  }
}

run().catch(error => {
  console.error(error.message);
  process.exitCode = 1;
});
