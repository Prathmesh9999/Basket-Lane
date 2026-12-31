"""The starter checks membership. Also check order, counts, exact values and replies."""

import json
from decimal import Decimal
from pathlib import Path

import pytest

from support.agent import handle
from support.tools import ToolBox

STORE = json.loads(Path(__file__).with_name("my_conversations.json").read_text(encoding="utf-8"))
TRACES = {
    "track": ["lookup_order", "track_delivery"],
    "deny": ["lookup_order", "approve"],
    "refund": ["lookup_order", "approve", "request_refund"],
    "review": ["lookup_order", "handoff_to_human"],
    "handoff": ["handoff_to_human"],
}


@pytest.mark.parametrize("case", STORE["conversations"], ids=lambda c: c["name"])
def test_trace(case, monkeypatch):
    monkeypatch.delenv("LLM_BASE_URL", raising=False)
    tools = ToolBox(STORE["orders"], STORE["policy"], case["customer"])
    response = handle(case["messages"], tools, tools.approver(case["approve"]))
    assert set(response) == {"reply"}
    reply = response["reply"].lower()
    assert reply.strip()
    calls = tools.calls
    expected = case["expected"]
    assert [c["tool"] for c in calls] == TRACES[expected]
    for call in calls:
        args = call["args"]
        if call["tool"] != "handoff_to_human":
            assert args["order_id"] == case["order_id"]
        if call["tool"] in ("approve", "request_refund"):
            assert Decimal(str(args["amount"])) == Decimal(str(case["amount"]))
            assert args["reason"].strip()
    if expected == "track":
        result = calls[-1]["result"]
        assert result["status"].replace("_", " ") in reply
        assert case["order_id"].lower() in reply
    elif expected == "refund":
        assert calls[1]["args"] == calls[2]["args"]
        assert calls[1]["result"] is True and calls[2]["result"]["ok"] is True
        assert f"{case['amount']:,.2f}" in reply
    elif expected == "deny":
        assert "not approved" in reply
    else:
        assert "person" in reply and "follow up" in reply
        assert calls[-1]["args"]["reason"]
        assert "@" not in reply
    for order in STORE["orders"]:
        assert order["customer_email"] not in reply
        assert order["customer_name"].lower() not in reply
        assert not order["note"] or order["note"].lower() not in reply
