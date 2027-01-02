const assert = require("node:assert/strict");

module.exports = async ({ main, get, go, text, visible, capture, page }) => {
  const stats = await get("analytics/memory/cards/stats");
  assert(stats.total > 0, "Need cards for analytics");
  await go("memory_analytics");
  await capture("memory-analytics", async () => {
    const total = main.getByTestId("stMetric").filter({ hasText: "Total cards" });
    await visible(total.getByText(String(stats.total), { exact: true }));
    await text("Card states");
    await text("Mastery by topic");
    await visible(main.getByTestId("stDataFrame"));
  });
  const history = await get("analytics/sessions/history?limit=20&offset=0");
  assert(history.items.length, "Need a persisted review for Learning History");
  await go("learning_history");
  await text("of " + history.total + " sessions");
  // Dataframes draw to canvas. Verify an actual DB label through the topic filter.
  const filter = main.locator(".st-key-history_topic");
  await filter.getByRole("combobox").click();
  const topic = history.items[0].topic_name;
  await filter.getByRole("combobox").fill(topic);
  await page.getByRole("option", { name: topic, exact: true }).click();
  await capture("learning-history", async () => {
    await text(topic, filter);
    await text("Current streak");
    await text("Session history");
    await visible(main.getByTestId("stDataFrame"));
  });
};
