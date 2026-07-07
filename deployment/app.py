"""
app.py
Deployment UI for Intelligent Login Risk Assessment (BI + DSS project).
Run with:
    streamlit run app.py

Flow:
  1. User enters/submits a login event's features (as if this came from
     a live authentication system).
  2. RiskEngine scores it with the trained Isolation Forest pipeline
     (same logic as pipeline.py, applied to one event).
  3. DSS logic maps the risk level to a system action:
        Low       -> Allow Login
        Medium    -> Require MFA
        High      -> Additional Verification
        Critical  -> Block Login & Send Security Alert (emails st125881@ait.asia)
"""

import streamlit as st
import pandas as pd
from risk_engine import RiskEngine
from alert import send_alert
from history_log import append_event, load_history, log_file_bytes

st.set_page_config(page_title="Login Risk DSS", page_icon="\U0001F510", layout="centered")

st.title("Intelligent Login Risk Assessment")
st.caption("BI + DSS deployment - Isolation Forest anomaly detection with automated decisioning")


@st.cache_resource
def load_engine():
    return RiskEngine()


engine = load_engine()

RISK_COLORS = {
    "Low": "#2e7d32",
    "Medium": "#f9a825",
    "High": "#ef6c00",
    "Critical": "#c62828",
}

with st.form("login_event_form"):
    st.subheader("Login Event Details")

    col1, col2 = st.columns(2)
    with col1:
        protocol_type = st.selectbox("Protocol type", engine.category_options["protocol_type"])
        encryption_used = st.selectbox("Encryption used", engine.category_options["encryption_used"])
        browser_type = st.selectbox("Browser type", engine.category_options["browser_type"])
        unusual_time_access = st.selectbox("Unusual time access", ["No", "Yes"])

    with col2:
        network_packet_size = st.number_input("Network packet size", min_value=0, value=500)
        login_attempts = st.number_input("Login attempts", min_value=0, value=3)
        failed_logins = st.number_input("Failed logins", min_value=0, value=1)
        session_duration = st.number_input("Session duration (seconds)", min_value=0.0, value=300.0)
        ip_reputation_score = st.slider("IP reputation score (0 = trusted, 1 = malicious)", 0.0, 1.0, 0.3)

    submitted = st.form_submit_button("Evaluate Login")

if submitted:
    event = {
        "network_packet_size": network_packet_size,
        "protocol_type": protocol_type,
        "login_attempts": login_attempts,
        "session_duration": session_duration,
        "encryption_used": encryption_used,
        "ip_reputation_score": ip_reputation_score,
        "failed_logins": failed_logins,
        "browser_type": browser_type,
        "unusual_time_access": 1 if unusual_time_access == "Yes" else 0,
    }

    try:
        result = engine.score(event)
    except ValueError as e:
        st.error(str(e))
        st.stop()

    color = RISK_COLORS[result["risk_level"]]

    st.markdown("---")
    st.subheader("Result")

    m1, m2 = st.columns(2)
    m1.metric("Risk Score", f"{result['risk_score']} / 100")
    m2.markdown(
        f"<div style='padding:0.6em;border-radius:0.4em;background:{color};"
        f"color:white;text-align:center;font-weight:bold;'>{result['risk_level']} Risk</div>",
        unsafe_allow_html=True,
    )

    st.markdown(f"**Recommended DSS action:** {result['recommended_action']}")

    if result["risk_level"] == "Low":
        st.success("Login allowed. No further action required.")
    elif result["risk_level"] == "Medium":
        st.warning("Multi-Factor Authentication (MFA) requested before granting access.")
    elif result["risk_level"] == "High":
        st.warning("Additional identity verification required (e.g. security questions, callback verification).")
    alert_sent = False
    if result["risk_level"] == "Critical":
        st.error("Login blocked. Security team is being notified.")
        alert_result = send_alert(event, result)
        alert_sent = alert_result["sent"]
        if alert_result["sent"]:
            st.info(alert_result["detail"])
        else:
            st.warning(alert_result["detail"])

    append_event(event, result, alert_sent)

    with st.expander("Raw event + model output"):
        st.json({"event": event, "result": result})

# ---------------------------------------------------------------------------
# DASHBOARD - live history of every evaluated login, for the in-app view
# and as an export feed into Tableau / any BI tool
# ---------------------------------------------------------------------------
st.markdown("---")
st.header("Dashboard")

history = load_history()

if not history:
    st.caption("No logins evaluated yet this session. Submit one above to start building the log.")
else:
    hist_df = pd.DataFrame(history)
    hist_df["risk_score"] = hist_df["risk_score"].astype(float)
    hist_df["alert_sent"] = hist_df["alert_sent"].astype(str)

    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Total evaluated", len(hist_df))
    m2.metric("Avg risk score", f"{hist_df['risk_score'].mean():.1f}")
    m3.metric("Critical count", int((hist_df["risk_level"] == "Critical").sum()))
    m4.metric("Alerts emailed", int((hist_df["alert_sent"] == "True").sum()))

    st.subheader("Risk level distribution")
    risk_order = ["Low", "Medium", "High", "Critical"]
    dist = hist_df["risk_level"].value_counts().reindex(risk_order, fill_value=0)
    st.bar_chart(dist)

    st.subheader("Event log")
    st.dataframe(
        hist_df[[
            "timestamp", "risk_score", "risk_level", "recommended_action",
            "alert_sent", "protocol_type", "encryption_used", "browser_type",
            "login_attempts", "failed_logins", "ip_reputation_score",
        ]].sort_values("timestamp", ascending=False),
        use_container_width=True,
        hide_index=True,
    )

    st.download_button(
        label="Download log as CSV (for Tableau / BI refresh)",
        data=log_file_bytes(),
        file_name="live_login_events.csv",
        mime="text/csv",
    )
    st.caption(
        "Import this CSV into Tableau alongside (or in place of) scored_data.csv "
        "to bring live-scored logins into your existing BI dashboard."
    )
