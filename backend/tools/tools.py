"""The agent's four tools, backed by the real Google Calendar and Gmail APIs.

Approval policy (enforced later by the middleware, not here):
    get_available_slots    auto
    create_calendar_event  needs human approval
    create_email_draft     auto (a draft is reversible)
    send_email             needs human approval

All dates/times are in settings.timezone (PST, America/Los_Angeles). Tools return JSON strings so the
LLM and the UI can read them; Google errors are returned as {"error": ...}
instead of crashing the run, so the agent can explain what went wrong.
"""

import json
from datetime import datetime, timedelta

from langchain_core.tools import tool

from backend.config import settings
from backend.models.tool_args import DraftArgs, EventArgs, SendArgs, SlotsArgs
from backend.services.google_clients import calendar_service, gmail_service
from backend.tools.helpers import _error, _fmt, _label, _raw_message, _to_local
from backend.utils.log import tlog

SLOT_STEP_MINUTES = 30


# ---------- 1. availability (auto) ----------

@tool(args_schema=SlotsArgs)
def get_available_slots(date: str, window_start: str, window_end: str,
                        duration_minutes: int = 30) -> str:
    """Check the user's Google Calendar and list free slots of the given length
    inside a time window on one day. Read-only."""
    tlog(f"tool call: get_available_slots (auto) {date} {window_start}-{window_end}, "
         f"{duration_minutes} min")
    try:
        start = _to_local(f"{date}T{window_start}")
        end = _to_local(f"{date}T{window_end}")

        result = calendar_service().freebusy().query(body={
            "timeMin": start.isoformat(),
            "timeMax": end.isoformat(),
            "timeZone": settings.timezone,
            "items": [{"id": "primary"}],
        }).execute()
        busy = [(_to_local(b["start"]), _to_local(b["end"]))
                for b in result["calendars"]["primary"]["busy"]]

        now = datetime.now(settings.tz)
        duration = timedelta(minutes=duration_minutes)
        slots, cursor = [], start
        while cursor + duration <= end:
            slot_end = cursor + duration
            overlaps = any(b_start < slot_end and cursor < b_end for b_start, b_end in busy)
            if not overlaps and cursor >= now:
                slots.append({"start": _fmt(cursor), "end": _fmt(slot_end),
                              "label": _label(cursor, slot_end)})
            cursor += timedelta(minutes=SLOT_STEP_MINUTES)

        tlog(f"get_available_slots -> {len(slots)} free slot(s), {len(busy)} busy block(s)")
        return json.dumps({
            "date": date,
            "timezone": settings.timezone,
            "busy": [{"start": _fmt(s), "end": _fmt(e)} for s, e in busy],
            "free_slots": slots,
        })
    except Exception as exc:  # noqa: BLE001 - report any failure back to the agent
        return _error("get_available_slots", exc)


# ---------- 2. create event (needs approval) ----------

@tool(args_schema=EventArgs)
def create_calendar_event(title: str, start: str, end: str, description: str = "",
                          attendees: list[str] | None = None) -> str:
    """Create an event in the user's primary Google Calendar and invite the given
    guests. Google emails each guest a calendar invitation."""
    attendees = attendees or []
    tlog(f"tool executing: create_calendar_event '{title}' {start} -> {end}, "
         f"guests={attendees or 'none'}")
    try:
        start_dt, end_dt = _to_local(start), _to_local(end)
        if end_dt <= start_dt:
            raise ValueError("end must be after start")

        event = calendar_service().events().insert(
            calendarId="primary",
            sendUpdates="all",  # Google sends the invitation email to every guest
            body={
                "summary": title,
                "description": description,
                "start": {"dateTime": start_dt.isoformat(), "timeZone": settings.timezone},
                "end": {"dateTime": end_dt.isoformat(), "timeZone": settings.timezone},
                "attendees": [{"email": email} for email in attendees],
            },
        ).execute()

        tlog(f"event created: {event.get('htmlLink')}"
             + (f" (invitation sent to {', '.join(attendees)})" if attendees else ""))
        return json.dumps({
            "event_id": event["id"],
            "title": title,
            "start": _fmt(start_dt),
            "end": _fmt(end_dt),
            "when": _label(start_dt, end_dt),
            "attendees": attendees,
            "link": event.get("htmlLink"),
        })
    except Exception as exc:  # noqa: BLE001
        return _error("create_calendar_event", exc)


# ---------- 3. create draft (auto) ----------

@tool(args_schema=DraftArgs)
def create_email_draft(to_email: str, subject: str, body: str) -> str:
    """Create a draft email in the user's Gmail. Nothing is sent."""
    tlog(f"tool call: create_email_draft (auto) to={to_email} subject='{subject}'")
    try:
        draft = gmail_service().users().drafts().create(userId="me", body={
            "message": {"raw": _raw_message(to_email, subject, body)},
        }).execute()

        tlog(f"draft created: id={draft['id']}")
        return json.dumps({"draft_id": draft["id"], "to_email": to_email,
                           "subject": subject, "body": body})
    except Exception as exc:  # noqa: BLE001
        return _error("create_email_draft", exc)


# ---------- 4. send email (needs approval) ----------

@tool(args_schema=SendArgs)
def send_email(draft_id: str, to_email: str, subject: str, body: str) -> str:
    """Send a Gmail draft. The draft is first updated with the given subject and
    body, so the final subject and body are exactly what gets sent."""
    tlog(f"tool executing: send_email draft={draft_id} to={to_email} subject='{subject}'")
    try:
        drafts = gmail_service().users().drafts()
        drafts.update(userId="me", id=draft_id, body={
            "id": draft_id,
            "message": {"raw": _raw_message(to_email, subject, body)},
        }).execute()
        sent = drafts.send(userId="me", body={"id": draft_id}).execute()

        tlog(f"email sent: message id={sent['id']}")
        return json.dumps({"sent": True, "message_id": sent["id"], "to_email": to_email,
                           "subject": subject, "sent_folder": "https://mail.google.com/mail/u/0/#sent"})
    except Exception as exc:  # noqa: BLE001
        return _error("send_email", exc)


ALL_TOOLS = [get_available_slots, create_calendar_event, create_email_draft, send_email]
