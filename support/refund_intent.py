"""Distinguish asking for a new payment from asking about an earlier one."""

import re

from support.language import PHYSICAL_PART, REFUND, REPAYMENT, refund_reason

# A refund is a topic. Only an explicit request to start a refund is actionable.
# Follow-ups can be separated from the word "refund" by an ID, dates or other turns.
_PRIOR = re.compile(
    r"\b(?:previous|earlier|existing|pending|outstanding|promised|"
    r"did (?:i|you|we)|have (?:i|you|we)|was i|will i|when will|is it true|whether|"
    r"still waiting|waiting for|previously|still haven't|"
    r"following up|follow[ -]?up|checking on|what happened|any news|any update|"
    r"received my refund|got my refund|sent my refund|initiated|credited|"
    r"processed|reversed|issued|completed|rejected|denied|stuck|delayed|successful|"
    r"tell me|information|enquiry|question|receipt|about (?:a |my |the )?refund|"
    r"confirm (?:if|whether)|asked about|happening|shown|showing|expected|due date|"
    r"(?:got|had|received|made) (?:my |the |a |an )?(?:full |partial )?refund|"
    r"refund (?:from|on|for) (?:yesterday|last|\d+ (?:days|weeks|hours) ago)|"
    r"requested|asked for|due to me|chasing|refund (?:is |has )?(?:missing|due|late|not|still|issue)|"
    r"already (?:got|received|requested|asked|refunded|initiated|paid back)|"
    r"refund (?:has |was )?already|"
    r"reference number|transaction id|refund id|refund date|refund timeline|"
    r"refund (?:eligibility|options?|rules?|terms|method|procedure|criteria|process|window)|"
    r"refund (?:amount|value|request)(?=\s*\?)|"
    r"(?:missing|outstanding|delayed|pending) (?:credit|transfer|deposit|payment)|"
    r"refund.{0,48}(?:is due|will it|has it|did it|was it|still not|has not|gone through)|"
    r"how long|how many days|track|trace|check|status|progress|"
    r"know|enquire|wondering|still missing|refund.{0,32}is late|"
    r"kya hua|abhi tak|kab milega|kab aayega|kahan hai|hua kya|ho gaya)\b"
)
# Only a physical part can disambiguate "is missing" here. Unknown
# subjects remain with support. The amount parser sees the original text.
_MISSING_PART = re.compile(rf"\b(?:one|1|the|a|my) {PHYSICAL_PART} is missing\b")
_MISSING_CREDIT = re.compile(r"\brefund.{0,32}is missing\b")
_SETTLEMENT = re.compile(
    r"\b(?:land(?:ed)?|reflect(?:ed|ing)?|post(?:ed)?|deposit(?:ed)?|clear(?:ed)?|"
    r"appear(?:ed)?|show(?:n|ed)? up|come through|go through|gone through|"
    r"hit my|reach(?:ed)? my|credit(?:ed)? to|bank|statement|"
    r"(?:hasn't|has not|haven't|have not|never|not|didn't|did not) "
    r"(?:yet )?(?:arrived?|received?|got|come|seen|shown|been credited)|"
    r"(?:nahi|nahin|nhi) (?:aaya|aya|mila|hua|pahuncha))\b"
)
# Evidence of a request must bind a verb to money or a refund. In particular
# "send me proof of a refund" and "send me a refund" ask for different objects.
_DOCUMENT = re.compile(
    r"\b(?:proof|record|document|documentation|receipt|reference|confirmation|"
    r"certificate|copy|voucher|transaction|breakdown|evidence|acknowledg\w*|"
    r"slip|details|screenshot|history|email|notification|utr|arn)\b"
)
_VERB = (
    r"(?:i (?:want|need|would like)|i'd like|would like|want|need|seeking|request(?:ing)?|"
    r"give me|send me|issue|arrange|process|initiate|start|(?:could|can|may) i (?:please )?(?:get|have))"
)
_OBJECT = (
    r"(?:(?:a|an|my|the|some|entire|full|partial|just|only|new|fresh|total) )*"
    r"(?:(?:rs\.?|₹|inr)?\s*\d[\d,.]* )?"
    r"(?:refund(?:ed)?|reimbursement|(?:to be )?reimbursed|money back|amount back|cash back)"
)
_REQUEST = re.compile(
    rf"\b{_VERB} {_OBJECT}\b"
    r"|\b(?:please|kindly|can you|could you|would you|just|actually|only|pls) "
    r"(?:please |kindly |just |only )?(?:refund|reimburse)\b"
    r"|\b(?:need|want|return|send|give me|pay me) (?:only |just )?"
    r"(?:rs\.? ?|₹ ?|inr )?\d+(?:\.\d+)? (?:rupees? |rs )?back\b"
    r"|\b(?:return (?:my|the) money|pay me back|reverse the payment)\b"
    r"|\brefund (?:me|it|this|my order|please|now|in full|"
    r"kar\w*|kr\w*|de\w*|chahi\w*|chai\w*|do|kijiye|dijiye)\b"
    r"|(?:^|[.!?,;]\s*)(?:hi |hello |order |please |kindly |just |only )?"
    r"(?:(?:partial|full|pura|poora) )?(?:refund|reimburse)\b"
    r"|^(?:(?:only|just) )?(?:₹|rs\.? ?|inr )?\d[\d,.]* (?:rupees? )?refund\b"
    r"|\b(?:wa+pa+s|va+pa+s|laut\w*) (?:kar\w*|de\w*|do|chahi\w*|chai\w*|kijiye)\b"
    r"|\b(?:chahi\w*|chai\w*)\b"
)
_NEGATIVE = re.compile(
    r"\b(?:didn't|did not|don't|do not|dont|never|haven't|have not|hasn't|has not|"
    r"no refund|not showing|not reflecting|not yet|no need|not looking for|no more|avoid|withdraw|hold off|"
    r"mat karo|nahi chahiye|nhi chahiye|no further|not a new|not another)\b"
)


# "Is the ... refund ...?" is an enquiry, but the same words can fall
# in separate sentences. Only release this specific guard when the first
# clause describes goods and the next explicitly requests repayment.
_TOPIC_ONLY = re.compile(r"(?:^|[.!;?।]\s*)(?:full |partial )?refund\s*\?")
_COPULA = re.compile(r"\bis (?:a|my|the)\b.{0,48}?\brefund(?:ed)?\b")
_BOUNDARY = re.compile(r"(?<!\brs)[.!;।]+(?=\s|$)")
_FINANCIAL_CONTEXT = re.compile(
    r"\b(?:refund\w*|payment|reimbursement|transaction|credit|transfer|bank|paid|"
    r"balance|debit|cash|money|payout|amount|charge|rupees?|rs|inr)\b|[₹?]"
)


def _refund_question(text: str) -> bool:
    for match in _COPULA.finditer(text):
        boundary = _BOUNDARY.search(text, match.start(), match.end())
        if not boundary:
            return True
        before = text[: boundary.start()]
        after = text[boundary.end() :].lstrip()
        # A price or a question about options isn't a fresh instruction.
        # The ordinary shorthand "Refund <ID>" is too weak to clear an
        # enquiry guard, so require an affirmative phrase in this context.
        request = re.sub(r"^(?:please|kindly) ", "", after)
        if (
            _FINANCIAL_CONTEXT.search(before)
            or re.search(r"(?:^|[.!;।] )is (?:the|my|a)\b", before)
            or not refund_reason(before)
            or not (_REQUEST.match(after) or _REQUEST.match(request))
            or re.match(
                r"(?:full |partial )?refund\b(?! (?:me|it|this|my order|in full|please)\b)", after
            )
        ):
            return True
    return False


def is_inquiry(text: str) -> bool:
    """Status and uncertain requests take priority even if they contain an amount."""
    if not (REFUND.search(text) or REPAYMENT.search(text)):
        return False
    # Imperative reimbursement phrases can mention the means of payment. Avoid
    # treating arbitrary timing or payment-history questions as new instructions.
    if re.search(r"\b(?:my|the|mera) refund\b", text) and not re.search(
        r"\b(?:initiate|issue|start|process|need|want|chahi\w*)\b", text
    ):
        return True
    return bool(
        _PRIOR.search(text)
        or _TOPIC_ONLY.search(text)
        or _refund_question(text)
        or _MISSING_CREDIT.search(_MISSING_PART.sub("damaged component", text))
        or _SETTLEMENT.search(text)
        or _NEGATIVE.search(text)
        or _DOCUMENT.search(text)
        or not (_REQUEST.search(text) or REPAYMENT.search(text))
    )


def is_follow_up(text: str) -> bool:
    """A follow-up about an earlier transfer must not reactivate the old intent."""
    return bool(
        _DOCUMENT.search(text)
        or _SETTLEMENT.search(text)
        or _NEGATIVE.search(text)
        or re.search(
            r"\b(?:pending|processed|any news|any update|did it|status of it|still waiting|"
            r"i got|i received|it arrived|yesterday|ago|not showing|credit|my card)\b",
            text,
        )
    )
