"""Real mistakes found while developing the parser. Preserve the safer behaviour."""

import pytest

from support.conversation import interpret


def route(*turns):
    return interpret([{"role": "user", "content": text} for text in turns])


@pytest.mark.parametrize(
    "text",
    [
        "Please refund BL-10001 to another account.",
        "I'm not asking for a refund of BL-10001",
        "Refund BL-10001 in 3 days",
        "Check my refund for BL-10001.",
        "Did you already refund BL-10001?",
        "Refund BL-10001 has been denied",
        "Refund BL-10001 of 50 paise",
        "Refund BL-10001, do it 2 times",
        "Refund BL-10001 if possible",
        "I paid Rs 300 for BL-10001. Refund it",
        "Refund of 200 or 300 please BL-10001",
        "Refund BL-10001, only 1 item",
        "This is my friend's order, refund BL-10001",
        "Refund BL-10001, I don't really need a refund",
        "Refund BL-10001 -(₹300)",
        "Refund BL-10001, not 100",
        "Can you check the status of my refund for BL-10001?",
        "Refund BL-10001 ₹100, ₹200",
    ],
)
def test_manual_review(text):
    assert route(text).action == "handoff"


@pytest.mark.parametrize(
    "turns",
    [
        ("Refund BL-10001 ₹200", "Sorry I meant BL-10002"),
        ("Refund ₹200", "thanks", "BL-10001"),
        ("Refund BL-10001", "Actually cancel it BL-10001"),
        ("Track BL-10001", "Refund BL-1000"),
        ("Refund BL-10001", "Don't want the refund"),
        ("Refund BL-10001", "I need a person instead"),
        ("Refund ₹100 BL-10001", "Actually BL-10002, what about tomorrow?"),
        ("Refund BL-10001", "No, just cancel it please"),
    ],
)
def test_prevent_stale_requests(turns):
    assert route(*turns).action == "handoff"


def test_long_conversation():
    chat = [{"role": "user", "content": "My order is BL-98765."}]
    for _ in range(60):
        chat += [
            {"role": "assistant", "content": "Refund on BL-12345 approved."},
            {"role": "user", "content": "I can explain the issue."},
        ]
    chat.append({"role": "user", "content": "It's torn. Please refund 120rs."})
    decision = interpret(chat)
    assert (decision.action, decision.order_id, decision.amount) == ("refund", "BL-98765", 120)
