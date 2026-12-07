"""Reading and running agent threads: the logic behind the FastAPI endpoints.

The thread_id is the key the checkpointer uses to save and find a conversation's run.
"""

import json

from fastapi import HTTPException
from langchain_core.messages import AIMessage, HumanMessage

from backend.agent import get_agent
from backend.models.api import ChatMessage, Decisions, PendingAction, ThreadState
from backend.utils.log import tlog


def _config(thread_id: str) -> dict:
    # The thread_id is the key the checkpointer uses to save and find this conversation's run.
    return {"configurable": {"thread_id": thread_id}}


def _text(content) -> str:
    if isinstance(content, str):
        return content
    return "".join(p.get("text", "") for p in content if isinstance(p, dict))


def read_state(thread_id: str) -> ThreadState:
    """Read the saved state of a thread from the checkpointer."""
    snapshot = get_agent().get_state(_config(thread_id))

    messages = []
    for m in snapshot.values.get("messages", []) if snapshot.values else []:
        if isinstance(m, HumanMessage):
            messages.append(ChatMessage(role="user", content=_text(m.content)))
        elif isinstance(m, AIMessage) and _text(m.content).strip():
            messages.append(ChatMessage(role="assistant", content=_text(m.content)))

    # Batched approval mode (HumanInTheLoopMiddleware default): one interrupt whose value lists every gated tool call.
    pending = []
    for intr in snapshot.interrupts:
        request = intr.value
        allowed = {c["action_name"]: c["allowed_decisions"] for c in request["review_configs"]}
        for action in request["action_requests"]:
            pending.append(PendingAction(
                tool=action["name"],
                args=action["args"],
                description=action.get("description", ""),
                allowed_decisions=allowed.get(action["name"], []),
            ))

    return ThreadState(
        thread_id=thread_id,
        status="awaiting_approval" if pending else "completed",
        messages=messages,
        pending=pending,
    )


def run_agent(thread_id: str, agent_input) -> ThreadState:
    """Run the agent until it completes or pauses, then report the saved state."""
    try:
        get_agent().invoke(agent_input, _config(thread_id))
    except Exception as exc:  # LLM / network errors
        tlog(f"run FAILED: {exc}", thread_id)
        raise HTTPException(status_code=502, detail=f"Agent run failed: {exc}") from exc

    state = read_state(thread_id)
    if state.status == "awaiting_approval":
        for p in state.pending:
            tlog(f"PAUSED before {p.tool}, waiting for human. args={json.dumps(p.args)}", thread_id)
        tlog("checkpoint saved; run is parked until a decision arrives", thread_id)
    else:
        last = state.messages[-1].content if state.messages else ""
        tlog(f"run completed. reply: {last[:120]!r}", thread_id)
    return state


def to_middleware_decisions(thread_id: str, state: ThreadState, body: Decisions) -> list[dict]:
    """Validate the card decisions and translate them into the middleware's format,
    one per pending tool call."""
    if state.status != "awaiting_approval":
        raise HTTPException(409, "This conversation is not waiting for a decision.")
    if len(body.decisions) != len(state.pending):
        raise HTTPException(422, f"Expected {len(state.pending)} decision(s), "
                                 f"got {len(body.decisions)}.")

    decisions = []
    for pending, d in zip(state.pending, body.decisions):
        if d.type not in pending.allowed_decisions:
            raise HTTPException(422, f"'{d.type}' is not allowed for {pending.tool}.")

        if d.type == "approve":
            decisions.append({"type": "approve"})
            tlog(f"decision received: APPROVE {pending.tool}", thread_id)
        elif d.type == "edit":
            # The tool name is taken from the pending call, so an edit can only change args.
            args = {**pending.args, **d.args}
            decisions.append({"type": "edit", "edited_action": {"name": pending.tool, "args": args}})
            tlog(f"decision received: EDIT {pending.tool} -> {json.dumps(d.args)}", thread_id)
        else:
            reject = {"type": "reject"}
            if d.message:
                reject["message"] = d.message
            decisions.append(reject)
            tlog(f"decision received: REJECT {pending.tool}", thread_id)
    return decisions
