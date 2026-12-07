"""Approval cards: one Streamlit form per pending tool call.

Each card returns a decision for one pending tool call:
  {"type": "approve"} | {"type": "edit", "args": {...changed fields...}} | {"type": "reject"}
If the human changed a field before approving, it's sent as an "edit".
"""

import hashlib
import json
from datetime import datetime, timedelta

import streamlit as st


def _card_key(thread_id: str, index: int, item: dict) -> str:
    # New key whenever the pending call changes, so the inputs reset to the new values.
    digest = hashlib.md5(json.dumps(item["args"], sort_keys=True).encode()).hexdigest()[:8]
    return f"{thread_id}-{index}-{item['tool']}-{digest}"


def _header(icon: str, title: str) -> None:
    left, right = st.columns([4, 1], vertical_alignment="center")
    left.markdown(f"#### {icon} {title}")
    with right:
        st.badge("Pending", color="orange")


def calendar_card(thread_id: str, index: int, item: dict) -> dict | None:
    args = item["args"]
    start = datetime.fromisoformat(args["start"]).replace(tzinfo=None)
    end = datetime.fromisoformat(args["end"]).replace(tzinfo=None)

    with st.form(_card_key(thread_id, index, item), border=True):
        _header("📅", "Calendar approval")
        st.caption("Proposed calendar event")
        st.markdown(f"**{args.get('title', 'Meeting')}**")

        day = st.date_input("Date", value=start.date(), format="DD/MM/YYYY")
        c1, c2 = st.columns(2)
        new_start = c1.time_input("Start (PST)", value=start.time(), step=timedelta(minutes=15))
        new_end = c2.time_input("End (PST)", value=end.time(), step=timedelta(minutes=15))
        guests = args.get("attendees") or []
        if guests:
            st.markdown(f"**Guests:** {', '.join(guests)}")
            st.caption("Google will email each guest a calendar invitation.")
        else:
            st.caption("No guests. Only your calendar is updated.")

        b1, b2 = st.columns(2)
        approve = b1.form_submit_button("Approve & create event", type="primary", width="stretch")
        reject = b2.form_submit_button("Reject", width="stretch")

    if reject:
        return {"type": "reject"}
    if approve:
        s = datetime.combine(day, new_start)
        e = datetime.combine(day, new_end)
        if e <= s:
            st.error("End time must be after the start time.")
            return None
        if (s, e) == (start, end):
            return {"type": "approve"}
        return {"type": "edit", "args": {"start": s.strftime("%Y-%m-%dT%H:%M"),
                                         "end": e.strftime("%Y-%m-%dT%H:%M")}}
    return None


def email_card(thread_id: str, index: int, item: dict) -> dict | None:
    args = item["args"]
    with st.form(_card_key(thread_id, index, item), border=True):
        _header("✉️", "Email approval")
        st.markdown(f"**To:** {args.get('to_email', '')}")
        subject = st.text_input("Subject", value=args.get("subject", ""))
        body = st.text_area("Message", value=args.get("body", ""), height=220)

        b1, b2 = st.columns(2)
        approve = b1.form_submit_button("Approve & send", type="primary", width="stretch")
        reject = b2.form_submit_button("Reject", width="stretch")

    if reject:
        return {"type": "reject"}
    if approve:
        changed = {k: v for k, v in {"subject": subject, "body": body}.items() if v != args.get(k)}
        return {"type": "edit", "args": changed} if changed else {"type": "approve"}
    return None


def generic_card(thread_id: str, index: int, item: dict) -> dict | None:
    with st.form(_card_key(thread_id, index, item), border=True):
        _header("⚙️", f"Approve {item['tool']}?")
        st.json(item["args"])
        b1, b2 = st.columns(2)
        approve = b1.form_submit_button("Approve", type="primary", width="stretch")
        reject = b2.form_submit_button("Reject", width="stretch")
    return {"type": "approve"} if approve else {"type": "reject"} if reject else None


CARDS = {"create_calendar_event": calendar_card, "send_email": email_card}
