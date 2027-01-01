"""Sign-in and account creation for the Streamlit client."""

from __future__ import annotations

import streamlit as st

from streamlit_app.api import TIMEOUT_MESSAGE, api_base_url, post_endpoint


def _show_auth_error(result: dict, action: str) -> None:
    status = result.get("status_code")
    if result.get("error") == TIMEOUT_MESSAGE:
        st.error("The authentication request timed out. Please try again.")
    elif status is None:
        st.error("Could not connect to the authentication service. Please try again.")
    elif status == 401:
        st.error("Email or password is incorrect.")
    elif status == 409:
        st.error("An account with this email already exists. Sign in instead.")
    elif status == 422:
        st.error("Check your email and password. Passwords must be at least 8 characters.")
    elif status == 503:
        st.error("Authentication is not configured for this environment.")
    else:
        st.error(f"Could not {action} (HTTP {status}). Please try again.")


def _save_session(result: dict, email: str) -> None:
    data = result["data"]
    if (
        not isinstance(data, dict)
        or not isinstance(data.get("access_token"), str)
        or not data["access_token"].strip()
    ):
        st.error("The authentication service returned an invalid response. Please try again.")
        return
    st.session_state.access_token = data["access_token"]
    st.session_state.refresh_token = data.get("refresh_token") or ""
    st.session_state.auth_email = email
    st.rerun()


def render_authentication() -> None:
    """Render sign-in and account creation forms."""
    st.title("Welcome to LearnFlow AI")
    st.caption("Sign in to continue, or create an account to start learning.")

    sign_in, create_account = st.tabs(["Sign in", "Create account"])
    with sign_in:
        with st.form("learnflow_sign_in"):
            email = st.text_input("Email", key="sign_in_email")
            password = st.text_input("Password", type="password", key="sign_in_password")
            submitted = st.form_submit_button("Sign in", type="primary", width="stretch")
        if submitted:
            result = post_endpoint(
                api_base_url(),
                "/auth/login",
                {"email": email.strip(), "password": password},
            )
            if result["ok"]:
                _save_session(result, email.strip())
            else:
                _show_auth_error(result, "sign in")

    with create_account:
        with st.form("learnflow_create_account"):
            name = st.text_input("Name", max_chars=200, key="create_account_name")
            email = st.text_input("Email", key="create_account_email")
            password = st.text_input("Password", type="password", key="create_account_password")
            confirmation = st.text_input(
                "Confirm password", type="password", key="create_account_password_confirm"
            )
            submitted = st.form_submit_button("Create account", type="primary", width="stretch")
        if submitted:
            if password != confirmation:
                st.error("Passwords do not match.")
            elif len(password) < 8:
                st.error("Password must be at least 8 characters.")
            else:
                result = post_endpoint(
                    api_base_url(),
                    "/auth/signup",
                    {
                        "email": email.strip(),
                        "password": password,
                        "full_name": name.strip() or None,
                    },
                )
                if result["ok"]:
                    _save_session(result, email.strip())
                else:
                    _show_auth_error(result, "create your account")
