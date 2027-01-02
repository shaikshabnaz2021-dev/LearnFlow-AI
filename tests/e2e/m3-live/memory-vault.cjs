const assert = require("node:assert/strict");

module.exports = async ({ main, get, go, text, visible, capture }) => {
  const { items } = await get("memory/cards?limit=100");
  const card = items[0];
  assert(card?.front_md && card.back_md, "Need a generated two-sided card");
  await go("memory_vault");
  const row = main.locator(".st-key-vault_card_" + card.id);
  await row.locator("summary").click();
  await capture("memory-vault", async () => {
    await visible(main.locator(".st-key-vault_search input"));
    await text(card.front_md.slice(0, 110).replace(/\s+/g, " "), row.locator("summary"));
    await text("Back", row.locator(".lf-chip"));
    await text(card.fsrs_reps + " review", row);
    await text("Weak concepts");
  });
};
