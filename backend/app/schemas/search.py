from pydantic import BaseModel
from typing import Optional


class SearchRequest(BaseModel):
    query: str
    top_k: int = 5
    category: Optional[str] = None


class SearchResult(BaseModel):
    scheme_slug: str
    scheme_name: str
    chunk: str
    score: Optional[float] = None
    chunk_index: int


class SearchResponse(BaseModel):
    results: list[SearchResult]


class AskRequest(BaseModel):
    query: str
    language: Optional[str] = None


class Citation(BaseModel):
    scheme_slug: str
    chunk_index: int


class AskResponse(BaseModel):
    answer: str
    citations: list[Citation]
    language: Optional[str] = None
