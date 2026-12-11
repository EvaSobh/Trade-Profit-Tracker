import streamlit as st

from dashboard import texts


def make(title: str):
    def render():
        st.title(title)
        st.info(texts.COMING_SOON)
        st.page_link("views/home.py", label=f"⬅ {texts.BACK_HOME}")
    return render