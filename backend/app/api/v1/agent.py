from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from pydantic import BaseModel
from typing import Optional, Any
from app.core.db import get_db
from app.agents.graph import build_graph

router = APIRouter(prefix="/api/v1", tags=["agent"])


class AgentRequest(BaseModel):
    query: str
    language: Optional[str] = None
    profile: Optional[dict] = None


class AgentResponse(BaseModel):
    answer: str
    intent: str
    citations: list[dict] = []
    eligibility: Optional[dict] = None
    documents: Optional[list[dict]] = None
    validation: Optional[dict] = None


@router.post("/agent", response_model=AgentResponse)
async def agent_endpoint(body: AgentRequest, db: AsyncSession = Depends(get_db)):
    graph = build_graph(db)
    init = {"query": body.query, "language": body.language, "profile": body.profile or {}}
    result = await graph.ainvoke(init)
    return AgentResponse(
        answer=result.get("answer", ""),
        intent=result.get("intent", "general"),
        citations=result.get("citations", []),
        eligibility=result.get("eligibility"),
        documents=result.get("documents"),
        validation=result.get("validation"),
    )