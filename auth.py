# auth.py
from __future__ import annotations

import time
from typing import Dict, Any, Optional

import streamlit as st
import bcrypt


# -----------------------------
# Secrets loading
# -----------------------------
def _get_users() -> Dict[str, Dict[str, Any]]:
    """
    Expected Streamlit secrets structure:

    [USERS]
    admin  = { hash = "$2b$12$...", role = "admin" }
    staff  = { hash = "$2b$12$...", role = "staff" }

    Returns: dict mapping username -> {"hash": "...", "role": "..."}
    """
    users = st.secrets.get("USERS", None)
    if users is None:
        return {}
    if isinstance(users, dict):
        # Streamlit returns nested TOML structures as dicts
        return users
    return {}


def _verify_password(password: str, stored_hash: str) -> bool:
    """
    Safely verify bcrypt password. Never raise.
    """
    if not stored_hash or not isinstance(stored_hash, str):
        return False

    # bcrypt hashes typically start with $2a$, $2b$, or $2y$
    if not stored_hash.startswith("$2"):
        return False

    try:
        return bcrypt.checkpw(
            password.encode("utf-8"),
            stored_hash.encode("utf-8"),
        )
    except Exception:
        return False


# -----------------------------
# Public helpers
# -----------------------------
def is_logged_in() -> bool:
    return bool(st.session_state.get("auth", {}).get("ok"))


def current_user() -> Optional[str]:
    if not is_logged_in():
        return None
    return st.session_state["auth"].get("user")


def current_role() -> Optional[str]:
    if not is_logged_in():
        return None
    return st.session_state["auth"].get("role")


def is_admin() -> bool:
    return current_role() == "admin"


def logout() -> None:
    st.session_state["auth"] = {"ok": False, "user": None, "role": None, "ts": None}


def logout_button(where: str = "sidebar") -> None:
    """
    Show a logout button if logged in.
    where: "sidebar" or "main"
    """
    if not is_logged_in():
        return

    label = f"Logout ({current_user()})"

    if where == "main":
        if st.button(label):
            logout()
            st.rerun()
    else:
        if st.sidebar.button(label):
            logout()
            st.rerun()


def login_box(title: str = "Sign in") -> None:
    """
    Renders a login UI in the sidebar.
    On success sets:
      st.session_state["auth"] = {"ok": True, "user": <username>, "role": <role>, "ts": <epoch>}
    """
    users = _get_users()

    st.sidebar.subheader(title)

    if not users:
        st.sidebar.error("Login is not configured: missing [USERS] in Secrets.")
        return

    username = st.sidebar.text_input("Username", key="__login_user")
    password = st.sidebar.text_input("Password", type="password", key="__login_pass")

    if st.sidebar.button("Sign in"):
        user = users.get(username)
        if not user or not isinstance(user, dict):
            st.sidebar.error("Invalid username or password.")
            return

        stored_hash = user.get("hash")
        role = user.get("role", "user")

        if not stored_hash or not isinstance(stored_hash, str) or not stored_hash.startswith("$2"):
            st.sidebar.error("Login is misconfigured (invalid bcrypt hash in Secrets).")
            return

        ok = _verify_password(password, stored_hash)
        if not ok:
            st.sidebar.error("Invalid username or password.")
            return

        st.session_state["auth"] = {
            "ok": True,
            "user": username,
            "role": role,
            "ts": int(time.time()),
        }
        st.sidebar.success("Signed in.")
        st.rerun()


def require_login() -> None:
    """
    Call this near the top of app.py.
    If not logged in, shows login and stops app execution.
    """
    if "auth" not in st.session_state:
        logout()

    if not is_logged_in():
        st.warning("Please sign in to continue.")
        login_box()
        st.stop()
