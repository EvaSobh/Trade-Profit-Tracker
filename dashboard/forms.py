"""Shared form plumbing: one-time save button, success message, fresh form after saving."""
import streamlit as st

from dashboard import api, texts


def flash(name: str):
    """Show (once) the success message left by the last save."""
    message = st.session_state.pop(f"{name}_msg", None)
    if message:
        # Two "$" in one text would be read as a math formula, so escape them.
        safe = message.replace("$", "\\$")
        st.toast(safe)     # pops up for a few seconds, then fades
        st.success(safe)   # stays under the title until the next action


def form_number(name: str) -> int:
    """Bumping this number gives every widget a new key, which means an empty form."""
    return st.session_state.get(f"{name}_n", 0)


def submit(label, *, name, problem, path, body, message):
    """The save button. Sends `body` to `path` once per form, then resets the form."""
    n = form_number(name)
    clicked = st.button(label, type="primary", disabled=bool(problem), use_container_width=True)
    # A late second tap arrives after the form was cleared (problem is set) or after
    # this form was already used, so it is ignored.
    if not clicked or problem or st.session_state.get(f"{name}_saved_n") == n:
        return
    st.session_state[f"{name}_saved_n"] = n
    try:
        api.post(path, body)
    except api.ApiError as e:
        st.session_state[f"{name}_saved_n"] = None
        st.error(e.message)
        return
    except Exception:
        st.session_state[f"{name}_saved_n"] = None
        st.error(texts.ERR_SERVER)
        return
    st.session_state[f"{name}_msg"] = message
    st.session_state[f"{name}_n"] = n + 1
    st.cache_data.clear()
    st.rerun()
