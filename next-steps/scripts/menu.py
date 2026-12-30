"""Build a ranked native card or verify the actual delivery against its local receipt."""

from pathlib import Path
import json
import runpy
import sys

# Load the sibling by absolute path even when invoked with python -I.
ranking = runpy.run_path(str(Path(__file__).with_name("rank.py")))


def expected_surface(recipient, card):
    if recipient != "owner":
        return "none"
    if card in {"waiting", "protected"}:
        return "card"
    if card == "none":
        return "next_steps"
    raise ValueError("Confirm the card state before offering next steps.")


def check_delivery(recipient, card, surfaces, *, card_id=None, picker=None):
    """Check observable event order. Preparing arguments is not delivery."""
    expected = expected_surface(recipient, card)
    if not isinstance(surfaces, list):
        return "supply the observed surfaces"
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
    if expected == "next_steps" and surfaces != ["answer", "next_steps"]:
        return "expected an answer before the optional card alone"
    if expected == "next_steps" and not ranking["verify_picker"](card_id, picker):
        return "missing or mismatched Jev ranking or fallback receipt"
    return "ok"


def render(recipient, card, drafts=None, scores=None, question="What would you like to do next?", **context):
    """Legacy callers supply drafts. Caller-provided scores are never displayed."""
    surface = expected_surface(recipient, card)
    if surface != "next_steps":
        return {"surface": surface}
    data = {"purpose": "suggestions", "steps": drafts, **context,
            "recipient": recipient, "card": card, "question": question}
    result = ranking["generate"](data, ("--ranked-card",))
    if result.get("show") is False:
        return {"surface": "none", **result}
    return {"surface": surface, **result["delivery"], **result}


def main():
    request = json.load(sys.stdin)
    if "surfaces" in request:
        result = {"delivery": check_delivery(request["recipient"], request["card"], request["surfaces"],
                                             card_id=request.get("card_id"), picker=request.get("picker"))}
    else:
        result = render(**request)
    print(json.dumps(result, ensure_ascii=False))


if __name__ == "__main__":
    main()
