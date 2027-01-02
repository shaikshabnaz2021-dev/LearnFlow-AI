const assert = require("node:assert/strict");

module.exports = async ({ get, main, text, capture, visible }) => {
  const { items } = await get("sources?limit=5");
  assert(items.length, "Need an imported source");
  const latest = items.sort((a, b) => b.created_at.localeCompare(a.created_at))[0];
  const due = await get("memory/cards/due");
  assert(due.total_due > 0, "Need a nonempty due queue");
  await capture("dashboard", async () => {
    await text(latest.title, main.locator("p.lf-display"));
    await text("Personalized Learning Plan");
    await text("Learning Progress");
    await text("Session Preview");
    const metric = main.getByTestId("stMetric").filter({ hasText: "Cards due today" });
    await visible(metric.getByText(String(due.total_due), { exact: true }));
    await visible(main.getByRole("button", { name: /Start Recall/ }));
  });
};
