import streamlit as st
import bcrypt


def _get_users():
    """
    Reads users from Streamlit Secrets.

    Expected format in Secrets:

    [USERS]
    admin = { hash = "$2b$12$....", role = "admin" }
    viewer = { hash = "$2b$12$....", role = "viewer" }
    """
    try:
        return st.secrets.get("USERS", {})
    except Exception:
        return {}


def login_box():
    st.sidebar.subheader("Login")

    username = st.sidebar.text_input("Username", key="auth_user")
    password = st.sidebar.text_input("Password", type="password", key="auth_pass")

    if st.sidebar.button("Sign in"):

        users = _get_users()

        if username not in users:
            st.sidebar.error("Invalid username or password.")
            return

        user = users[username]

        stored_hash = user.get("hash")

        # ---- SAFETY CHECKS ----
        if not stored_hash:
            st.sidebar.error("User misconfigured: missing password hash.")
            return

        if not isinstance(stored_hash, str):
            st.sidebar.error("User misconfigured: invalid hash format.")
            return

        if not stored_hash.startswith("$2"):
            st.sidebar.error("User misconfigured: invalid bcrypt hash.")
            return

        # ---- VERIFY PASSWORD ----
        try:
            password_ok = bcrypt.checkpw(
                password.encode("utf-8"),
                stored_hash.encode("utf-8")
            )
        except Exception:
            st.sidebar.error("Password verification failed (invalid hash).")
            return

        if not password_ok:
            st.sidebar.error("Invalid username or password.")
            return

        # ---- SUCCESS ----
        st.session_state["auth"] = {
            "username": username,
            "role": user.get("role", "viewer"),
        }

        st.sidebar.success(
            f"Signed in as {username} ({st.session_state['auth']['role']})"
        )

        st.rerun()


def logout_button():
    if "auth" in st.session_state:
        username = st.session_state["auth"]["username"]
        role = st.session_state["auth"]["role"]

        st.sidebar.caption(f"Signed in: {username} ({role})")

        if st.sidebar.button("Sign out"):
            st.session_state.pop("auth", None)
            st.rerun()


def require_login():
    if "auth" not in st.session_state:
        st.warning("Please sign in to continue.")
        login_box()
        st.stop()


def is_admin():
    return st.session_state.get("auth", {}).get("role") == "admin"


def guard_admin(action_label="This action"):
    if not is_admin():
        st.error(f"{action_label} requires admin access.")
        st.stop()
