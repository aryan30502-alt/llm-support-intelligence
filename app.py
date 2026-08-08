"""
Bonus — Streamlit UI
A thin demo interface for non-technical TAMs and support agents.

Run with:
    streamlit run app.py
"""

import streamlit as st
import json
import os
from dotenv import load_dotenv

load_dotenv()

st.set_page_config(
    page_title="Zycus AI Support Tools",
    page_icon="🤖",
    layout="wide"
)

st.title("🤖 Zycus AI Support Tools")
st.caption("Intelligent triage and TAM account briefs — powered by Llama 3.3")

tab1, tab2 = st.tabs(["🎫 Ticket Triage", "📊 Account Brief"])

# ─── Tab 1: Ticket Triage ───
with tab1:
    st.header("Ticket Triage Agent")
    st.write("Paste a raw support ticket to get instant classification, KB match, and a draft response.")

    subject = st.text_input("Subject", placeholder="e.g. Unable to connect DataBridge Pro to Connectors")
    body = st.text_area("Ticket Body", height=200, placeholder="Paste the full ticket body here...")

    if st.button("Triage Ticket", type="primary", disabled=not (subject and body)):
        with st.spinner("Analysing ticket..."):
            try:
                from src.triage import triage_ticket
                result = triage_ticket(subject, body)

                col1, col2, col3, col4 = st.columns(4)
                urgency_color = {"P1": "🔴", "P2": "🟠", "P3": "🟡", "P4": "🟢"}
                col1.metric("Urgency", f"{urgency_color.get(result.get('urgency',''), '⚪')} {result.get('urgency', 'N/A')}")
                col2.metric("Product", result.get("product", "N/A"))
                col3.metric("Category", result.get("category", "N/A"))
                col4.metric("Responder", result.get("responder_team", "N/A"))

                st.subheader("Urgency Reasoning")
                st.info(result.get("urgency_reasoning", "N/A"))

                if result.get("kb_match"):
                    st.subheader("📚 KB Match")
                    st.success(f"**{result['kb_match']}**\n\n{result.get('kb_excerpt', '')}")

                st.subheader("✉️ Draft First Response")
                st.text_area("Copy this to send to the customer:", value=result.get("draft_response", ""), height=150)

                with st.expander("Full JSON output"):
                    st.json(result)

            except Exception as e:
                st.error(f"Error: {e}")

# ─── Tab 2: Account Brief ───
with tab2:
    st.header("TAM Account Health Summariser")
    st.write("Generate a pre-QBR account brief in seconds.")

    from src.data_loader import list_account_ids, get_account
    account_ids = list_account_ids()

    selected = st.selectbox("Select Account ID", options=account_ids)

    if selected:
        account = get_account(selected)
        if account:
            col1, col2, col3 = st.columns(3)
            col1.metric("Company", account.get("company", "N/A"))
            col2.metric("Health", account.get("health_status", "N/A"))
            col3.metric("ARR", f"${account.get('arr_usd', 0):,}")

    if st.button("Generate Brief", type="primary"):
        with st.spinner("Generating account brief..."):
            try:
                from src.tam_brief import generate_account_brief
                result = generate_account_brief(selected)

                if "error" in result:
                    st.error(result["error"])
                else:
                    st.subheader("📋 Executive Summary")
                    st.write(result.get("executive_summary", "N/A"))

                    col1, col2 = st.columns(2)

                    with col1:
                        st.subheader("⚠️ Open Risks")
                        for risk in result.get("open_risks", []):
                            sev = risk.get("severity", "")
                            icon = {"High": "🔴", "Medium": "🟠", "Low": "🟡"}.get(sev, "⚪")
                            with st.expander(f"{icon} {risk.get('risk', 'Risk')} ({sev})"):
                                st.write(risk.get("detail", ""))

                    with col2:
                        st.subheader("💬 Talking Points")
                        for i, point in enumerate(result.get("talking_points", []), 1):
                            st.write(f"**{i}.** {point}")

                    churn_signals = result.get("churn_signals", [])
                    if churn_signals:
                        st.subheader("🚨 Churn Signals")
                        for signal in churn_signals:
                            with st.expander(f"Ticket {signal.get('ticket_id', '')} — {signal.get('signal', '')}"):
                                st.write(f"*\"{signal.get('quote', '')}\"*")

                    with st.expander("Full JSON output"):
                        st.json(result)

            except Exception as e:
                st.error(f"Error: {e}")
