"""Tools that must not run without a human decision, and what the human may do.

Enforced in code by HumanInTheLoopMiddleware (see backend/agent.py), so it holds
whatever the model decides.
"""

APPROVAL_POLICY = {
    "create_calendar_event": {
        "allowed_decisions": ["approve", "edit", "reject"],
        "description": "Please review the calendar event before it is created.",
    },
    "send_email": {
        "allowed_decisions": ["approve", "edit", "reject"],
        "description": "Please review the email before it is sent.",
    },
}
