"""A live, read-only FastAPI workflow with Google ADK and Gemini."""

import asyncio
import logging
import os
import time
from contextlib import asynccontextmanager

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Request
from google import genai
from google.adk.agents import Agent
from google.adk.runners import InMemoryRunner
from google.genai import errors, types
from pydantic import BaseModel, Field, field_validator

from domain import inspect_case, select_policy
from retrieval import PolicyIndex

load_dotenv()
logger = logging.getLogger("uvicorn.error")
APP_NAME = "credit_union_disputes"


@asynccontextmanager
async def lifespan(app: FastAPI):
    key = os.getenv("GOOGLE_API_KEY")
    client = genai.Client(api_key=key) if key else None
    app.state.index = PolicyIndex(client) if client else None
    try:
        yield
    finally:
        if client:
            await client.aio.aclose()
            client.close()


app = FastAPI(title="Credit Union Dispute Investigation Demo", lifespan=lifespan)


class Investigation(BaseModel):
    case_id: str = Field(min_length=1, max_length=30)
    question: str = Field(min_length=1, max_length=500)

    @field_validator("case_id", "question", mode="before")
    @classmethod
    def strip_whitespace(cls, value):
        return value.strip() if isinstance(value, str) else value


async def retry_unavailable(operation):
    for delay in (0.0, 0.5, 1.0):
        if delay:
            await asyncio.sleep(delay)
        try:
            return await operation()
        except errors.APIError as exc:
            if exc.code != 503:
                raise
            last_error = exc
    raise last_error


async def write_summary(evidence: dict, policy: dict) -> str:
    def get_verified_dispute_evidence() -> dict:
        """Return the verified synthetic ledger evidence and applicable policy."""
        return {"evidence": evidence, "policy": policy}

    agent = Agent(
        name="dispute_summary_agent",
        model=os.getenv("DISPUTE_GEMINI_MODEL", "gemini-3.5-flash-lite"),
        instruction="Call get_verified_dispute_evidence. In two sentences summarize its facts and next step. Use its source ID. Never claim a dispute was filed, a refund occurred, or a hold release date is known.",
        tools=[get_verified_dispute_evidence],
    )
    runner = InMemoryRunner(agent=agent, app_name=APP_NAME)
    session = await runner.session_service.create_session(app_name=APP_NAME, user_id="demo")
    message = types.Content(role="user", parts=[types.Part(text="Summarize this synthetic dispute.")])
    async for event in runner.run_async(user_id="demo", session_id=session.id, new_message=message):
        if event.is_final_response() and event.content:
            return "".join(part.text or "" for part in event.content.parts or []).strip()
    return ""


@app.get("/health")
async def health(request: Request):
    return {"status": "ok", "gemini_configured": request.app.state.index is not None}


@app.post("/investigations")
async def investigate(payload: Investigation, request: Request):
    start = time.perf_counter()
    evidence = inspect_case(payload.case_id.upper())
    if evidence["decision"] == "missing_evidence":
        return {**evidence, "sources": [], "message": "No synthetic transaction record found."}
    index = request.app.state.index
    if index is None:
        raise HTTPException(503, "Gemini is not configured.")
    try:
        async with asyncio.timeout(45):
            query = f"{payload.question} Ledger statuses: {', '.join(t['status'] for t in evidence['transactions'])}"
            hits = await retry_unavailable(lambda: index.search(query))
            policy = select_policy(evidence, hits)
            if policy is None:
                return {**evidence, "sources": [], "message": "No applicable policy was retrieved."}
            draft = await retry_unavailable(lambda: write_summary(evidence, policy))
    except (errors.APIError, TimeoutError) as exc:
        logger.warning("Gemini request failed type=%s code=%s", type(exc).__name__, getattr(exc, "code", None))
        raise HTTPException(503, "Gemini is unavailable for this request.") from None
    elapsed_ms = round((time.perf_counter() - start) * 1000)
    logger.info("case=%s decision=%s source=%s latency_ms=%s", evidence["case_id"], evidence["decision"], policy["source_id"], elapsed_ms)
    return {**evidence, "sources": [policy["source_id"]], "policy_guidance": policy["text"],
            "retrieval": [{"source_id": hit["source_id"], "score": hit["score"]} for hit in hits],
            "model_draft_for_review": draft or None, "latency_ms": elapsed_ms}
