import logging
import smtplib
import ssl
from email.message import EmailMessage

from app.models import ContactRequest
from app.settings import settings

logger = logging.getLogger(__name__)


def send_account_link(email: str, subject: str, path: str, token: str) -> bool:
    if not settings.smtp_host or not settings.smtp_sender:
        return False
    base_url = getattr(settings, "public_app_url", "http://localhost:3000").rstrip("/")
    message = EmailMessage()
    message["Subject"] = subject
    message["From"] = settings.smtp_sender
    message["To"] = email
    message.set_content(f"Open this RupeeSutra link to continue: {base_url}/{path}?token={token}\n\nIf you did not request this, you can ignore this email.")
    try:
        with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=12) as client:
            client.ehlo()
            if settings.smtp_starttls:
                client.starttls(context=ssl.create_default_context())
                client.ehlo()
            if settings.smtp_username:
                client.login(settings.smtp_username, settings.smtp_password)
            client.send_message(message)
        return True
    except Exception:
        logger.exception("Account email delivery failed")
        return False


def send_contact_notification(lead: ContactRequest) -> str:
    if not settings.smtp_host or not settings.smtp_sender or not settings.contact_recipient:
        return "recorded"
    message = EmailMessage()
    message["Subject"] = "New RupeeSutra website enquiry"
    message["From"] = settings.smtp_sender
    message["To"] = settings.contact_recipient
    message["Reply-To"] = lead.email
    message.set_content(
        f"Name: {lead.name}\nEmail: {lead.email}\nCompany: {lead.company}\n\n{lead.message}"
    )
    try:
        with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=12) as client:
            client.ehlo()
            if settings.smtp_starttls:
                client.starttls(context=ssl.create_default_context())
                client.ehlo()
            if settings.smtp_username:
                client.login(settings.smtp_username, settings.smtp_password)
            client.send_message(message)
        return "sent"
    except Exception:
        logger.exception("Contact enquiry notification failed", extra={"lead_id": lead.id})
        return "recorded"
