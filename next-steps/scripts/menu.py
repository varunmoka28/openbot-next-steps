"""Prepare native Next steps card arguments for callers of the legacy helper path."""

import json
import sys


def expected_surface(recipient, card):
    if recipient != "owner":
        return "none"
    if card in {"waiting", "protected"}:
        return "card"
    if card == "none":
        return "next_steps"
    raise ValueError("Confirm the card state before offering next steps.")


def check_delivery(recipient, card, surfaces):
    """Check observable event order. Preparing arguments is not delivery."""
    expected = expected_surface(recipient, card)
    if "menu" in surfaces:
        return "unexpected HTML menu"
    if expected == "none":
        return "unexpected next steps" if "next_steps" in surfaces else "ok"
    if expected == "card" and "next_steps" in surfaces:
        return "next steps alongside required card"
    if not surfaces or surfaces[-1] != expected:
        return f"missing final {expected}"
    if surfaces.count(expected) != 1:
        return f"duplicate {expected}"
    if expected == "next_steps" and ("answer" not in surfaces[:-1] or "card" in surfaces):
        return "expected an answer before the optional card alone"
    return "ok"


def render(recipient, card, drafts, scores=None, question="What would you like to do next?"):
    surface = expected_surface(recipient, card)
    if surface != "next_steps":
        return {"surface": surface}
    if not isinstance(drafts, list) or len(drafts) not in (2, 3):
        raise ValueError("Provide two or three distinct, unranked choices.")
    if any(not isinstance(s, str) or not s.strip() or len(s) > 600
           or not s.isprintable() for s in drafts):
        raise ValueError("Use brief, single-line choices.")
    labels = [draft.strip() for draft in drafts]
    if len(set(labels)) != len(labels):
        raise ValueError("Use distinct choices.")
    if not isinstance(question, str) or not question.strip():
        raise ValueError("Provide the question in the recipient's language.")
    return {"surface": surface, "tool": "openbot.ask_user", "arguments": {"questions": [{
        "id": "next-steps", "header": "Next steps", "question": question.strip(),
        "multiSelect": False, "options": [{"label": label} for label in labels],
    }]}}


if __name__ == "__main__":
    request = json.load(sys.stdin)
    if "surfaces" in request:
        result = {"delivery": check_delivery(request["recipient"], request["card"], request["surfaces"])}
    else:
        result = render(request["recipient"], request["card"], request.get("drafts", []),
                        question=request.get("question", "What would you like to do next?"))
    print(json.dumps(result, ensure_ascii=False))
