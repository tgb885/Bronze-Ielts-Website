"""Sends email. It picks the first option that is set up in .env:
1. Brevo API  - for the online website (works on free hosting)
2. Gmail      - for your own computer
3. Nothing    - prints the email in the terminal, for testing
"""
import json
import os
import smtplib
import urllib.request
from email.message import EmailMessage


def send_email(to, subject, text):
    sender = os.environ.get("MAIL_USER", "")
    if os.environ.get("BREVO_API_KEY"):
        body = {"sender": {"name": "Bronze Ielts", "email": sender},
                "to": [{"email": to}], "subject": subject, "textContent": text}
        req = urllib.request.Request(
            "https://api.brevo.com/v3/smtp/email", data=json.dumps(body).encode(),
            headers={"api-key": os.environ["BREVO_API_KEY"],
                     "content-type": "application/json", "accept": "application/json"})
        urllib.request.urlopen(req, timeout=15).close()
    elif os.environ.get("MAIL_APP_PASSWORD"):
        msg = EmailMessage()
        msg["Subject"], msg["From"], msg["To"] = subject, sender, to
        msg.set_content(text)
        with smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=15) as server:
            server.login(sender, os.environ["MAIL_APP_PASSWORD"].replace(" ", ""))
            server.send_message(msg)
    else:
        print(f"\n--- TEST EMAIL to {to} ---\n{text}\n--------------------------\n", flush=True)
