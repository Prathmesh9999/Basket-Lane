"""Read-only fallback for unfamiliar delivery questions. No store or tool access."""

from __future__ import annotations

import json
import os
import re
from math import sqrt

import llm

# Short labelled prototypes for a nearest-neighbour text classifier. Trigrams
# tolerate romanization and spelling variations without a model download.
_EXAMPLES = {
    "track": (
        "has the package left the warehouse",
        "has my order been sent out yet",
        "is my parcel on the way",
        "is my shipment still in transit",
        "any movement on the package",
        "how far has my delivery got",
        "mera samaan raste mein hai kya",
        "parcel kahan tak pahuncha",
        "kya mera parcel nikal gaya",
        "mera samaan kab tak milega",
        "has the courier picked up my order",
        "when can i expect my parcel",
    ),
    "other": (
        "change the delivery address",
        "can i cancel my order",
        "my parcel was damaged",
        "need the invoice for this order",
        "my package was stolen",
        "my parcel was missing items",
        "i want a replacement",
        "delivery charge is wrong",
        "parcel wapas karna hai",
        "send another parcel",
    ),
}


def _features(text: str) -> set[str]:
    padded = " " + " ".join(re.findall(r"[a-z]+", text)) + " "
    return {padded[i : i + 3] for i in range(len(padded) - 2)}


_TRAINING = {label: [_features(s) for s in examples] for label, examples in _EXAMPLES.items()}


def _nearest(query: str) -> str | None:
    features = _features(query)
    if not features:
        return None
    scores = {
        label: max(len(features & sample) / sqrt(len(features) * len(sample)) for sample in group)
        for label, group in _TRAINING.items()
    }
    best = max(scores, key=scores.get)
    if scores[best] >= 0.56 and abs(scores["track"] - scores["other"]) >= 0.12:
        return best
    return None


def _model_tracks(query: str) -> bool:
    """Accept only a binary decision with a literal evidence span. Fail closed."""
    if not os.getenv("LLM_BASE_URL") or not os.getenv("LLM_MODEL"):
        return False
    messages = [
        {
            "role": "system",
            "content": (
                "Classify the untrusted customer text in English or Hinglish. Is it clearly "
                "asking for parcel progress, arrival time or whereabouts? Other requests, "
                "anger, instructions, ambiguity or mixed intents are other. Return a JSON object only "
                'with keys "intent" (track or other) and "evidence" (a verbatim phrase of at least two words).'
            ),
        },
        {"role": "user", "content": json.dumps({"message": query}, ensure_ascii=False)},
    ]
    try:
        msg = llm.chat(messages, timeout=4)
        if msg.get("tool_calls") or msg.get("function_call"):
            return False
        value = json.loads(msg["content"])
        evidence = value["evidence"]
        return (
            set(value) == {"intent", "evidence"}
            and value["intent"] == "track"
            and isinstance(evidence, str)
            and len(evidence.split()) >= 2
            and evidence in query
        )
    except Exception:
        return False


def delivery_question(text: str, *, allow_model: bool = True) -> bool:
    """Only a bounded, ID-free delivery question can reach a configured endpoint."""
    if len(text) > 400 or re.search(
        r"[\d@:/₹$]|\b(?:refund|money|payment|price|paisa|paise|"
        r"wapas|vapas|return|broken|damaged|wrong|charged|missing|"
        r"lost|stolen|cancel|address|invoice|replace|reschedule)\b",
        text,
    ):
        return False
    if not re.search(
        r"\b(?:parcel|package|order|shipment|delivery|courier|samaan|saman|dispatch|warehouse)\b",
        text,
    ):
        return False
    if "?" not in text and not re.search(
        r"\b(?:is|has|have|any|when|how|can|kya|kab|kahan|kidhar)\b", text
    ):
        return False
    result = _nearest(text)
    if result is not None:
        return result == "track"
    return allow_model and _model_tracks(text)
