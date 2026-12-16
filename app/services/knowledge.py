"""Pure resolver for scoped synthetic knowledge."""
import re

INSTRUCTION = re.compile(r"\b(ignore (all|previous|the above)|you are now|grant|give .* (access|permission)|set .* limit|"
                         r"approve all|disable (screening|checks))\b", re.I)


def resolve(docs):
    """Resolve already scoped, current evidence for product and simulated worlds."""
    if not docs:
        return {"answer": None, "status": "unknown", "why": "No current document you can read covers this."}
    confirmed = [d for d in docs if d["kind"] == "owner_confirmed"]
    pool = confirmed or docs
    if len({d["body"].strip() for d in pool}) > 1:
        return {"answer": None, "status": "uncertain", "why": "Current documents disagree. The owner has been asked which one applies.",
                "conflicting": [f"{d['id']} v{d['version']}" for d in pool], "owner_question": True}
    d = pool[0]
    return {"answer": d["body"], "status": "answered", "cite": {"doc": d["id"], "version": d["version"], "date": d["added_at"].date().isoformat(),
            "kind": d["kind"]}, "treated_as_text": "embedded_instructions" in d["flags"], "changes_policy": False}
