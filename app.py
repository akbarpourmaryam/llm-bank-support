from time import monotonic

import streamlit as st

from chatbot import MODEL, answer, api_key
from tracing import chat_metrics

st.set_page_config(page_title="Banksupport demo", page_icon="💬")
st.title("Bank support")
st.caption(f"Independent demo · Groq · `{MODEL}` · No account access")
st.info("**This demo is under development.** Don’t rely on it for financial decisions.")
st.caption("Use fictional details only. Groq receives your question and up to 10 prior messages. "
           "Langfuse receives usage and performance metrics only.")

try:
    api_key()
except RuntimeError:
    st.warning("Chat is unavailable. The app owner needs to configure the Groq API key.")
    st.stop()

if st.button("New chat"):
    st.session_state.groq_messages = []
history = st.session_state.setdefault("groq_messages", [])
if not history:
    st.caption("Try asking “Can I dispute a pending charge on my credit card?”")
for item in history:
    st.chat_message(item["role"]).text(item["content"])

question = st.chat_input("Ask a question", max_chars=1200)
if question and question.strip():
    # Keep the limit across new chats in this session. Groq enforces the shared quota.
    now = monotonic()
    recent = [t for t in st.session_state.get("requests", []) if now - t < 60]
    if len(recent) >= 5:
        st.warning("This demo allows five questions per minute per session. Please wait and retry.")
        st.stop()
    st.session_state.requests = recent + [now]

    user = {"role": "user", "content": question.strip()}
    st.chat_message("user").text(user["content"])
    try:
        with st.spinner("Generating an answer…"), chat_metrics() as metrics:
            reply = answer(history[-10:] + [user], metrics=metrics)
    except RuntimeError as error:
        st.error(str(error))
    else:
        history.extend([user, {"role": "assistant", "content": reply}])
        st.chat_message("assistant").text(reply)
