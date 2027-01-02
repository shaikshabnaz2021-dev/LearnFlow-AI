const assert = require("node:assert/strict");

module.exports = async ({ get, go, main, text, capture }) => {
  const topic = await get("sessions/active-topic");
  const plan = await get("plans/today");
  const activity = plan.plan_items.find(item => item.source_id === topic.source_id &&
    item.item_type !== "break" && !["skipped", "rescheduled"].includes(item.status));
  const method = (await get("recommendations")).items.find(item => item.enabled);
  assert(method, "Need an enabled learning method");
  await go("todays_learning");
  await capture("todays-learning", async () => {
    await text(topic.topic_name, main.locator(".st-key-today_topic"));
    await text(activity ? activity.title : "No activities planned", main.locator(".st-key-today_activities"));
    await text(method.title, main.locator(".st-key-today_methods"));
    await text("due across all topics", main.locator(".st-key-today_reviews"));
  });
};
