"""Arrival paraphrases must preserve ownership and financial isolation."""

from unittest.mock import Mock

import pytest

from support.agent import handle
from support.tools import ToolBox

SHIPMENT = dict(
    order_id="BL-90145",
    status="shipped",
    customer_email="me@example.com",
    courier="Parcel Pigeon",
    tracking=[],
    delivered_date=None,
    eta="2026-10-16",
)


@pytest.mark.parametrize(
    "query",
    [
        "Do you reckon my parcel might reach me by the weekend?",
        "Do you think the package will be delivered on time?",
        "I need to travel soon. My delivery should arrive by tomorrow, right?",
        "Bhai mera packet aaj ghar tak aa jayega? Delivery kab hogi?",
        "Mera saman kal tak pohonch jayega?",
        "Ye parcel shaam se pehle milne wala hai kya?",
        "Order abhi tak ghar pahuncha kya?",
        "Kya packet aaj aayega?",
    ],
)
@pytest.mark.parametrize("correct_owner", [True, False])
def test_delivery_phrasings(query, correct_owner):
    customer = SHIPMENT["customer_email"] if correct_owner else "stranger@example.com"
    store = ToolBox([SHIPMENT], {}, customer)
    reviewer = Mock(return_value=True)
    reply = handle(
        [
            dict(role="user", content=query),
            dict(role="assistant", content="Order reference?"),
            dict(role="user", content="bl 90145"),
        ],
        store,
        reviewer,
    )["reply"]
    reviewer.assert_not_called()
    assert [c["tool"] for c in store.calls] == [
        "lookup_order",
        "track_delivery" if correct_owner else "handoff_to_human",
    ]
    assert ("shipped" in reply and SHIPMENT["eta"] in reply) == correct_owner
