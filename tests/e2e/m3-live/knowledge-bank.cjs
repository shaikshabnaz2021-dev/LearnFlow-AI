module.exports = async ({ openSource, capture, text, visible }) => {
  const { source, row, note } = await openSource();
  await capture("knowledge-bank", async () => {
    await text(source.title, row.locator("summary"));
    await text(source.status, row.locator(".lf-chip"));
    await text(source.id.slice(0, 8), row);
    await text("v" + note.version, row);
    await visible(row.getByRole("button", { name: /View full notes/ }));
  });
};
