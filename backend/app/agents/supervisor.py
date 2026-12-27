import os
import re


INTENTS = ["scheme_search", "eligibility_check", "document_guidance", "general"]

_ELIGIBILITY_KW = ["eligible", "eligibility", "qualify", "qualifies", "criteria", "age", "income", "can i get", "am i eligible", "patra"]
_DOC_KW = ["document", "documents", "checklist", "papers", "proof", "id proof", "dastavez"]


def _heuristic(query: str) -> str:
    q = query.lower()
    if any(k in q for k in _ELIGIBILITY_KW):
        return "eligibility_check"
    if any(k in q for k in _DOC_KW):
        return "document_guidance"
    if re.search(r"\b(scheme|yojana|sarkari)\b", q):
        return "scheme_search"
    return "general"


async def supervisor_node(state: dict) -> dict:
    query = state.get("query", "")
    intent = _heuristic(query)
    # Try LLM classification if key present
    api_key = os.getenv("GROQ_API_KEY")
    if api_key:
        try:
            from langchain_groq import ChatGroq
            from langchain_core.messages import HumanMessage
            llm = ChatGroq(model="openai/gpt-oss-20b", api_key=api_key, temperature=0)
            prompt = (
                "Classify the user query into exactly one of: scheme_search, eligibility_check, "
                "document_guidance, general. Reply with only the label.\n\nQuery: " + query
            )
            resp = await llm.ainvoke([HumanMessage(content=prompt)])
            label = resp.content.strip().lower()
            if label in INTENTS:
                intent = label
        except Exception:
            pass
    return {"intent": intent}