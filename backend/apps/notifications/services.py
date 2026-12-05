"""
`notify()` — the one place notifications are created (Phase 5).

Rules:
  * The in-app row is always created. Email is best-effort: it is
    attempted only when the user has an email address and SMTP is
    configured (EMAIL_HOST set). Any email error is logged and
    swallowed — a failed email must never fail the action that
    caused the notification.
  * `notify_once_per_day` is for the deadline command: a user gets at
    most one reminder per task per day, so a cron job cannot spam them.
"""
import logging

from django.conf import settings
from django.core.mail import send_mail
from django.utils import timezone

from .models import Notification

logger = logging.getLogger(__name__)


def notify(user, type_, title, body="", link=""):
    """Create the in-app notification, then try email (best-effort)."""
    notification = Notification.objects.create(
        user=user, type=type_, title=title, body=body, link=link
    )
    if user.email and settings.EMAIL_HOST:
        try:
            send_mail(
                subject=f"[DevSync] {title}",
                message=f"{title}\n\n{body}\n\nOpen DevSync: {link or ''}".strip(),
                from_email=settings.DEFAULT_FROM_EMAIL,
                recipient_list=[user.email],
                fail_silently=False,
            )
        except Exception:  # noqa: BLE001 - email must never break the request
            logger.warning("Failed to email notification %s to %s", notification.id, user.email)
    return notification


def notify_once_per_day(user, type_, title, body="", link=""):
    """Create the notification only if none of this type+link exists today."""
    today = timezone.now().date()
    exists = Notification.objects.filter(
        user=user, type=type_, link=link, created_at__date=today
    ).exists()
    if exists:
        return None
    return notify(user, type_, title, body=body, link=link)
