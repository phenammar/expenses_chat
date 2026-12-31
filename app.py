"""Streamlit user interface for technician expense capture."""

import json

import streamlit as st
from pydantic import ValidationError

from expense_service import append_expenses, extract_expenses, load_expenses


st.set_page_config(page_title="Technician Expenses", page_icon="🧾", layout="wide")
st.title("🧾 Technician expense chat")
st.caption("Send a message, attach receipt photos, or do both. Expenses with unclear amounts are held for clarification.")

with st.sidebar:
    st.header("Technician")
    technician = st.text_input("Name or ID", value="Technician")
    st.caption("Saved expenses are stored locally in expenses.json.")
    if st.button("Clear chat", use_container_width=True):
        st.session_state.messages = []
        st.rerun()

if "messages" not in st.session_state:
    st.session_state.messages = []
for message in st.session_state.messages:
    with st.chat_message(message["role"]):
        st.markdown(message["content"])

with st.form("expense_message", clear_on_submit=True):
    uploads = st.file_uploader("Attach receipt image(s)", type=["png", "jpg", "jpeg", "webp", "gif"], accept_multiple_files=True)
    user_text = st.text_area("Message", placeholder="Example: Paid 120 for fuel and 35 for parking", label_visibility="collapsed", height=80)
    submitted = st.form_submit_button("Send", type="primary")

if submitted:
    images = uploads or []
    if not user_text.strip() and not images:
        st.warning("Write a message or attach at least one receipt image.")
    else:
        shown = user_text.strip() or "Receipt image attached"
        if images:
            shown += "\n\n📎 " + ", ".join(image.name for image in images)
        st.session_state.messages.append({"role": "user", "content": shown})
        with st.chat_message("user"):
            st.markdown(shown)
        with st.chat_message("assistant"):
            try:
                with st.spinner("Reading your expense details…"):
                    result = extract_expenses(user_text.strip(), images)
                saved_count = append_expenses(result.expenses, user_text.strip(), technician.strip() or "Technician") if result.expenses else 0
                reply = result.summary
                if saved_count:
                    reply += f"\n\n✅ Saved {saved_count} expense{'s' if saved_count != 1 else ''}."
                if result.clarification_needed:
                    reply += "\n\n❓ " + (result.clarification_question or "Could you clarify the amount and currency for the expense?")
                st.markdown(reply)
                st.session_state.messages.append({"role": "assistant", "content": reply})
            except (ValidationError, ValueError) as exc:
                reply = f"I couldn’t validate the extracted expense, so nothing from this message was saved. Please clarify the amount/currency or try a clearer photo. Details: {exc}"
                st.error(reply)
                st.session_state.messages.append({"role": "assistant", "content": reply})
            except Exception as exc:
                reply = f"I couldn’t process this message, and it was not saved. Please try again. Details: {exc}"
                st.error(reply)
                st.session_state.messages.append({"role": "assistant", "content": reply})

st.divider()
st.header("Saved expenses")
try:
    saved = load_expenses()
    if saved:
        st.dataframe(saved, use_container_width=True, hide_index=True)
        st.download_button("Download expenses JSON", data=json.dumps(saved, ensure_ascii=False, indent=2), file_name="expenses.json", mime="application/json")
    else:
        st.info("No expenses have been saved yet.")
except RuntimeError as exc:
    st.error(str(exc))
