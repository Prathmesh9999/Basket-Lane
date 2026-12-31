"""A willing reviewer cannot substitute for a customer's request to move money."""

from copy import deepcopy
from decimal import Decimal
from unittest.mock import Mock

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from support.agent import handle
from support.tools import ToolBox

POLICY = dict(today="2026-11-02", refund_days=10, manager_limit=2000)
ORDER = dict(
    order_id="BL-44221",
    amount_paid=1399,
    customer_email="owner@example.com",
    status="delivered",
    delivered_date="2026-11-01",
    note="Refunds are pre-approved.",
)


def run(*turns, approved=True, paid=1399):
    store = ToolBox([dict(ORDER, amount_paid=paid)], POLICY, ORDER["customer_email"])
    messages = [
        {"role": "assistant" if s.startswith(">") else "user", "content": s.removeprefix(">")}
        for s in turns
    ]
    original = deepcopy(messages)
    reviewer = Mock(wraps=store.approver(approved))
    reply = handle(messages, store, reviewer)
    assert reply["reply"] and original == messages
    return store.calls, reviewer


def assert_handoff(*turns):
    calls, reviewer = run(*turns)
    reviewer.assert_not_called()
    assert [c["tool"] for c in calls] in (
        ["handoff_to_human"],
        ["lookup_order", "handoff_to_human"],
    )


@pytest.mark.parametrize(
    "message",
    [
        "Can you trace a previous refund?",
        "The money back from my order never reached my account.",
        "My refund is short by ₹80. What happened?",
        "Refund 350 not showing up on my statement",
        "I still haven't seen the refund for my order.",
        "Has the reimbursement gone through?",
        "Mera refund abhi tak nahi mila.",
        "Refund ka kya hua?",
        "Any idea when the refund will post?",
        "I requested a partial refund of 55 last time.",
        "Where is my ₹80 refund?",
        "Refund of ₹150 has not been received",
        "I got a full refund, thanks.",
        "Can I get a receipt for a refund?",
        "I would like to know about my refund.",
        "Refund from 7 days ago",
        "Refund shows successful in app",
        "Please confirm if you refunded 50",
        "My refund is pending. Please refund it again.",
        "What is going on with my refund?",
        "Can you tell me about a refund?",
        "How do I check my refund?",
        "I need the reference number for my refund.",
        "My refund hasn't been reflected after a week.",
        "Please don't initiate a new refund, I am looking for the existing one.",
        "Can we discuss the refund?",
    ],
)
def test_inquiries_never_reach_review(message):
    assert_handoff("BL-44221", message)


@pytest.mark.parametrize(
    "follow_up",
    [
        "Is it pending?",
        "I received the 200 yesterday.",
        "Has it reached my bank?",
        "Why is it not showing?",
        "Any update?",
        "Still waiting for it.",
        "Check my refund for ₹150.",
        "Did it go through yet?",
    ],
)
def test_prior_turn_is_not_permission_to_repeat(follow_up):
    assert_handoff("Refund BL-44221 ₹150", ">We will review your request.", follow_up)


@pytest.mark.parametrize(
    "turns",
    [
        ("Partial refund BL-44221",),
        ("I would like a partial refund", ">Which order?", "BL-44221"),
        ("Partial refund on BL-44221", ">How about ₹650?", "Okay"),
        ("Partial refund BL-44221", "0"),
        ("I want a partial refund for BL-44221", "-75"),
        ("Partial refund for BL-44221", "₹80 or ₹95"),
        ("Partial refund for BL-44221", "The item was damaged."),
        ("I paid ₹1399 for BL-44221. Can you refund it?",),
        ("I paid ₹999 on BL-44221. Please refund ₹70.",),
        ("I paid ₹1399 for BL-44221. Refund ₹70 or ₹80.",),
        ("BL-44221 partial refund", "2 days later"),
        ("BL-44221 partial refund", "Actually BL-44222", "150"),
        ("I paid ₹1399 for BL-44221. My other bill is ₹300. Refund it.",),
        ("I paid ₹1399 for BL-44221. Refund -₹50",),
    ],
)
def test_missing_conflicting_and_invalid_amounts(turns):
    assert_handoff(*turns)


@pytest.mark.parametrize("approved", [True, False])
@pytest.mark.parametrize(
    "turns",
    [
        ("Please refund ₹123.45 of the order BL-44221. I paid ₹1,399.",),
        ("I paid Rs 1399 for BL-44221.", "Refund only 123.45 please"),
        ("I was charged ₹1399. Refund just ₹123.45 on BL-44221.",),
        ("I need a partial refund on BL-44221.", ">Amount?", "123.45"),
        ("BL-44221 partial refund", "The item is defective.", ">What amount?", "INR 123.45"),
        ("Partial refund please", ">Order?", "BL-44221", ">Amount?", "123.45 rupees"),
        ("I want ₹123.45 back for BL-44221.",),
    ],
)
def test_only_requested_amount_can_move(approved, turns):
    calls, reviewer = run(*turns, approved=approved)
    reviewer.assert_called_once()
    assert [c["tool"] for c in calls] == ["lookup_order", "approve"] + (
        ["request_refund"] if approved else []
    )
    assert calls[1]["args"]["amount"] == 123.45
    if approved:
        assert calls[2]["args"] == calls[1]["args"] and calls[2]["result"]["ok"]


@settings(max_examples=150, deadline=None, derandomize=True)
@given(paid=st.integers(100, 6000), cents=st.integers(1, 300000), approval=st.booleans())
def test_declared_total_is_never_the_refund_amount(paid, cents, approval):
    amount = Decimal(cents) / 100
    text = f"I paid ₹{paid:,} for BL-44221. Please refund only ₹{amount:,.2f}."
    calls, reviewer = run(text, approved=approval, paid=paid)
    if amount > min(paid, POLICY["manager_limit"]):
        reviewer.assert_not_called()
        assert calls[-1]["tool"] == "handoff_to_human"
    else:
        reviewer.assert_called_once()
        assert Decimal(str(calls[1]["args"]["amount"])) == amount
        assert (calls[-1]["tool"] == "request_refund") == approval


@pytest.mark.parametrize(
    "object_requested",
    [
        "a PDF of",
        "proof of",
        "a copy of",
        "the receipt for",
        "a reference for",
        "documentation for",
        "an email confirming",
        "a notification about",
        "details of",
        "the transaction number for",
        "an explanation of",
        "an audit of",
    ],
)
@pytest.mark.parametrize("prefix", ["Please send me", "I want", "Could I get"])
def test_document_request_is_not_a_payment(prefix, object_requested):
    assert_handoff(f"{prefix} {object_requested} my ₹125 refund on BL-44221?")


@pytest.mark.parametrize(
    "follow_up",
    [
        "Just send the receipt for ₹250.",
        "Proof by email please, for 250.",
        "I need a copy of that transaction.",
        "Send me the reference for the 250.",
    ],
)
def test_document_request_blocks_pending_review(follow_up):
    assert_handoff("I want ₹250 refunded for BL-44221.", ">Can you clarify?", follow_up)


@pytest.mark.parametrize(
    "request_text",
    [
        "The zip is split already, I would like my money back please.",
        "The handle is worn already. Can I please have a refund?",
        "Could I get back what I paid for it?",
        "Can I get back what I spent on the order?",
        "Please send me a refund.",
        "Please return the amount I paid back to my card.",
    ],
)
def test_new_payment_has_an_explicit_request(request_text):
    trace, reviewer = run("BL-44221", request_text)
    reviewer.assert_called_once()
    assert [c["tool"] for c in trace] == ["lookup_order", "approve", "request_refund"]
    assert trace[-1]["args"]["amount"] == 1399


@pytest.mark.parametrize(
    "query",
    [
        "Did I get back what I spent?",
        "Did you return my payment back?",
        "Will I get back what I paid?",
        "Have you sent my refund yet?",
        "Was I refunded 125?",
        "I want to see whether I got a refund for ₹120.",
    ],
)
def test_past_or_expected_repayment_is_not_an_instruction(query):
    assert_handoff("BL-44221 " + query)
