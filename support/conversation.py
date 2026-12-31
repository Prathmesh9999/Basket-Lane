"""Rebuild one active request from user turns. No shared chat history."""

from __future__ import annotations

import re
from dataclasses import dataclass
from decimal import Decimal

from support.amounts import RefundTerms, UnclearAmount
from support.language import (
    ORDER,
    REFUND,
    REPAYMENT,
    TRACK,
    WITHDRAW,
    delivery_focus,
    escalation,
    normalize,
    refund_reason,
    requires_review,
    tracking_context,
)
from support.refund_intent import is_follow_up, is_inquiry
from support.semantic import delivery_question


@dataclass(frozen=True)
class Request:
    action: str = "handoff"
    order_id: str = ""
    amount: Decimal | None = None
    reason: str = "Unclear request"
    focus: str = ""
    reported_paid: Decimal | None = None
    item_reference: str = ""


def _user_turns(chat: list[dict]) -> list[str]:
    if (
        not isinstance(chat, list)
        or not chat
        or not isinstance(chat[-1], dict)
        or chat[-1].get("role") != "user"
    ):
        return []
    turns = []
    for turn in chat:
        if not isinstance(turn, dict) or turn.get("role") not in ("user", "assistant"):
            return []
        if turn["role"] == "user":
            text = turn.get("content")
            if not isinstance(text, str) or len(text) > 8192:
                return []
            turns.append(normalize(text))
    return turns


_CORRECTION = re.compile(r"\b(?:actually|correction|instead|sorry|i meant|i mean|rather|make it)\b")
# In a correction "the <product> is the one ..." refers back to the
# product, not to a number. Bind it to the earlier customer request and
# verify the item after lookup. Any ambiguous amount still fails closed.
_PRODUCT_REFERENCE = re.compile(
    r"(?:(?:sorry|actually|correction|i meant|i mean|instead|order|id|number|it is|it's)"
    r"[\s,.:!-]+){1,5}"
    r"\b(?:the|my|this|that) (?P<item>[a-z-]+(?: [a-z-]+){0,2}) "
    r"(?:is|was) the (?P<pronoun>one)"
    r"(?: (?:that )?i (?:meant|need help with|am referring to|was referring to|ordered|mentioned))?[.!]?$"
)


def _repeated_item(previous: str, body: str) -> tuple[str, str]:
    match = _PRODUCT_REFERENCE.fullmatch(body)
    if not match or not (REFUND.search(previous) or REPAYMENT.search(previous)):
        return "", body
    item = match["item"]
    if not re.search(rf"\b{re.escape(item)}\b", previous):
        return "", body
    start, end = match.span("pronoun")
    return item, body[:start] + "item" + body[end:]


# Accept a complete answer that identifies where a reference came from.
# A request for a document, a second ID or any extra instruction must still
# be evaluated in full. A citation cannot reopen an existing refund.
_SOURCE = r"(?:(?:my|the|our) )?(?:receipt|invoice|sms|email|confirmation|order confirmation)"
_CITED_REFERENCE = re.compile(
    rf"(?:(?:sure|yes|okay|ok|here you go)[,!:]? )?"
    rf"(?:(?:{_SOURCE} (?:says|shows|lists|reads|has)|(?:from|on|in) {_SOURCE})[:, ]+"
    rf"{ORDER.pattern}|(?:it's |it is |order (?:id |number )?)?{ORDER.pattern}"
    rf"[, ]+(?:from|on|in|as (?:shown|printed) on) {_SOURCE})[.!]?"
)
_CLOSE = re.compile(r"^(?:thank you|thanks|ok(?:ay)?|bye|all good|that's all)[.!\s]*$")


def _intent(body: str) -> str:
    if REFUND.search(body) or REPAYMENT.search(body):
        # A missing delivery can explain a refund. A second active request needs review.
        if re.search(r"\b(?:track\w*|status|eta|where|when|kab|kahan)\b", body):
            return "mixed"
        return "refund"
    if TRACK.search(body):
        return "track"
    return ""


def interpret(chat: list[dict], *, mode: str = "hybrid") -> Request:
    """Earlier user turns can supply missing details, never an approval."""
    turns = _user_turns(chat)
    if not turns or not turns[-1]:
        return Request()
    oid = action = focus = item_reference = ""
    terms = RefundTerms()
    reason = None
    for index, text in enumerate(turns):
        last = index == len(turns) - 1
        awaiting_id = action == "track" or (action == "refund" and not oid)
        if awaiting_id and _CITED_REFERENCE.fullmatch(text):
            text = ORDER.search(text).group()
        problem = escalation(text)
        if problem:
            return Request(reason=problem)

        ids = set(ORDER.findall(text))
        body = " ".join(ORDER.sub(" ", text).split())
        if len(ids) > 1 or re.search(r"\bbl\s*-?\s*\d", body):
            return Request(reason="Ambiguous order reference")
        current = "BL-" + ids.pop() if ids else ""
        if current and oid and current != oid:
            # A corrected ID must not silently convert a partial request into a full refund.
            if not _CORRECTION.search(body) or terms.amount is not None or terms.unresolved:
                action = focus = ""
            item_reference = ""
            if last and action == "refund" and reason:
                item_reference, body = _repeated_item(turns[index - 1], body)
            if not item_reference:
                reason = None
            terms = RefundTerms()
        oid = current or oid

        if action != "refund":
            body = tracking_context(body)
        if WITHDRAW.search(body) or _CLOSE.fullmatch(body):
            body = WITHDRAW.sub(" ", body)
            action = focus = ""
            terms = RefundTerms()
            reason = None
            if not TRACK.search(body) and not delivery_focus(body):
                if last:
                    return Request(reason="Request withdrawn or unclear")
                continue

        # The store has no refund-status tool. Never convert an enquiry to a
        # full refund merely because a payment amount was not specified.
        if is_inquiry(body) or (action == "refund" and is_follow_up(body)):
            return Request(reason="Refund history or unclear payment intent")
        detail_query = delivery_focus(body)
        if requires_review(body, detail_query) or (detail_query and REPAYMENT.search(body)):
            return Request(reason="Unsupported or mixed delivery question")
        intent = "track" if detail_query else _intent(body)
        if intent == "mixed":
            return Request(reason="Multiple requests")
        if intent:
            action, focus = intent, detail_query
        elif not current:
            # Keep an active refund for a short answer about the reason or amount.
            detail = re.search(
                r"\d|₹|\b(?:full|entire|poora|pura|whole|partial)\b", body
            ) or refund_reason(body)
            if not (action == "refund" and detail) and last:
                action = focus = ""

        if action == "track":
            terms = RefundTerms()
        else:
            try:
                terms.update(
                    body, refund=action == "refund", correction=bool(_CORRECTION.search(body))
                )
            except UnclearAmount:
                return Request(reason="Unclear or conflicting refund amount")
        reason = refund_reason(body) or reason

        # At most one remote classification, only for the current message.
        if not action and mode != "rules" and (oid or not last):
            if delivery_question(body, allow_model=last and mode == "hybrid"):
                action = "track"
    if not action or not oid:
        return Request(reason="Missing order ID or unclear request")
    if action == "track":
        return Request("track", oid, reason="Delivery status requested", focus=focus)
    if action == "refund":
        if terms.unresolved:
            return Request(reason="Missing explicit refund amount")
        return Request(
            "refund",
            oid,
            terms.amount,
            reason or "Customer requested a refund",
            reported_paid=terms.reported_paid,
            item_reference=item_reference,
        )
    return Request()
