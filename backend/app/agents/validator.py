import re


def _sentence_count(text: str) -> int:
    return len([s for s in re.split(r"[.!?]+", text) if s.strip()])


def validate(state: dict) -> dict:
    answer = state.get("answer") or ""
    retrieved = state.get("retrieved") or []
    language = state.get("language")
    issues = []
    # Roman-only: no Devanagari
    if re.search(r"[ऀ-ॿ]", answer):
        issues.append("non-roman script detected")
    # citations when retrieved non-empty
    if retrieved and not (state.get("citations") or []):
        issues.append("missing citations")
    # sentence count
    if _sentence_count(answer) > 3:
        issues.append("answer exceeds 3 sentences")
    ok = len(issues) == 0
    return {"ok": ok, "issues": issues}


async def validator_node(state: dict) -> dict:
    v = validate(state)
    return {"validation": v}