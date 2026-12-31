"""Profile and study preferences."""

from hashlib import sha256
from html import escape

import streamlit as st
from pydantic import ValidationError

from streamlit_app.components.api_state import render_empty, render_error
from streamlit_app.learning import LearningError
from streamlit_app.profile import DEPTHS, TIMEZONES, Preferences, Profile, profile_api


def request_save() -> None:
    st.session_state.profile_pending = True


st.set_page_config(page_title="Profile & Settings · LearnFlow AI")
client = profile_api()
state = st.session_state
source = (
    client.base,
    client.development,
    sha256((state.get("access_token") or "").encode()).digest(),
)
if state.get("profile_source") != source:
    for key in list(state):
        if key.startswith("profile_"):
            del state[key]
    state.profile_source = source

if client.development:
    st.info("Development data · Changes stay in this session.", icon=":material/code:")
if state.pop("profile_saved", False):
    for key in ("profile_name", "profile_budget", "profile_depth", "profile_zone"):
        state.pop(key, None)
    st.toast("Changes saved", icon=":material/check_circle:")
    st.success("Your profile and study preferences have been saved.")
with st.skeleton(height=350):
    if "profile_account" not in state:
        try:
            state.profile_account = client.load()
        except LearningError as error:
            render_error(str(error), "Couldn't load your profile")
            st.button("Try again", icon=":material/refresh:")
            st.stop()
    user: Profile | None = state.profile_account
if not user:
    render_empty("No profile available.")
    st.stop()

tier = escape(user.subscription_tier.title()) if user.subscription_tier else ""
badge = f'<span class="lf-chip lf-chip-purple">{tier}</span>' if tier else ""
st.html(
    '<div class="lf-card lf-blue-card" style="display:flex;align-items:center;gap:16px;margin:0">'
    '<div style="background:var(--lf-secondary-container);color:var(--lf-primary);'
    'border-radius:50%;padding:14px;font-weight:600">'
    f'{escape(user.initials)}</div><div style="overflow-wrap:anywhere">'
    f'<div class="lf-headline">{escape(user.display_name)} '
    f"{badge}</div>"
    f'{escape(user.email)}<div class="lf-label-sm">Joined {user.created_at:%d %b %Y}</div></div></div>'
)

pending = state.pop("profile_pending", False)
with st.form("profile_editor"):
    name = st.text_input("Full name", value=user.full_name or "", max_chars=200, key="profile_name")
    st.subheader("Study preferences", icon=":material/tune:", anchor=False)
    budget_col, depth_col = st.columns(2)
    budget = budget_col.number_input(
        "Weekly study time (minutes)",
        min_value=0,
        max_value=10080,
        value=user.weekly_time_budget_minutes,
        key="profile_budget",
    )
    depth = depth_col.selectbox(
        "Preferred depth",
        DEPTHS,
        index=DEPTHS.index(user.preferred_depth),
        format_func=str.title,
        key="profile_depth",
    )
    if user.timezone not in TIMEZONES:
        st.warning("Your saved timezone is unavailable. Select a timezone before saving.")
    zone = st.selectbox("Timezone", user.zones(), key="profile_zone")
    if message := state.pop("profile_error", None):
        st.error(message)
    st.form_submit_button(
        "Saving…" if pending else "Save changes",
        type="primary",
        disabled=pending,
        width="stretch",
        icon=":material/save:",
        on_click=request_save,
    )

if pending:
    try:
        if not name.strip():
            raise ValueError("Enter your full name.")
        if zone not in TIMEZONES:
            raise ValueError("Select a timezone from the list.")
        changes = Preferences(
            full_name=name.strip(),
            weekly_time_budget_minutes=budget,
            preferred_depth=depth,
            timezone=zone,
        )
        updated = client.save(changes)
        if updated.id != user.id:
            raise LearningError("Unexpected account in response")
    except ValidationError:
        state.profile_error = "Check your name, weekly study time and preferred depth."
    except ValueError as error:
        state.profile_error = str(error)
    except LearningError as error:
        state.profile_error = f"Changes weren't saved. {error} Please try again."
    else:
        if client.development:
            state.profile_account = updated
        else:
            state.pop("profile_account", None)
        state.profile_saved = True
    st.rerun()

layout = st.grid(2, min_column_width=240)
with layout.cell(), st.container(border=True):
    st.subheader("Subscription", anchor=False, icon=":material/workspace_premium:")
    if tier:
        st.text(f"Current plan · {tier}")
    st.page_link(
        "app_pages/subscription_billing.py",
        label="View subscription",
        icon=":material/arrow_outward:",
    )
with layout.cell(), st.container(border=True):
    st.subheader("Danger zone", anchor=False, icon=":material/shield:")
    st.caption("Request a copy of your learning data.")
    if st.button("Export my data", icon=":material/download:"):
        st.toast("Coming soon")
