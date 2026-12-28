from __future__ import annotations

import asyncio
import smtplib
from dataclasses import dataclass
from email.message import EmailMessage
from typing import Protocol

from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)


@dataclass(frozen=True)
class EmailDeliveryResult:
    sent: bool


class EmailProvider(Protocol):
    async def send_password_reset(self, recipient_email: str, reset_url: str) -> EmailDeliveryResult:
        """Deliver a reset message without logging recipient or URL values."""


class NullEmailProvider:
    """Safe default: no external provider is configured and no message is sent."""

    async def send_password_reset(self, recipient_email: str, reset_url: str) -> EmailDeliveryResult:
        return EmailDeliveryResult(sent=False)


class SmtpEmailProvider:
    """Generic SMTP delivery for providers reachable from mainland China."""

    async def send_password_reset(self, recipient_email: str, reset_url: str) -> EmailDeliveryResult:
        def _send() -> None:
            message = EmailMessage()
            sender = (settings.smtp_from or settings.smtp_username or "").strip()
            message["From"] = sender
            message["To"] = recipient_email
            message["Subject"] = "Little Nonya admin password reset"
            message.set_content(
                "A password reset was requested for the Little Nonya admin account.\n\n"
                f"Open this link to choose a new password:\n{reset_url}\n\n"
                "If you did not request this, you can ignore this email.\n"
            )
            host = settings.smtp_host.strip()
            port = settings.smtp_port
            username = settings.smtp_username.strip()
            password = settings.smtp_password
            if settings.smtp_use_ssl:
                client: smtplib.SMTP = smtplib.SMTP_SSL(host, port, timeout=20)
            else:
                client = smtplib.SMTP(host, port, timeout=20)
            try:
                if settings.smtp_use_tls and not settings.smtp_use_ssl:
                    client.starttls()
                if username:
                    client.login(username, password)
                client.send_message(message)
            finally:
                client.quit()

        await asyncio.to_thread(_send)
        return EmailDeliveryResult(sent=True)


def smtp_configured() -> bool:
    return bool((settings.smtp_host or "").strip() and (settings.smtp_from or settings.smtp_username or "").strip())


def get_email_provider() -> EmailProvider:
    if smtp_configured():
        return SmtpEmailProvider()
    return NullEmailProvider()
