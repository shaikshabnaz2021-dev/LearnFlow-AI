const assert = require("node:assert/strict");

module.exports = async ({ main, get, go, text, visible, capture }) => {
  const { items, total_due } = await get("memory/cards/due");
  assert(items.length, "Need a due review for Smart Revision");
  await go("smart_revision");
  const flip = main.locator('[class*="st-key-revision_flip_"] button');
  await visible(flip);
  const id = await flip.evaluate(button =>
    button.closest('[class*="st-key-revision_flip_"]').className.match(/st-key-revision_flip_([a-f0-9-]+)/i)[1]);
  const current = items.find(item => item.id === id);
  assert(current, "Revision card missing from live batch");
  await capture("smart-revision", async () => {
    await text(total_due + " due across all topics");
    await text(current.front_md, main);
    await visible(main.getByRole("progressbar", { name: "Session progress" }));
    await visible(main.getByRole("button", { name: /Reveal answer/ }));
  });
  await flip.click();
  await visible(main.getByRole("button", { name: /Show question/ }));
  for (const name of ["Again", "Hard", "Good", "Easy"]) {
    await visible(main.getByRole("button", { name, exact: true }));
  }
};
