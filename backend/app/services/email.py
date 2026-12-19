"""Sending email.

- Locally: SMTP to Mailpit (port 1025, inbox at http://localhost:8025).
- Staging: Brevo's HTTPS API (day 12). Render's free web services block outbound SMTP
  ports, and HTTPS works everywhere.

Senders raise OSError (urllib's errors are OSErrors) or smtplib.SMTPException on failure;
the caller turns that into a 503 and never logs the message, which can name the recipient.
"""

import json
import smtplib
import urllib.request
from email.message import EmailMessage
from email.utils import parseaddr
from typing import Protocol

from pydantic import SecretStr

from app.core.config import Settings

BREVO_SEND_URL = "https://api.brevo.com/v3/smtp/email"
SEND_TIMEOUT_SECONDS = 10


class EmailSender(Protocol):
    def send(self, to: str, subject: str, body: str) -> None: ...


class EmailDeliveryError(OSError):
    """The provider answered, but did not accept the message."""


class SmtpEmailSender:
    def __init__(self, settings: Settings) -> None:
        self._host = settings.smtp_host
        self._port = settings.smtp_port
        self._starttls = settings.smtp_starttls
        self._from = settings.email_from

    def send(self, to: str, subject: str, body: str) -> None:
        msg = EmailMessage()
        msg["From"] = self._from
        msg["To"] = to
        msg["Subject"] = subject
        msg.set_content(body)
        with smtplib.SMTP(self._host, self._port, timeout=SEND_TIMEOUT_SECONDS) as smtp:
            if self._starttls:
                smtp.starttls()
            smtp.send_message(msg)


class BrevoEmailSender:
    """Brevo transactional email: POST /v3/smtp/email with the API key header."""

    def __init__(self, settings: Settings) -> None:
        key = settings.brevo_api_key.get_secret_value().strip() if settings.brevo_api_key else ""
        self._api_key = SecretStr(key)
        name, address = parseaddr(settings.email_from)
        self._sender = {"email": address, **({"name": name} if name else {})}

    def build_request(self, to: str, subject: str, body: str) -> urllib.request.Request:
        payload = {
            "sender": self._sender,
            "to": [{"email": to}],
            "subject": subject,
            "textContent": body,
        }
        return urllib.request.Request(
            BREVO_SEND_URL,
            data=json.dumps(payload).encode(),
            method="POST",
            headers={
                "api-key": self._api_key.get_secret_value(),
                "accept": "application/json",
                "content-type": "application/json",
            },
        )

    def send(self, to: str, subject: str, body: str) -> None:
        if not self._api_key.get_secret_value():
            raise EmailDeliveryError("BREVO_API_KEY is not set")
        request = self.build_request(to, subject, body)
        # 4xx and 5xx raise urllib.error.HTTPError, an OSError.
        with urllib.request.urlopen(request, timeout=SEND_TIMEOUT_SECONDS) as response:  # noqa: S310
            if response.status not in (200, 201, 202):
                raise EmailDeliveryError(f"Brevo answered {response.status}")


def make_sender(settings: Settings) -> EmailSender:
    if settings.email_provider == "brevo":
        return BrevoEmailSender(settings)
    return SmtpEmailSender(settings)
