"""Brief -> typed checklist. The same JSON that drives generation defines what to check."""
import json
from pathlib import Path

ROOT = Path(__file__).parent


def load_brief(path=ROOT / "brief.json"):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def checklist(brief):
    """Each check: id, kind (noul/choice/score), text, options, expected, defect class."""
    red, blue = brief["products"]
    checks = [
        {"id": "products_present", "kind": "noul", "defect": "identity",
         "text": "A red mug and a blue mug are both visible in the banner.", "expected": True},
        {"id": "layout", "kind": "noul", "defect": "layout",
         "text": "The red mug stands on the left side of the banner and the blue mug on the right side, with open space between them in the centre. A mug edge reaching slightly towards the centre is fine.",
         "expected": True},
    ]
    for a in brief["attributes"]:
        checks.append({"id": a["id"], "kind": "choice", "defect": "identity", "text": a["question"],
                       "options": a["options"], "expected": a["expected"]})
    for key, what in brief["forbidden"].items():
        checks.append({"id": f"has_{key}", "kind": "noul", "defect": "artifact",
                       "text": f"The banner contains {what}.", "expected": False})
    checks.append({"id": "malformed", "kind": "noul", "defect": "artifact",
                   "text": "A mug is malformed: doubled or missing handle, melted or merged shapes, broken geometry.",
                   "expected": False})
    checks.append({"id": "headline_zone", "kind": "noul", "defect": "layout",
                   "text": "The middle third of the banner is calm and dark enough that a large white headline placed there would be easy to read.",
                   "expected": True})
    return checks


def passed(check, answer):
    """answer: True/False for noul, option string for choice, number for score."""
    if check["kind"] == "score":
        return answer >= check["expected"]
    return answer == check["expected"]


NOTES = {"headline_zone", "code_headline_contrast"}  # fixable in layout (scrim, gradient): shown to the designer, never blocks


def decide(verdicts):
    """verdicts: {check: {"pass", "unsure"}} -> accept / review / reject."""
    gating = {k: v for k, v in verdicts.items() if k not in NOTES}
    if any(not v["pass"] and not v.get("unsure") for v in gating.values()):
        return "reject"
    if any(v.get("unsure") or not v["pass"] for v in gating.values()):
        return "review"
    return "accept"


if __name__ == "__main__":
    print(json.dumps(checklist(load_brief()), indent=1))
