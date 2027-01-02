module.exports = async ({ page, main, openSource, capture, text, visible }) => {
  const { source, row, note, concepts } = await openSource();
  await row.getByRole("tab", { name: /Concepts/ }).click();
  const concept = concepts[0];
  const detail = row.locator(".st-key-kb_" + source.id + "_concept_" + concept.id + "_btn_" + concept.id);
  await detail.getByRole("button").click();
  // Expander and button changes rerun the page. Wait for the detail panel before capture.
  await text("Source provenance", row);
  await capture("concepts", async () => {
    await text(concept.name, row);
    await text("Mastery", row);
    await text("Source provenance", row);
    await visible(detail);
  });
  await row.getByRole("tab", { name: /Notes/ }).click();
  await row.getByRole("button", { name: /View full notes/ }).click();
  await page.waitForURL("**/notes");
  await capture("notes", async () => {
    await text(source.id.slice(0, 8));
    await visible(main.locator(".st-key-notes_page_src_" + source.id + "_btn_edit_" + note.id));
    await text(note.title);
    await text("v" + note.version, main.locator(".lf-chip"));
    await visible(main.getByRole("button", { name: /Edit note/ }));
    await text("Version history");
  });
};
