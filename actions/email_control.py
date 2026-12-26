import os
import re
import smtplib
from email.message import EmailMessage
from dotenv import load_dotenv

load_dotenv()

EMAIL_ADDRESS = os.getenv("EMAIL_ADDRESS", "").strip()
EMAIL_APP_PASSWORD = os.getenv("EMAIL_APP_PASSWORD", "").replace(" ", "").strip()

# Contact shortcuts so you can say "email Vinoth" instead of spelling the full address
EMAIL_CONTACTS = {
    "vinoth": "vinothkumar25ai@jit.ac.in",
    "vinod": "vinothkumar25ai@jit.ac.in",
    "aswin": "aswin@example.com",
    "ashwin": "aswin@example.com",
    "santhosh": "santhosh@example.com",
}

# Holds a pending email waiting for your secondary voice confirmation
_pending_email: dict | None = None


def has_pending_email() -> bool:
    return _pending_email is not None


def _send_smtp(to_email: str, subject: str, body: str) -> tuple[bool, str]:
    if not EMAIL_ADDRESS or not EMAIL_APP_PASSWORD:
        return False, "Email credentials are missing in your .env file, Boss."
    try:
        msg = EmailMessage()
        msg["From"] = EMAIL_ADDRESS
        msg["To"] = to_email
        msg["Subject"] = subject
        msg.set_content(body)

        with smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=10) as smtp:
            smtp.login(EMAIL_ADDRESS, EMAIL_APP_PASSWORD)
            smtp.send_message(msg)
        return True, f"Email successfully sent to {to_email}, Boss."
    except Exception as e:
        print(f"[Email Send Error]: {e}")
        return False, "Failed to send the email, Boss. Please check your Gmail App Password."


def handle_email_command(text: str) -> str | None:
    global _pending_email
    lower = text.lower().strip()

    # 1. Handle Secondary Voice Confirmation FIRST if an email is waiting
    if _pending_email is not None:
        if any(w in lower for w in ("yes", "confirm", "send it", "proceed", "go ahead", "ok send", "sure")):
            data = _pending_email
            _pending_email = None
            _, status = _send_smtp(data["to"], data["subject"], data["body"])
            return status
        if any(w in lower for w in ("no", "cancel", "stop", "don't send", "abort", "wait")):
            _pending_email = None
            return "Email cancelled, Boss."
        return f"I am waiting for your confirmation to send the email to {_pending_email['to']}, Boss. Say yes to send or no to cancel."

    # 2. Detect new "send email" command
    if "email" not in lower and "mail" not in lower:
        return None
    if not any(w in lower for w in ("send", "write", "compose", "draft")):
        return None

    # Extract explicit email address OR match from EMAIL_CONTACTS
    addr_match = re.search(r"[\w.\-+]+@[\w\-]+\.[\w.\-]+", text)
    to_email = addr_match.group(0) if addr_match else None

    if not to_email:
        for name, addr in EMAIL_CONTACTS.items():
            if name in lower:
                to_email = addr
                break

    if not to_email:
        return "I could not find the recipient email address, Boss. Please say the address or add it to EMAIL_CONTACTS."

    # Extract message body cleanly (handles both "send Hi message to Vinod" and "send email to Vinod saying Hi")
    body = "Hello, this is a quick update sent via V.I.C.T.O.R."
    saying_match = re.search(r"(?:saying|that|body)\s+(.+)$", text, flags=re.IGNORECASE)
    send_msg_match = re.search(r"send\s+(?:an?\s+)?(.+?)\s+(?:message\s+)?to\s+", text, flags=re.IGNORECASE)

    if saying_match:
        body = saying_match.group(1).strip(" .?!")
    elif send_msg_match:
        extracted = send_msg_match.group(1).strip(" .?!")
        if extracted.lower() not in ("email", "mail", "a mail", "an email"):
            body = extracted

    subject = "Message from Dinesh"
    subj_match = re.search(r"subject\s+(.+?)(?:\s+(?:saying|message|body)\s+|$)", text, flags=re.IGNORECASE)
    if subj_match:
        subject = subj_match.group(1).strip(" .?!")

    # Stage the email & ask for secondary voice confirmation
    _pending_email = {"to": to_email, "subject": subject, "body": body}
    return f"Ready to send an email to {to_email} saying {body}. Should I send it, Boss?"