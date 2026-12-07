"""Argument schemas for the agent's tools (what the LLM sees as each tool's parameters)."""

from pydantic import BaseModel, Field


class SlotsArgs(BaseModel):
    date: str = Field(description="Day to check, format YYYY-MM-DD (PST).")
    window_start: str = Field(description="Start of the window, 24h HH:MM, e.g. '15:00'.")
    window_end: str = Field(description="End of the window, 24h HH:MM, e.g. '17:00'.")
    duration_minutes: int = Field(default=30, description="Meeting length in minutes.")


class EventArgs(BaseModel):
    title: str = Field(description="Event title, e.g. 'Business proposal discussion with Emily'.")
    start: str = Field(description="Start, format YYYY-MM-DDTHH:MM in PST.")
    end: str = Field(description="End, format YYYY-MM-DDTHH:MM in PST.")
    description: str = Field(default="", description="Optional event description.")
    attendees: list[str] = Field(
        default_factory=list,
        description="Guest email addresses exactly as the user provided them. "
                    "Never guess; ask the user if you don't have them.",
    )


class DraftArgs(BaseModel):
    to_email: str = Field(description="Recipient email address exactly as the user provided it. "
                                      "Never guess; ask the user if you don't have it.")
    subject: str = Field(description="Email subject.")
    body: str = Field(description="Plain-text email body.")


class SendArgs(BaseModel):
    draft_id: str = Field(description="Id returned by create_email_draft.")
    to_email: str = Field(description="Recipient email, same as in the draft.")
    subject: str = Field(description="Final email subject.")
    body: str = Field(description="Final plain-text email body.")
