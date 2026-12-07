"""FastAPI service: the only thing the Streamlit app talks to.

Flow:
  POST /threads                      -> new conversation (thread_id)
  POST /threads/{id}/messages        -> run the agent until it finishes OR pauses for approval
  GET  /threads/{id}                 -> current messages / pending approval (from the checkpointer)
  POST /threads/{id}/decisions       -> send the human's decision back to the PAUSED run
                                        (Command(resume=...) on the same thread_id)

The logic behind the endpoints lives in backend/services/thread_service.py.

Run:  python -m uvicorn backend.main:app   (python -m guarantees the venv's uvicorn is used)
"""

import uuid
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from langgraph.types import Command

from backend.agent import get_agent
from backend.models.api import Decisions, ThreadCreated, ThreadState, UserMessage
from backend.services.thread_service import read_state, run_agent, to_middleware_decisions
from backend.utils.log import tlog


@asynccontextmanager
async def lifespan(app: FastAPI):
    get_agent()  # build once at startup so config errors show immediately
    yield


app = FastAPI(title="Meeting Organizer", lifespan=lifespan)


@app.post("/threads", response_model=ThreadCreated)
def create_thread():
    thread_id = uuid.uuid4().hex
    tlog("new conversation", thread_id)
    return ThreadCreated(thread_id=thread_id)


@app.get("/threads/{thread_id}", response_model=ThreadState)
def get_thread(thread_id: str):
    return read_state(thread_id)


@app.post("/threads/{thread_id}/messages", response_model=ThreadState)
def send_message(thread_id: str, body: UserMessage):
    if read_state(thread_id).status == "awaiting_approval":
        raise HTTPException(409, "This conversation is waiting for an approval decision.")

    tlog(f"user message: {body.text!r}", thread_id)
    return run_agent(thread_id, {"messages": [{"role": "user", "content": body.text}]})


@app.post("/threads/{thread_id}/decisions", response_model=ThreadState)
def send_decisions(thread_id: str, body: Decisions):
    decisions = to_middleware_decisions(thread_id, read_state(thread_id), body)
    tlog("continuing the paused run (Command(resume=...)) on the same thread_id", thread_id)
    return run_agent(thread_id, Command(resume={"decisions": decisions}))
