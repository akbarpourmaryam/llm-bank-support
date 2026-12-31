from time import monotonic

import streamlit as st

from chatbot import MODEL, answer, api_key

st.set_page_config(page_title="Card support demo", page_icon="💬")
st.title("Card support")
st.caption(f"Independent demo · Groq · `{MODEL}` · No account access")
st.info("For a real suspected unauthorized charge, contact your bank immediately. "
        "[Report fraud to Chase](https://www.chase.com/digital/resources/privacy-security/security/report-fraud)")
st.info("Use fictional examples only. Never share card numbers, passwords or personal "
        "information, even if asked. Answers can be wrong. Your question and up to "
        "10 previous messages are sent to Groq.")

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
        with st.spinner("Generating an answer…"):
            reply = answer(history[-10:] + [user])
    except RuntimeError as error:
        st.error(str(error))
    else:
        history.extend([user, {"role": "assistant", "content": reply}])
        st.chat_message("assistant").text(reply)
