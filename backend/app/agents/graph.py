from langgraph.graph import StateGraph, START, END
from app.agents.state import AgentState
from app.agents.supervisor import supervisor_node
from app.agents.scheme_research import scheme_research_node
from app.agents.eligibility import eligibility_node
from app.agents.document_guidance import document_guidance_node
from app.agents.explainer import explainer_node
from app.agents.validator import validator_node


def _route(state):
    return state.get("intent", "general")


def build_graph(db):
    g = StateGraph(AgentState)

    async def sr(state):
        return await scheme_research_node(state, db)

    g.add_node("supervisor", supervisor_node)
    g.add_node("scheme_research", sr)
    g.add_node("eligibility", eligibility_node)
    g.add_node("document_guidance", document_guidance_node)
    g.add_node("explainer", explainer_node)
    g.add_node("validator", validator_node)

    g.add_edge(START, "supervisor")
    g.add_conditional_edges(
        "supervisor",
        _route,
        {
            "eligibility_check": "scheme_research",
            "document_guidance": "scheme_research",
            "scheme_search": "scheme_research",
            "general": "explainer",
        },
    )
    # after research: route by intent
    def _after_research(state):
        i = state.get("intent")
        if i == "eligibility_check":
            return "eligibility"
        if i == "document_guidance":
            return "document_guidance"
        return "explainer"

    g.add_conditional_edges("scheme_research", _after_research, {
        "eligibility": "eligibility",
        "document_guidance": "document_guidance",
        "explainer": "explainer",
    })
    g.add_edge("eligibility", "explainer")
    g.add_edge("document_guidance", "explainer")
    g.add_edge("explainer", "validator")
    g.add_edge("validator", END)
    return g.compile()