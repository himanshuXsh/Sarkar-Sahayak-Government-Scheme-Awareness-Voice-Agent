import os


def evaluate(profile: dict, retrieved: list[dict]) -> dict:
    profile = profile or {}
    age = profile.get("age")
    income = profile.get("income")
    gender = (profile.get("gender") or "").lower()
    category = (profile.get("category") or "").lower()
    missing = []
    matched = []
    eligible = True
    if age is not None:
        if not (18 <= int(age) <= 60):
            eligible = False
            missing.append("age within 18-60")
        else:
            matched.append("age ok")
    if income is not None:
        if int(income) > 200000:
            eligible = False
            missing.append("income <= 200000")
        else:
            matched.append("income ok")
    if gender and gender not in ("any", "all"):
        matched.append(f"gender {gender} considered")
    if category:
        matched.append(f"category {category}")
    scheme_slug = retrieved[0]["scheme_slug"] if retrieved else None
    return {"eligible": eligible, "matched": matched, "missing": missing, "scheme_slug": scheme_slug}


async def eligibility_node(state: dict) -> dict:
    retrieved = state.get("retrieved") or []
    profile = state.get("profile") or {}
    result = evaluate(profile, retrieved)
    # LLM explanation
    answer = ""
    api_key = os.getenv("GROQ_API_KEY")
    if api_key:
        try:
            from langchain_groq import ChatGroq
            from langchain_core.messages import HumanMessage
            llm = ChatGroq(model="openai/gpt-oss-20b", api_key=api_key, temperature=0.2, max_tokens=256)
            ctx = "\n".join(r["chunk"] for r in retrieved)
            prompt = (
                "You are Sarkar Sahayak. In at most 3 sentences, Roman script, explain eligibility outcome. "
                f"Eligible: {result['eligible']}. Matched: {result['matched']}. Missing: {result['missing']}.\n"
                f"Context:\n{ctx}\nQuestion: {state.get('query')}"
            )
            resp = await llm.ainvoke([HumanMessage(content=prompt)])
            answer = resp.content.strip()
        except Exception as e:
            answer = f"Could not generate answer: {e}"
    citations = [{"scheme_slug": r["scheme_slug"], "chunk_index": r["chunk_index"]} for r in retrieved]
    return {"eligibility": result, "answer": answer, "citations": citations}