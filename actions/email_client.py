import imaplib
import smtplib
import email
from email.header import decode_header
from email.mime.text import MIMEText
import os
from dotenv import load_dotenv

load_dotenv()

EMAIL_ADDRESS = os.getenv("EMAIL_ADDRESS", "")
EMAIL_APP_PASSWORD = os.getenv("EMAIL_APP_PASSWORD", "").replace(" ", "")


def _decode_str(value: str) -> str:
    if not value:
        return ""
    parts = decode_header(value)
    decoded = []
    for part, enc in parts:
        if isinstance(part, bytes):
            decoded.append(part.decode(enc or "utf-8", errors="ignore"))
        else:
            decoded.append(str(part))
    return "".join(decoded)


def get_unread_emails(limit: int = 5) -> str:
    """Fetches unread emails from Gmail Inbox (read-only, hands-free)."""
    if not EMAIL_ADDRESS or not EMAIL_APP_PASSWORD:
        return "Email credentials are missing in the .env file, Boss."

    try:
        mail = imaplib.IMAP4_SSL("imap.gmail.com")
        mail.login(EMAIL_ADDRESS, EMAIL_APP_PASSWORD)
        mail.select("inbox")

        status, messages = mail.search(None, "UNSEEN")
        if status != "OK" or not messages[0]:
            mail.logout()
            return "No unread emails right now, Boss. Your inbox is clear."

        email_ids = messages[0].split()[-limit:]
        email_ids.reverse()  # Newest first

        results = []
        for eid in email_ids:
            _, msg_data = mail.fetch(eid, "(RFC822)")
            for response_part in msg_data:
                if isinstance(response_part, tuple):
                    msg = email.message_from_bytes(response_part[1])
                    subject = _decode_str(msg.get("Subject", "No Subject"))
                    sender = _decode_str(msg.get("From", "Unknown"))
                    # Keep only sender name/email cleanly
                    if "<" in sender:
                        sender = sender.split("<")[0].strip().strip('"') or sender
                    results.append(f"From {sender}: {subject}")

        mail.logout()
        if not results:
            return "No unread emails found, Boss."
        return f"You have {len(results)} unread emails. " + ". ".join(results)

    except Exception as e:
        return f"Could not read emails, Boss. Error: {e}"


def send_email(to_email: str, subject: str, body: str) -> str:
    """Sends an email via Gmail SMTP. ONLY call after voice confirmation!"""
    if not EMAIL_ADDRESS or not EMAIL_APP_PASSWORD:
        return "Email credentials are missing in the .env file, Boss."

    try:
        msg = MIMEText(body)
        msg["From"] = EMAIL_ADDRESS
        msg["To"] = to_email
        msg["Subject"] = subject

        with smtplib.SMTP_SSL("smtp.gmail.com", 465) as server:
            server.login(EMAIL_ADDRESS, EMAIL_APP_PASSWORD)
            server.sendmail(EMAIL_ADDRESS, to_email, msg.as_string())

        return f"Email sent successfully to {to_email}, Boss."
    except Exception as e:
        return f"Failed to send email, Boss. Error: {e}"


if __name__ == "__main__":
    print(get_unread_emails(3))