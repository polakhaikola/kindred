"""Sending email. Locally through Mailpit (SMTP on port 1025, inbox at :8025).

Staging and production need a real provider with TLS (day 10).
"""

import smtplib
from email.message import EmailMessage
from typing import Protocol

from app.core.config import Settings


class EmailSender(Protocol):
    def send(self, to: str, subject: str, body: str) -> None: ...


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
        with smtplib.SMTP(self._host, self._port, timeout=10) as smtp:
            if self._starttls:
                smtp.starttls()
            smtp.send_message(msg)
