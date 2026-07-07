"""
history_log.py
Persists every login event scored by the live app to a CSV file, so it can:
  1. power the in-app "Dashboard" / history view, and
  2. be exported/refreshed into Tableau (or any BI tool) alongside the
     original batch pipeline.py output, using the same column names.

Note on persistence: Streamlit Community Cloud's local filesystem survives
for as long as the app container stays alive (it is NOT wiped between
individual user visits or when the app wakes from sleep), but it IS wiped
on a fresh redeploy (e.g. pushing new code). For anything you need to keep
long-term, download the CSV via the "Download log as CSV" button in the
app regularly, or connect the app to a Google Sheet for true persistence
(see README.md, "Persisting the live log" section).
"""

import os
import csv
from datetime import datetime, timezone

LOG_PATH = os.path.join(os.path.dirname(__file__), "artifacts", "event_log.csv")

FIELDNAMES = [
    "timestamp",
    "network_packet_size", "protocol_type", "login_attempts", "session_duration",
    "encryption_used", "ip_reputation_score", "failed_logins", "browser_type",
    "unusual_time_access",
    "risk_score", "risk_level", "recommended_action", "iso_flag", "alert_sent",
]


def append_event(event: dict, result: dict, alert_sent: bool) -> dict:
    """Append one scored event to the persistent CSV log. Returns the row written."""
    row = {
        "timestamp": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        **{k: event[k] for k in [
            "network_packet_size", "protocol_type", "login_attempts", "session_duration",
            "encryption_used", "ip_reputation_score", "failed_logins", "browser_type",
            "unusual_time_access",
        ]},
        "risk_score": result["risk_score"],
        "risk_level": result["risk_level"],
        "recommended_action": result["recommended_action"],
        "iso_flag": result["iso_flag"],
        "alert_sent": alert_sent,
    }

    file_exists = os.path.exists(LOG_PATH)
    os.makedirs(os.path.dirname(LOG_PATH), exist_ok=True)
    with open(LOG_PATH, "a", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDNAMES)
        if not file_exists:
            writer.writeheader()
        writer.writerow(row)

    return row


def load_history():
    """Return the full event log as a list of dicts (empty list if none yet)."""
    if not os.path.exists(LOG_PATH):
        return []
    with open(LOG_PATH, newline="") as f:
        return list(csv.DictReader(f))


def log_file_bytes() -> bytes:
    """Raw CSV bytes for a Streamlit download button."""
    if not os.path.exists(LOG_PATH):
        return "".join([",".join(FIELDNAMES), "\n"]).encode("utf-8")
    with open(LOG_PATH, "rb") as f:
        return f.read()
