from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol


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


def get_email_provider() -> EmailProvider:
    return NullEmailProvider()
