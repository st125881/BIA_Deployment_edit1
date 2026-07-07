"""
smtp_test.py
Run this LOCALLY (not on Streamlit Cloud) to test Gmail SMTP credentials
in isolation, with no Streamlit involved. This tells us whether the 535
error is a genuine Gmail authentication problem or something specific to
how secrets are being passed into the Streamlit app.

Usage:
    python smtp_test.py
Then type in your Gmail address and App Password when prompted.
The App Password will be typed with spaces stripped automatically.
"""

import smtplib
from email.mime.text import MIMEText
from getpass import getpass

host = "smtp.gmail.com"
port = 587

user = input("Gmail address: ").strip()
raw_password = getpass("App Password (paste exactly as Google showed it, spaces are OK): ")
password = raw_password.replace(" ", "")  # strip any spaces just in case

print(f"\nUsername length: {len(user)} chars")
print(f"Password length after stripping spaces: {len(password)} chars (should be 16)")

recipient = input("Send test email to (e.g. st125881@ait.asia): ").strip()

msg = MIMEText("This is a test email from smtp_test.py to verify SMTP credentials.")
msg["Subject"] = "SMTP credential test"
msg["From"] = user
msg["To"] = recipient

try:
    with smtplib.SMTP(host, port, timeout=10) as server:
        server.set_debuglevel(1)  # print the full SMTP conversation
        server.starttls()
        server.login(user, password)
        server.sendmail(user, [recipient], msg.as_string())
    print("\nSUCCESS: email sent.")
except Exception as e:
    print(f"\nFAILED: {e}")
