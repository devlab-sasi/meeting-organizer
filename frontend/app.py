"""Meeting Organizer: Streamlit chat UI.

Run:  streamlit run frontend/app.py   (with the API already running)

The conversation's thread_id lives in the URL (?thread=...), so a page refresh
reloads the same conversation (including a pending approval) from the API.
"""

import streamlit as st

from components.cards import CARDS, generic_card
from config.settings import WORKING
from services import api

st.set_page_config(page_title="Personal Assistant", page_icon="📅", layout="centered")


# ---------- conversation state ----------

def current_state() -> dict:
    """Load this conversation from the API, creating a new one if needed."""
    thread_id = st.query_params.get("thread")
    if not thread_id:
        thread_id = api.create_thread()["thread_id"]
        st.query_params["thread"] = thread_id
    return api.get_thread(thread_id)


def new_conversation() -> None:
    st.query_params.clear()


# ---------- header ----------

title_col, button_col = st.columns([4, 1], vertical_alignment="bottom")
with title_col:
    st.title("📅 Personal Assistant")
    st.caption("Connected to your Google Calendar and Gmail")
with button_col:
    st.button("New chat", on_click=new_conversation, width="stretch")

try:
    state = current_state()
except api.ApiError as exc:
    st.error(str(exc))
    st.stop()

thread_id = state["thread_id"]


# ---------- messages ----------

if not state["messages"]:
    with st.chat_message("assistant"):
        st.markdown(
            "Hi! I can check your availability, block time in your calendar and "
            "email people about it. What would you like to schedule?"
        )

for msg in state["messages"]:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])


# ---------- approval cards (see components/cards.py) ----------

awaiting = state["status"] == "awaiting_approval"
if awaiting:
    pending = state["pending"]
    # Decisions are collected per card and sent together, in order (usually just one card).
    store_key = f"decisions-{thread_id}-{len(state['messages'])}"
    decided = st.session_state.setdefault(store_key, {})

    with st.chat_message("assistant"):
        for i, item in enumerate(pending):
            if i in decided:
                st.caption(f"Decision recorded for {item['tool']}.")
                continue
            decision = CARDS.get(item["tool"], generic_card)(thread_id, i, item)
            if decision:
                decided[i] = decision

        if len(decided) == len(pending):
            label = WORKING.get(pending[0]["tool"], "Working on it…")
            if all(d["type"] == "reject" for d in decided.values()):
                label = "Letting the assistant know…"
            with st.spinner(label):
                try:
                    api.send_decisions(thread_id, [decided[i] for i in range(len(pending))])
                except api.ApiError as exc:
                    st.error(str(exc))
                    st.session_state.pop(store_key, None)
                    st.stop()
            st.session_state.pop(store_key, None)
            st.rerun()


# ---------- input ----------

prompt = st.chat_input(
    "Waiting for your approval above…" if awaiting else "Ask me to schedule a meeting…",
    disabled=awaiting,
)

if prompt:
    with st.chat_message("user"):
        st.markdown(prompt)
    with st.chat_message("assistant"):
        with st.spinner("Working on it…"):
            try:
                api.send_message(thread_id, prompt)
            except api.ApiError as exc:
                st.error(str(exc))
                st.stop()
    st.rerun()
