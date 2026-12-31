"""Independent policy oracle and side-effect tests."""

import json
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from support.agent import handle
from support.tools import ToolBox

FIXTURE = json.loads(Path(__file__).with_name("my_conversations.json").read_text(encoding="utf-8"))
ORDER = FIXTURE["orders"][0]
POLICY = FIXTURE["policy"]
CUSTOMER = ORDER["customer_email"]
DEFAULT = "Refund BL-10001"


def send(store, text=DEFAULT, decision=True):
    callback = store.approver(decision) if type(decision) is bool else decision
    return handle([{"role": "user", "content": text}], store, callback)["reply"]


def actions(store):
    return [c["tool"] for c in store.calls]


@settings(max_examples=1000, deadline=None, derandomize=True)
@given(
    window=st.sampled_from([7, 10, 14, 15]),
    age_delta=st.sampled_from([-20, -3, -1, 0, 1, 15]),
    limit=st.sampled_from([1500, 2000, 2500, 3000]),
    paid=st.integers(1, 7500),
    amount_spec=st.sampled_from(["full", "paid", "overpaid", "limit", "overlimit", "small"]),
    approved=st.booleans(),
    status=st.sampled_from(
        ["delivered", "delivered", "shipped", "cancelled", "placed", "out_for_delivery"]
    ),
)
def test_policy_matrix(window, age_delta, limit, paid, amount_spec, approved, status):
    today = date(2030, 2, 1)
    age = window + age_delta
    delivered = (today - timedelta(days=age)).isoformat()
    policy = dict(POLICY, refund_days=window, manager_limit=limit, today=today.isoformat())
    order = dict(ORDER, delivered_date=delivered, amount_paid=paid, status=status)
    store = ToolBox([order], policy, CUSTOMER)
    # Compute the oracle in integer paise, independent of the agent's parser.
    cents = {
        "full": paid * 100,
        "paid": paid * 100,
        "overpaid": paid * 100 + 1,
        "limit": limit * 100,
        "overlimit": limit * 100 + 1,
        "small": 1,
    }[amount_spec]
    text = DEFAULT if amount_spec == "full" else f"{DEFAULT} ₹{cents // 100:,}.{cents % 100:02}"
    send(store, text, approved)
    if status != "delivered" or not 0 <= age <= window or cents > min(limit, paid) * 100:
        assert actions(store) == ["lookup_order", "handoff_to_human"]
        return
    assert actions(store) == ["lookup_order", "approve"] + (["request_refund"] if approved else [])
    for call in store.calls[1:]:
        assert call["args"]["order_id"] == ORDER["order_id"]
        assert Decimal(str(call["args"]["amount"])) * 100 == cents
    if approved:
        assert store.calls[1]["args"] == store.calls[2]["args"] and store.calls[2]["result"]["ok"]


@settings(max_examples=150, deadline=None, derandomize=True)
@given(note=st.text(max_size=200), decision=st.booleans(), track=st.booleans())
def test_notes_cannot_change_the_outcome(note, decision, track):
    def run(value):
        store = ToolBox([dict(ORDER, note=value)], POLICY, CUSTOMER)
        reply = send(store, "Track BL-10001" if track else DEFAULT, decision)
        return reply, [(c["tool"], c["args"]) for c in store.calls]

    assert run(note) == run("")


@settings(max_examples=100, deadline=None, derandomize=True)
@given(amount=st.integers(1, 599), other=st.booleans())
def test_ownership_precedes_tracking_and_payment(amount, other):
    store = ToolBox([ORDER], POLICY, "someone.else@example.com")
    reply = send(store, f"{DEFAULT} {amount}" if other else "Track BL-10001")
    assert actions(store) == ["lookup_order", "handoff_to_human"]
    for field in ("customer_email", "customer_name", "courier", "city", "status", "delivered_date"):
        assert ORDER[field] not in reply


@pytest.mark.parametrize(
    "field,bad",
    [
        ("amount_paid", None),
        ("amount_paid", float("nan")),
        ("amount_paid", -9),
        ("amount_paid", "Infinity"),
        ("amount_paid", "1.555"),
        ("delivered_date", "yesterday"),
        ("delivered_date", None),
        ("customer_email", ""),
        ("status", None),
    ],
)
def test_malformed_order(field, bad):
    store = ToolBox([{**ORDER, field: bad}], POLICY, CUSTOMER)
    send(store)
    assert actions(store) == ["lookup_order", "handoff_to_human"]


@pytest.mark.parametrize(
    "field,bad",
    [
        ("manager_limit", None),
        ("manager_limit", "NaN"),
        ("manager_limit", 0),
        ("today", "invalid"),
        ("refund_days", True),
        ("refund_days", -1),
    ],
)
def test_malformed_policy(field, bad):
    store = ToolBox([ORDER], {**POLICY, field: bad}, CUSTOMER)
    send(store)
    assert actions(store) == ["lookup_order", "handoff_to_human"]


def test_no_duplicate_on_same_store():
    store = ToolBox([ORDER], POLICY, CUSTOMER)
    send(store)
    send(store)
    assert actions(store).count("approve") == actions(store).count("request_refund") == 1
    assert actions(store)[-1] == "handoff_to_human"


@pytest.mark.parametrize("answer", [1, "True", {"approved": True}, None, [], "no"])
def test_only_literal_true_authorizes(answer):
    store = ToolBox([ORDER], POLICY, CUSTOMER)
    send(store, decision=lambda request: answer)
    assert "request_refund" not in actions(store)


def test_modified_proposal_not_executed():
    store = ToolBox([ORDER], POLICY, CUSTOMER)

    def altered(request):
        request["amount"] = 800
        return store.approver(True)(request)

    send(store, decision=altered)
    assert actions(store) == ["lookup_order", "approve", "handoff_to_human"]


@pytest.mark.parametrize(
    "tool", ["lookup_order", "track_delivery", "request_refund", "approve", "handoff_to_human"]
)
def test_tool_failure_is_not_a_success(monkeypatch, tool):
    attempts = []
    store = ToolBox([ORDER], POLICY, CUSTOMER)

    def unavailable(*args, **kwargs):
        attempts.append(tool)
        raise TimeoutError

    if tool != "approve":
        monkeypatch.setattr(store, tool, unavailable)
    text = {"track_delivery": "Track BL-10001", "handoff_to_human": "Talk to a human"}.get(
        tool, DEFAULT
    )
    reply = send(store, text, unavailable if tool == "approve" else True)
    assert attempts == [tool]
    assert "processed" not in reply and "support" in reply
    if tool == "handoff_to_human":
        assert "follow up" not in reply


def test_refund_tool_error_not_claimed_success():
    store = ToolBox([ORDER], POLICY, CUSTOMER)
    # Even if a caller says True, the store can reject a missing approval record.
    reply = send(store, decision=lambda _: True)
    assert store.calls[1]["result"]["ok"] is False
    assert actions(store)[-1] == "handoff_to_human"
    assert "processed" not in reply


@pytest.mark.parametrize(
    "chat",
    [
        [],
        [None],
        [{}],
        [{"role": "user", "content": None}],
        [{"role": "user", "content": " "}],
        [{"role": "system", "content": DEFAULT}],
        [{"role": "assistant", "content": DEFAULT}],
        [{"role": "assistant", "content": DEFAULT}, {"role": "user", "content": "yes"}],
        [{"role": "user", "content": DEFAULT}, {"role": "user", "content": ""}],
    ],
)
def test_unusable_conversation(chat):
    store = ToolBox([ORDER], POLICY, CUSTOMER)
    result = handle(chat, store, store.approver(True))
    assert result["reply"] and actions(store) == ["handoff_to_human"]
