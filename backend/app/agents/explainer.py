import os


async def explainer_node(state: dict) -> dict:
    retrieved = state.get("retrieved") or []
    ctx = "\n\n".join(f"[{r['scheme_slug']}#{r['chunk_index']}] {r['chunk']}" for r in retrieved)
    answer = state.get("answer") or ""
    api_key = os.getenv("GROQ_API_KEY")
    if api_key and not answer:
        try:
            from langchain_groq import ChatGroq
            from langchain_core.messages import HumanMessage
            llm = ChatGroq(model="openai/gpt-oss-20b", api_key=api_key, temperature=0.2, max_tokens=256)
            prompt = (
                "You are Sarkar Sahayak. Answer in at most 3 sentences, Roman script only. Cite scheme slugs used.\n\n"
                f"Context:\n{ctx}\n\nQuestion: {state.get('query')}"
            )
            resp = await llm.ainvoke([HumanMessage(content=prompt)])
            answer = resp.content.strip()
        except Exception as e:
            answer = f"Could not generate answer: {e}"
    citations = state.get("citations") or [{"scheme_slug": r["scheme_slug"], "chunk_index": r["chunk_index"]} for r in retrieved]
    return {"answer": answer, "citations": citations}