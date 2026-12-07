"""Shared helpers for the tools: time parsing/formatting, MIME building, error reporting."""

import base64
import json
from datetime import datetime
from email.message import EmailMessage

from googleapiclient.errors import HttpError

from backend.config import settings
from backend.utils.log import tlog


def _to_local(value: str) -> datetime:
    """Parse 'YYYY-MM-DDTHH:MM' (assumed local time) or a full ISO timestamp into a
    datetime in settings.timezone."""
    dt = datetime.fromisoformat(value)
    if dt.tzinfo is None:
        return dt.replace(tzinfo=settings.tz)
    return dt.astimezone(settings.tz)


def _fmt(dt: datetime) -> str:
    return dt.strftime("%Y-%m-%dT%H:%M")


def _label(start: datetime, end: datetime) -> str:
    # %Z is the time zone abbreviation of settings.timezone, e.g. PST (or PDT in summer).
    return f"{start:%a %d %b}, {start:%I:%M %p} - {end:%I:%M %p} {start:%Z}".replace(" 0", " ")


def _raw_message(to_email: str, subject: str, body: str) -> str:
    msg = EmailMessage()
    msg["To"] = to_email
    msg["Subject"] = subject
    msg.set_content(body)
    return base64.urlsafe_b64encode(msg.as_bytes()).decode()


def _error(tool_name: str, exc: Exception) -> str:
    detail = exc.reason if isinstance(exc, HttpError) else str(exc)
    tlog(f"{tool_name} FAILED: {detail}")
    return json.dumps({"error": f"{tool_name} failed: {detail}"})
