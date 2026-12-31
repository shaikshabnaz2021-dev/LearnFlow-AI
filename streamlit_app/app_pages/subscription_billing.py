"""Subscription, current usage and payment history."""

from html import escape

import streamlit as st

from streamlit_app.billing import Meter, billing_api
from streamlit_app.components.api_state import render_empty, render_error
from streamlit_app.learning import LearningError


def render_meter(meter: Meter) -> None:
    name = escape(meter.label)
    percent = meter.percent
    label = f"{meter.used} of {meter.limit} used ({round(percent, 1):g}%)"
    value = min(percent, 100)
    st.html(
        '<div class="lf-row" style="justify-content:space-between">'
        f'<span class="lf-card-title">{name}</span>'
        f'<span class="lf-mono">{label}</span></div>'
        f'<div role="progressbar" aria-label="{name}" aria-valuenow="{value:g}" '
        f'aria-valuetext="{label}" class="lf-progress-container">'
        f'<div class="lf-progress-fill lf-progress-{meter.color}" '
        f'style="width:{value:g}%"></div></div>'
    )


st.set_page_config(page_title="Subscription & Billing · LearnFlow AI")
client = billing_api()
if client.development:
    st.info("Development data · Sample billing details.", icon=":material/code:")

with st.skeleton(height=420):
    try:
        billing = client.load()
    except LearningError as error:
        render_error(str(error), "Couldn't load your billing details")
        st.button("Try again", icon=":material/refresh:")
        st.stop()

plan = billing.plan
pro = plan.tier == "pro"
layout = st.grid(2, min_column_width=310)
with layout.cell(), st.container(border=True, height="stretch"):
    action = "Ends" if plan.cancel_at_period_end else "Renews"
    renewal = (
        f"{action} on {plan.renews_at:%d %b %Y}" if plan.renews_at else "Renewal date unavailable"
    )
    features = "".join(f"<li>{escape(feature)}</li>" for feature in plan.features)
    st.html(
        '<div class="lf-headline">Current plan '
        f'<span class="lf-chip lf-chip-purple">{plan.tier.title()}</span></div>'
        f'<div class="lf-label-sm">{renewal}</div>'
        f'<ul style="margin-bottom:0;overflow-wrap:anywhere">{features}</ul>'
    )
    if st.button(
        "Downgrade to Free" if pro else "Upgrade to Pro",
        width="stretch",
        type="secondary" if pro else "primary",
        icon=":material/workspace_premium:",
    ):
        st.info("Development mode - billing disabled")

with layout.cell(), st.container(border=True, height="stretch"):
    st.subheader("Plan usage", anchor=False)
    if billing.usage:
        st.caption(f"Since {billing.usage.period_start:%d %b %Y}")
    meters = billing.meters()
    for meter in meters:
        render_meter(meter)
    if billing.usage:
        st.caption(f"API calls · {billing.usage.api_calls:,}")
    if not meters:
        render_empty("Usage details are unavailable.")

st.subheader("Billing history", icon=":material/receipt_long:", anchor=False)
if billing.history:
    st.table(
        [payment.row() for payment in billing.history],
        hide_index=True,
        border="horizontal",
        alt="Billing history with dates, descriptions, amounts and payment statuses",
    )
else:
    render_empty(
        "No billing history"
        if client.development
        else "Billing history is unavailable in development mode."
    )
