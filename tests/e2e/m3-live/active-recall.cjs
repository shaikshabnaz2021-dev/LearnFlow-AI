const assert = require("node:assert/strict");

module.exports = async ({ main, get, go, text, visible, capture }) => {
  const { items } = await get("memory/cards/due");
  assert(items.length, "Need a due prompt for Active Recall");
  await go("active_recall_coach");
  await capture("active-recall", async () => {
    await text("Card 1 of " + items.length);
    await visible(main.locator(".lf-purple-card .lf-headline"));
    const prompt = await main.locator(".lf-purple-card .lf-headline").textContent();
    assert(items.some(item => item.front_md === prompt), "Prompt missing from live due batch");
    await visible(main.locator(".st-key-coach_answer textarea"));
    await visible(main.getByRole("button", { name: /Submit answer/ }));
  });
};
