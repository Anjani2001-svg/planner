import streamlit as st
import bcrypt

def _get_users():
    # st.secrets["USERS"] is a mapping of usernames -> {hash, role}
    return st.secrets.get("USERS", {})

def login_box():
    st.sidebar.subheader("Login")
    username = st.sidebar.text_input("Username", key="auth_user")
    password = st.sidebar.text_input("Password", type="password", key="auth_pass")

    if st.sidebar.button("Sign in"):
        users = _get_users()
        user = users.get(username)
        if not user:
            st.sidebar.error("Invalid username or password.")
            return

        stored_hash = user.get("hash", "").encode()
        ok = bcrypt.checkpw(password.encode(), stored_hash)
        if not ok:
            st.sidebar.error("Invalid username or password.")
            return

        st.session_state["auth"] = {
            "username": username,
            "role": user.get("role", "viewer"),
        }
        st.sidebar.success(f"Signed in as {username} ({st.session_state['auth']['role']})")
        st.rerun()

def logout_button():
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

def guard_admin(action_label: str = "This action"):
    """Stop non-admin users from performing admin actions."""
    if not is_admin():
        st.error(f"{action_label} requires admin access.")
        st.stop()