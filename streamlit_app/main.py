"""LearnFlow AI — Streamlit entrypoint."""

import sys
from hashlib import sha256
from pathlib import Path
from time import monotonic

import streamlit as st

_APP_DIR = Path(__file__).resolve().parent
_REPO_ROOT = _APP_DIR.parent
for _path in (str(_REPO_ROOT), str(_APP_DIR)):
    if _path not in sys.path:
        sys.path.insert(0, _path)

from streamlit_app.api import TIMEOUT_MESSAGE, api_base_url, get_learner_endpoint  # noqa: E402
from streamlit_app.components.authentication import render_authentication  # noqa: E402
from streamlit_app.components.sidebar import render_sidebar  # noqa: E402
from streamlit_app.theme.styles import get_global_css  # noqa: E402

st.set_page_config(
    page_title="LearnFlow AI",
    page_icon=":material/school:",
    layout="wide",
    initial_sidebar_state="auto",
)

# Inject design system CSS once, before any page renders.
st.markdown(get_global_css(), unsafe_allow_html=True)

if "api_base_override" not in st.session_state:
    st.session_state.api_base_override = ""

if not st.session_state.get("access_token"):
    st.session_state.pop("_session_check", None)
    render_authentication()
    st.stop()

# A form submit and its result can trigger several reruns against the same
# 10/minute auth budget. Keep only a short-lived verification in this tab.
identity = (api_base_url(), sha256(st.session_state.access_token.encode()).digest())
checked, valid_until = st.session_state.get("_session_check", (None, 0))
if checked != identity or monotonic() >= valid_until:
    st.session_state.pop("_session_check", None)
    with st.spinner("Verifying your session…"):
        session = get_learner_endpoint(api_base_url(), "/auth/me")
    if session.get("status_code") == 401:
        st.session_state.pop("access_token", None)
        st.session_state.pop("refresh_token", None)
        st.session_state.pop("auth_email", None)
        st.info("Your session has expired. Please sign in again.")
        render_authentication()
        st.stop()
    if not session["ok"]:
        if session.get("error") == TIMEOUT_MESSAGE:
            st.error("Session verification timed out. Please refresh to retry.")
        else:
            st.error(
                "Couldn't verify your session with the learning service. Please refresh to retry."
            )
        st.stop()
    st.session_state._session_check = (identity, monotonic() + 15)

page = st.navigation(
    [
        st.Page(
            "app_pages/dashboard.py",
            title="Dashboard",
            icon=":material/dashboard:",
            url_path="dashboard",
            default=True,
            help="Main learning dashboard: today's topic, progress, and revision queue.",
        ),
        st.Page(
            "app_pages/todays_learning.py",
            title="Today's Learning",
            icon=":material/auto_stories:",
            url_path="todays_learning",
            help="Switch topics, start a learning session and check reviews across all topics.",
        ),
        st.Page(
            "app_pages/knowledge_bank.py",
            title="Knowledge Bank",
            icon=":material/library_books:",
            url_path="knowledge_bank",
            help=(
                "Imported learning sources with their processing status, "
                "notes count, and concepts count."
            ),
        ),
        st.Page(
            "app_pages/memory_vault.py",
            title="Memory Vault",
            icon=":material/style:",
            url_path="memory_vault",
            help="Search cards across topics and explore each concept's mastery and review history.",
        ),
        st.Page(
            "app_pages/smart_revision.py",
            title="Smart Revision",
            icon=":material/replay:",
            url_path="smart_revision",
            help="FSRS-scheduled review session: rate recall and finish the due queue.",
        ),
        st.Page(
            "app_pages/memory_coach.py",
            visibility="hidden",
            title="Memory coach",
            icon=":material/psychology:",
            url_path="memory_coach",
            help="Due review cards and spaced-repetition statistics for today.",
        ),
        st.Page(
            "app_pages/active_recall_coach.py",
            title="Active Recall Coach",
            icon=":material/psychology_alt:",
            url_path="active_recall_coach",
        ),
        st.Page(
            "app_pages/study_coach.py",
            title="AI Study Coach",
            icon=":material/school:",
            url_path="study_coach",
            help="Get advice for your active topic, review due cards and plan your pace.",
        ),
        st.Page(
            "app_pages/learning_history.py",
            title="Learning History",
            icon=":material/history:",
            url_path="learning_history",
        ),
        st.Page(
            "app_pages/memory_analytics.py",
            title="Memory Analytics",
            icon=":material/monitoring:",
            url_path="memory_analytics",
        ),
        st.Page(
            "app_pages/profile_settings.py",
            title="Profile & Settings",
            icon=":material/manage_accounts:",
            url_path="profile_settings",
        ),
        st.Page(
            "app_pages/subscription_billing.py",
            title="Subscription & Billing",
            icon=":material/credit_card:",
            url_path="subscription_billing",
            help="View your plan, usage limits and billing history.",
        ),
        # Keep secondary destinations addressable by deep links and in-app actions.
        st.Page(
            "app_pages/home.py",
            visibility="hidden",
            title="Home",
            icon=":material/home:",
            url_path="home",
            help=("Overview of LearnFlow AI and the state of the API services the app depends on."),
        ),
        st.Page(
            "app_pages/notes.py",
            visibility="hidden",
            title="Notes",
            icon=":material/notes:",
            url_path="notes",
            help="AI-generated notes from your sources with inline edit and version history.",
        ),
        st.Page(
            "app_pages/concepts.py",
            visibility="hidden",
            title="Concepts",
            icon=":material/lightbulb:",
            url_path="concepts",
            help="Extracted concepts with mastery scores and source provenance.",
        ),
        st.Page(
            "app_pages/qa.py",
            visibility="hidden",
            title="Ask",
            icon=":material/question_answer:",
            url_path="qa",
            help="Ask questions grounded in your imported sources with inline citations.",
        ),
        st.Page(
            "app_pages/system_status.py",
            visibility="hidden",
            title="System status",
            icon=":material/monitor_heart:",
            url_path="system_status",
            help=(
                "Health, readiness, and endpoint probe results for the "
                "LearnFlow AI API, with an API base URL override."
            ),
        ),
    ],
    position="sidebar",
)

# Sidebar brand header, FSRS due-card badge, and Any Topic Any Day CTA block.
# Navigation links are auto-rendered by st.navigation(position="sidebar") above.
# Each of these screens renders its own due-card counts, so the sidebar badge
# (and its extra API read) is suppressed there.
_SIDEBAR_DUE_EXEMPT = {"todays_learning", "memory_vault", "smart_revision"}
render_sidebar(show_due=page.url_path not in _SIDEBAR_DUE_EXEMPT)

# Dashboard renders its own header via render_header(); other pages keep their title.
if page.url_path not in ("", "dashboard"):
    st.title(page.title, icon=page.icon)

page.run()
