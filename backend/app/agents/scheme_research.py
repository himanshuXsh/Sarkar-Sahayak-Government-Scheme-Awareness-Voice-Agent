from app.services.search import search as do_search


async def scheme_research_node(state: dict, db) -> dict:
    query = state.get("query", "")
    try:
        data = await do_search(db, query, 5, None)
        return {"retrieved": data["results"]}
    except Exception as e:
        return {"retrieved": [], "error": str(e)}