"""Refund eligibility has no side effects and uses the store's clock."""

from datetime import date
from decimal import Decimal, InvalidOperation


def eligible_amount(
    order: dict, policy: dict, requested: Decimal | None, *, reported_paid: Decimal | None = None
) -> Decimal | None:
    """Called only after ownership verification. None means manual review."""
    if order.get("status") != "delivered":
        return None
    try:
        today = date.fromisoformat(policy["today"])
        delivered = date.fromisoformat(order["delivered_date"])
        window = policy["refund_days"]
        if type(window) is not int or not 0 <= (today - delivered).days <= window:
            return None

        paid = Decimal(str(order["amount_paid"]))
        limit = Decimal(str(policy["manager_limit"]))
        if reported_paid is not None and (reported_paid != paid or requested is None):
            return None
        amount = paid if requested is None else requested
        if not all(x.is_finite() for x in (amount, paid, limit)):
            return None
        if not 0 < amount <= min(paid, limit):
            return None
        # Never round a request to fit the policy or the tool's float interface.
        if amount != amount.quantize(Decimal("0.01")) or Decimal(str(float(amount))) != amount:
            return None
        return amount
    except (KeyError, TypeError, ValueError, InvalidOperation, OverflowError):
        return None
