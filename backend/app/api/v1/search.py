from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.db import get_db
from app.schemas.search import SearchRequest, SearchResponse, AskRequest, AskResponse, Citation
from app.services.search import search as do_search
import os, httpx

router = APIRouter(prefix="/api/v1", tags=["search"])


@router.post("/search", response_model=SearchResponse)
async def search_endpoint(body: SearchRequest, db: AsyncSession = Depends(get_db)):
    return await do_search(db, body.query, body.top_k, body.category)


@router.post("/ask", response_model=AskResponse)
async def ask_endpoint(body: AskRequest, db: AsyncSession = Depends(get_db)):
    data = await do_search(db, body.query, 5, None)
    results = data["results"]
    context = "\n\n".join(f"[{r['scheme_slug']}#{r['chunk_index']}] {r['chunk']}" for r in results)
    citations = [{"scheme_slug": r["scheme_slug"], "chunk_index": r["chunk_index"]} for r in results]
    prompt = (
        "You are Sarkar Sahayak, a helpful assistant for Indian government schemes. "
        "Answer in at most 3 sentences, in Roman script. Cite schemes used.\n\n"
        f"Context:\n{context}\n\nQuestion: {body.query}"
    )
    answer = ""
    try:
        async with httpx.AsyncClient() as c:
            r = await c.post(
                "https://api.groq.com/openai/v1/chat/completions",
                headers={"Authorization": f"Bearer {os.getenv('GROQ_API_KEY')}"},
                json={"model": "openai/gpt-oss-20b", "messages": [{"role": "user", "content": prompt}], "max_tokens": 256},
                timeout=30,
            )
            r.raise_for_status()
            answer = r.json()["choices"][0]["message"]["content"]
    except Exception as e:
        answer = f"Could not generate answer: {e}"
    return AskResponse(answer=answer, citations=citations, language=body.language)
