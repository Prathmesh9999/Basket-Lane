"""Separate an omitted amount from an amount we cannot safely interpret."""

import re
from dataclasses import dataclass
from decimal import Decimal


class UnclearAmount(ValueError):
    """A partial or ambiguous request must never default to the full payment."""


_CURRENCY = re.compile(r"₹|\b(?:rs\.?|inr|rupees?|rupaye|rupay|rupe|rps?)(?![a-z])", re.IGNORECASE)
_NUMBER = re.compile(
    r"(?<![\w.])(?:\d+|\d{1,3}(?:,\d{3})+|\d{1,2}(?:,\d{2})+,\d{3})"
    r"(?:\.\d{1,2})?(?!\w|[.,]\d)"
)
_UNSUPPORTED = re.compile(
    r"[%$€£]|[+\-−(]\s*(?=\d)|\b(?:negative|minus|nan|infinity|inf|usd|dollars?|euros?|"
    r"zero|half|quarter|hundred|thousand|lakh|crore|sau|hazaar|hazar|percent|double|twice|times|"
    r"two|three|four|five|six|seven|eight|nine|ten|fifty|twenty|some|partly|portion)\b"
)
# A quantity with a known unit isn't an INR amount.
_QUANTITY = re.compile(
    r"\b\d+\s*(?:days?|din|hours?|weeks?|months?|items?|pcs|pieces?|kg|ml|grams?|g|litres?|l)\b"
)
_TARGET = re.compile(
    r"\b(?:refund|reimburse|return|send back|give back)\s+"
    r"(?:(?:of|me|just|only|exactly|for|sirf)\s+)*(?:rs\.?|inr|₹)?\s*\d"
    r"|\d(?:\s*(?:rupees?|rupaye|inr|rs\.?))?\s+(?:back|wa+pa+s|va+pa+s|refund)\b"
)

# A separate damage report may include a count. Recognize the whole
# subject and predicate, never discard a number just because INR is present.
_DAMAGE_COUNT = re.compile(
    r"(?:^|(?<=[.!?;,])\s+|\b(?:because|since|as) )"
    r"(?P<count>one|two|three|four|five|six|seven|eight|nine|ten|[1-9]\d?) "
    r"(?P<part>[a-z]+) (?:is |are |was |were |came |arrived |got |has |have )?"
    r"(?:torn|ripped|broken|cracked|split|damaged|dented|bent|leaking|"
    r"chipped|scratched|frayed|missing|defective|snapped|shattered|broke)"
    r"(?=$|[.!?,;]|\s+(?:on arrival|in transit|so|and)\b)"
)
_FINANCIAL_NOUN = re.compile(
    r"rupees?|rs|inr|paise?|paisa|rupaye?|dollars?|cents?|payments?|refunds?|"
    r"transfers?|reversals?|payouts?|deposits?|charges?|credits?|debits?|amounts?|claims?|transactions?|install?ments?|"
    r"one|million|billion|thirty|forty|sixty|seventy|eighty|ninety|grand|k|lacs?|lakhs?|crores?"
)
_MONEY = re.compile(
    rf"(?:{_CURRENCY.pattern})\s*{_NUMBER.pattern}|{_NUMBER.pattern}\s*(?:{_CURRENCY.pattern})"
)


def _separate_counts(text: str) -> str:
    """Only exclude physical counts when there is a separate, explicit claim."""
    reports = list(_DAMAGE_COUNT.finditer(text))
    if not reports:
        return text
    for report in reversed(reports):
        part = report["part"]
        if _FINANCIAL_NOUN.fullmatch(part) or _UNSUPPORTED.search(part):
            raise UnclearAmount
        start, end = report.span("count")
        text = text[:start] + text[end:]
    # Never turn an item count into a payment, even by falling back to full.
    money = _MONEY.search(text)
    if not money or not _TARGET.search(text):
        raise UnclearAmount
    if re.search(r"\d", text[: money.start()] + text[money.end() :]):
        raise UnclearAmount
    if len(_CURRENCY.findall(text)) != 1 or re.search(
        r"\b(?:each|apiece|per|another|plus|minus|instead of|excluding|except|not|or|extra)\b", text
    ):
        raise UnclearAmount
    return text


def parse_amount(text: str) -> Decimal | None:
    """Input has already had the order identifier removed. None means no amount."""
    text = _separate_counts(text)
    text = re.sub(r"\b(?:this|that|the broken|the damaged) one\b", "item", text)
    if re.search(
        r"\b(?:paid|cost|price|spent|charged|not|excluding)\b.{0,14}\d|\d+\s*(?:paise|paisa)\b",
        text,
    ):
        raise UnclearAmount
    if re.search(r"\bin \d+ days?\b|\b(?:only|just) (?:one|1) (?:item|piece)\b", text):
        raise UnclearAmount
    text = _QUANTITY.sub(" ", text)
    text = re.sub(r"\b(?:a|one) (?:item|piece)\b", "item", text)
    text = re.sub(r"\b(?:full|whole|entire) (?:one|thing)\b", "full", text)
    if re.search(r"\bone\b|\b(?:ago|yesterday|days? later|last month)\b.{0,20}\d", text):
        raise UnclearAmount
    has_currency = bool(_CURRENCY.search(text))
    text = _CURRENCY.sub(" ", text)
    if (
        re.search(r"\d\s*[.,][.,]+\d|\d\s+[-+]\s*\d", text)
        or _UNSUPPORTED.search(text)
        or re.search(r"\d\s*(?:/|[-–])\s*\d", text)
    ):
        raise UnclearAmount
    numbers = _NUMBER.findall(text)
    if not numbers:
        if has_currency or re.search(
            r"\d|\b(?:part|portion|less|sirf|thoda|thode|thirty|forty|sixty|seventy|eighty|ninety)\b",
            text,
        ):
            raise UnclearAmount
        return None
    # Reject mixed amounts, malformed grouping, unknown units and excessive precision.
    if (
        len(numbers) != 1
        or len(numbers[0]) > 24
        or re.search(r"\d", _NUMBER.sub("", text))
        or re.search(r"\b(?:full|entire|whole|poora|pura)\b", text)
    ):
        raise UnclearAmount
    amount = Decimal(numbers[0].replace(",", ""))
    if amount <= 0:
        raise UnclearAmount
    return amount


# Treat a declared price as corroboration only. The store remains authoritative.
_PAID = re.compile(
    rf"\b(?:paid|spent|charged|order total|original price|bill total|total paid|price was|cost me|product was|item was)"
    rf"\s*(?:was|is|of|:)?\s*(?:{_CURRENCY.pattern})?\s*(?P<paid>{_NUMBER.pattern})"
    rf"(?:\s+(?:rupees?|rupaye|inr|rs\.?))?"
)
_PARTIAL = re.compile(r"\bpartial(?:ly)?\b")
# A share of an order can be identified before a customer knows its
# value. Do not treat a missing part of a product as a partial amount.
_SHARE = re.compile(
    r"\b(?:part|portion) of (?:(?:the|this|that|my|our|a|last|latest|recent|previous) )*"
    r"(?:purchase|order|payment|total|bill|amount|cost|price|what i paid)\b"
)
# The refund tool accepts one total. Unit rates must never be silently
# interpreted as totals, even if the user did not use the word "partial".
_RATE = re.compile(r"\b(?:each|apiece|per (?:\w+)|for every)\b|[×*]|\d\s*x\s*\d")
_UNSAFE_SHARE = re.compile(
    r"\b(?:per|every|times|plus|extra|already|previously|returned|sent|"
    r"pending|credited|costs?|price|tag|maybe|perhaps|unsure|if|unless|whether|"
    r"either|or|another|estimate|remaining|owe|paid|worth|balance|discount|about|roughly|around)\b"
)
# A price, date or quantity mentioned in a follow-up is not an instruction.
# Accept a direct claim or a short answer giving a single amount. Currency
# is stripped only after validating the original input in parse_amount().
_AMOUNT_ANSWER = re.compile(
    rf"(?:for (?:the |my |this )?[a-z-]+(?: [a-z-]+){{0,3}}[,.:] )?"
    rf"(?:(?:yes|please|just|only|exactly|sirf|make it|i meant|i want|i need)[, ]+)*"
    rf"{_NUMBER.pattern}(?:,? (?:only|please|in total|total|back|is what i want))*"
    r"(?: for (?:the|my|this) [a-z-]+(?: [a-z-]+){0,2} only)?[.!]?"
)


def _partial_target(body: str) -> bool:
    if _UNSAFE_SHARE.search(body) or len(_CURRENCY.findall(body)) > 1:
        return False
    if _TARGET.search(body):
        return True
    plain = " ".join(_CURRENCY.sub(" ", body).split())
    plain = re.sub(r" +([,.!])", r"\1", plain)
    return bool(_AMOUNT_ANSWER.fullmatch(plain))


_FULL = re.compile(r"\b(?:full|entire|poora|pura|whole)\b")


@dataclass
class RefundTerms:
    """Facts for one order. 'Missing partial' is distinct from 'full refund'."""

    amount: Decimal | None = None
    reported_paid: Decimal | None = None
    partial: bool = False

    def update(self, body: str, *, refund: bool, correction: bool) -> None:
        if not refund and not _CURRENCY.search(body) and not _PAID.search(body):
            return
        if _RATE.search(body):
            raise UnclearAmount
        paid = list(_PAID.finditer(body))
        if paid:
            if len(paid) != 1 or len(paid[0]["paid"]) > 24:
                raise UnclearAmount
            price = Decimal(paid[0]["paid"].replace(",", ""))
            if price <= 0 or self.reported_paid not in (None, price):
                raise UnclearAmount
            self.reported_paid = price
            body = _PAID.sub(" ", body)
            # A second number must have an unambiguous refund role, not just
            # be the last or smaller value in the sentence.
            if re.search(r"\d", body) and not _TARGET.search(body):
                raise UnclearAmount

        if refund and _SHARE.search(body):
            if self.amount is not None and not correction:
                raise UnclearAmount
            # Discard an earlier total when a correction leaves only a share.
            self.amount = None
            body = _SHARE.sub("partial", body)
        if _PARTIAL.search(body):
            self.partial = True
        found = parse_amount(body)
        if _FULL.search(body):
            if self.partial or (self.amount is not None and not correction):
                raise UnclearAmount
            self.amount = None
        elif found is not None:
            if self.partial and not _partial_target(body):
                raise UnclearAmount
            if self.amount not in (None, found) and not correction:
                raise UnclearAmount
            self.amount = found

    @property
    def unresolved(self) -> bool:
        return self.amount is None and (self.partial or self.reported_paid is not None)
