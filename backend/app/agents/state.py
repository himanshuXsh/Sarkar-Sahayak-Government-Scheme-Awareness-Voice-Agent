from typing import TypedDict


class AgentState(TypedDict, total=False):
    query: str
    language: str | None
    intent: str
    profile: dict
    retrieved: list[dict]
    eligibility: dict
    documents: list[dict]
    answer: str
    citations: list[dict]
    validation: dict
    error: str | None