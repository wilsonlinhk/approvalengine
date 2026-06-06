import logging
import smtplib
from email.mime.text import MIMEText
from typing import Optional

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.models.notification import Notification

logger = logging.getLogger(__name__)


async def create_in_app_notification(
    db: AsyncSession,
    *,
    user_id: str,
    title: str,
    message: str,
    entity_type: Optional[str] = None,
    entity_id: Optional[int] = None,
    instance_id: Optional[int] = None,
) -> Notification:
    notification = Notification(
        user_id=user_id,
        title=title,
        message=message,
        entity_type=entity_type,
        entity_id=entity_id,
        instance_id=instance_id,
    )
    db.add(notification)
    await db.flush()
    return notification


def send_email(to: str, subject: str, body: str) -> bool:
    settings = get_settings()
    if not settings.email_enabled or not settings.smtp_host:
        logger.info("Email disabled or not configured; skipping send to %s: %s", to, subject)
        return False
    try:
        msg = MIMEText(body)
        msg["Subject"] = subject
        msg["From"] = settings.email_from
        msg["To"] = to
        with smtplib.SMTP(settings.smtp_host, settings.smtp_port) as server:
            server.starttls()
            if settings.smtp_user:
                server.login(settings.smtp_user, settings.smtp_password)
            server.send_message(msg)
        return True
    except Exception:
        logger.exception("Failed to send email to %s", to)
        return False


async def notify_user(
    db: AsyncSession,
    *,
    user_id: str,
    title: str,
    message: str,
    entity_type: Optional[str] = None,
    entity_id: Optional[int] = None,
    instance_id: Optional[int] = None,
    email: Optional[str] = None,
) -> None:
    await create_in_app_notification(
        db,
        user_id=user_id,
        title=title,
        message=message,
        entity_type=entity_type,
        entity_id=entity_id,
        instance_id=instance_id,
    )
    if email:
        send_email(email, title, message)
