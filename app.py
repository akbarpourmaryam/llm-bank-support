import streamlit as st
from baseline import evaluation
from chatbot import MODEL, answer

st.set_page_config(page_title="Card support", page_icon="💬")
st.title("Card support")
st.caption(f"LLM baseline · `{MODEL}` · Local demo with no account access")
st.info("Use fictional examples only. Answers can be wrong. Never share card numbers, "
        "passwords or personal information, even if asked.")
if st.toggle("Evaluation"):
    evaluation()
    st.stop()

if st.button("New chat"):
    st.session_state.messages = []
history = st.session_state.setdefault("messages", [])
if not history:
    st.caption("Try asking “Can I dispute a pending charge on my credit card?”")
for item in history:
    st.chat_message(item["role"]).text(item["content"])

question = st.chat_input("Ask a question", max_chars=1200)
if question and question.strip():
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
