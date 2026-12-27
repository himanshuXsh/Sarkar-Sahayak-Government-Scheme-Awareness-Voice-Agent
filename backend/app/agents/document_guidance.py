import os
import json
from pydantic import BaseModel, Field


class DocItem(BaseModel):
    name: str
    required: bool = True
    notes: str = ""


class DocumentChecklist(BaseModel):
    scheme_slug: str | None = None
    items: list[DocItem] = Field(default_factory=list)


async def document_guidance_node(state: dict) -> dict:
    retrieved = state.get("retrieved") or []
    ctx = "\n\n".join(f"[{r['scheme_slug']}#{r['chunk_index']}] {r['chunk']}" for r in retrieved)
    answer = ""
    docs = []
    api_key = os.getenv("GROQ_API_KEY")
    if api_key:
        try:
            from langchain_groq import ChatGroq
            from langchain_core.messages import HumanMessage
            llm = ChatGroq(model="openai/gpt-oss-20b", api_key=api_key, temperature=0.2, max_tokens=512)
            prompt = (
                "Return ONLY valid JSON: {\"scheme_slug\": str or null, \"items\": [{\"name\": str, \"required\": bool, \"notes\": str}]}. "
                "Build a document checklist from context. Max 8 items.\n\n"
                f"Context:\n{ctx}\nQuestion: {state.get('query')}"
            )
            resp = await llm.ainvoke([HumanMessage(content=prompt)])
            text = resp.content.strip()
            # strip code fences
            if text.startswith("```"):
                text = text.strip("`").split("\n", 1)[-1]
            data = json.loads(text)
            cl = DocumentChecklist(**data)
            docs = [i.model_dump() for i in cl.items]
            # explainer summary
            names = ", ".join(d["name"] for d in docs)
            answer = f"Documents needed: {names}." if docs else "No document info found."
        except Exception as e:
            answer = f"Could not generate checklist: {e}"
    citations = [{"scheme_slug": r["scheme_slug"], "chunk_index": r["chunk_index"]} for r in retrieved]
    return {"documents": docs, "answer": answer, "citations": citations}