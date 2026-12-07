"""The Meeting Organizer agent: LLM + 4 Google tools + human approval gate + SQLite checkpointer.

How the pause works (narration):
  * HumanInTheLoopMiddleware checks every tool call the LLM makes.
  * create_calendar_event and send_email are in `interrupt_on`, so the run PAUSES before
    they execute (LangGraph interrupt). The other two tools run immediately.
  * The SqliteSaver checkpointer saves the paused run under the conversation's thread_id.
  * The API later continues that run with Command(resume={"decisions": [...]}) on the
    same thread_id (see backend/services/thread_service.py).

The system prompt and approval policy live in backend/config/.
"""

import sqlite3
from datetime import datetime
from functools import lru_cache

from langchain.agents import create_agent
from langchain.agents.middleware import HumanInTheLoopMiddleware, dynamic_prompt
from langchain_openai import ChatOpenAI
from langgraph.checkpoint.sqlite import SqliteSaver

from backend.config import APPROVAL_POLICY, ROOT, SYSTEM_PROMPT, settings
from backend.tools import ALL_TOOLS

CHECKPOINT_DB = ROOT / "checkpoints.db"


@dynamic_prompt
def system_prompt_with_today(request) -> str:
    """Builds the system prompt on every model call so 'today'/'tomorrow' are always correct."""
    now = datetime.now(settings.tz)
    return SYSTEM_PROMPT.format(now=now.strftime("%A %d %B %Y, %H:%M"), tz=settings.timezone)


@lru_cache(maxsize=1)
def get_agent():
    """Build the agent once per process."""
    llm = ChatOpenAI(
        model=settings.model,
        api_key=settings.open_ai_provider_api_key,
        max_tokens=settings.max_tokens,
    )

    # check_same_thread=False is safe: SqliteSaver serialises access with its own lock.
    checkpointer = SqliteSaver(sqlite3.connect(CHECKPOINT_DB, check_same_thread=False))

    return create_agent(
        model=llm,
        tools=ALL_TOOLS,
        middleware=[
            system_prompt_with_today,
            HumanInTheLoopMiddleware(interrupt_on=APPROVAL_POLICY),  # batched mode (default)
        ],
        checkpointer=checkpointer,
    )
