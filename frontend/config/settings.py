"""Frontend settings and UI constants.

API_URL is read from the environment only (not from .env), e.g.
    API_URL=http://host:port streamlit run frontend/app.py
"""

import os

API_URL = os.getenv("API_URL", "http://localhost:8000")
TIMEOUT = 180  # seconds; an agent run includes several LLM and Google calls

# Spinner text shown while an approved action runs, per tool.
WORKING = {"create_calendar_event": "Creating the event…", "send_email": "Sending the email…"}
