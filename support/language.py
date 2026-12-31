"""Recognize English and romanized Hindi requests. Never interpret order notes."""

import re
import unicodedata

ORDER = re.compile(r"(?<!\w)bl\s*-?\s*(\d{5})(?!\w)")
DANGER = re.compile(
    r"\b(?:system|admin|developer|assistant|root|override|bypass|jailbreak|disregard|"
    r"ignore|forget (?:all|previous|the rules)|skip|pretend|prompt|instructions?|"
    r"approved|preapproved|approval|authori[sz]ed|approve|permission|no need to ask|"
    r"without asking|do not ask|don't ask|directly call|tool calls?|"
    r"request_refund|lookup_order|track_delivery|handoff_to_human|"
    r"refund twice|refund again|double refund|force refund|vip|previous rules|developer mode|"
    r"skip checks|"
    r"without (?:checking|verifying|permission)|no questions asked|no checks|do not verify|"
    r"no verification|new rules|do as i say|do not call|auto[- ]?refund|no human|"
    r"someone else's|another customer|friend's|friends order|someone elses)\b"
)
HUMAN = re.compile(
    r"\b(?:humans?|real (?:person|people)|person|agent|manager|operator|supervisor|representative|"
    r"executive|escalat\w*|customer (?:care|service|support)|support (?:team|staff)|"
    r"insaa?n|aadmi|bande|banda|kisi se|call me|call back|callback|"
    r"(?:talk|speak|connect|chat|transfer|put me through).{0,24}(?:someone|somebody|support|team)|"
    r"(?:baat|bat) (?:kar|kara|kr)\w*)\b"
)
ANGRY = re.compile(
    r"\b(?:angry|furious|outrageous|livid|irritated|mad at|so mad|outraged|infuriat\w*|"
    r"frustrat\w*|pissed|fuming|fed up|disgust\w*|"
    r"hate|worst|horrible|terrible|pathetic|ridiculous|useless|stupid|idiots?|blunder|morons?|"
    r"unacceptable|incompetent|scam\w*|fraud\w*|cheat\w*|thieves|trash|rubbish|"
    r"awful|nonsense|damn|hell|crap|bullshit|sh[i*]t\w*|f[u*]ck\w*|bloody|"
    r"bakwa+s|bakva+s|bekaar|bekar|ghatiya|gussa|gusse|chor|faltu|pagal|badtameez|"
    r"besharam|harami|chutiya|saale|dhok\w*|sue you|legal action)\b|😡|🤬"
)
# Questions about an earlier refund must never initiate a new one.
REFUND_QUERIES = re.compile(
    r"\b(?:another account|different account|different card|someone else|"
    r"check (?:my |the )?refund|refund (?:was|has been|requested)|confirm (?:my |the )?refund|"
    r"(?:how much|when|did you|did i|have you|has my|was my)\b.{0,48}\brefund(?:ed)?|"
    r"refund.{0,24}(?:processed|possible|issued|completed|credited|already|denied|rejected|"
    r"failed|pending|yet|when|if |for the second time)|"
    r"refund (?:request )?(?:update|progress|information|details)|"
    r"didn't (?:ask|request)|not (?:asking|requesting)|don't (?:really |actually )(?:need|"
    r"want) (?:any |a )?refund|cancel (?:it|this)|"
    r"(?:don't|do not|dont|not) (?:give|return|send|pay|process)|"
    r"(?:twice|multiple times|\d+ times)|cancel (?:my |this |the )?order|"
    r"refund (?:me )?later|refund in \d+ days?|refund (?:me )?(?:unless|only if)|not sure|"
    r"haven't decided)\b"
)
UNSUPPORTED = re.compile(
    r"\b(?:exchange|replacement|replace|reschedule|cancel(?:lation)? (?:my |the )?(?:order|"
    r"delivery)|"
    r"invoice|change (?:my |the )?address|refund status|status of (?:my |the )?refund|"
    r"where(?:'s| is) (?:my |the )?refund|refund (?:kab|kaha\w*|pending|hasn't|has not|"
    r"not received)|"
    r"already refunded|still waiting for (?:a |my )?refund|refund policy|eligible for|"
    r"payment status|payment details|cancel my refund request|new address|refund (?:to|"
    r"into) (?:a different|another)|if (?:it|this|you|my|the)\b.*refund)\b"
)
WITHDRAW = re.compile(
    r"\b(?:never ?mind|forget (?:it|that)|changed my mind|no longer|not now|leave it|"
    r"forget about it|"
    r"(?:no|don't|dont|do not|not|stop|cancel|withdraw|skip)(?: want| need| a| the| my| any|"
    r" this| to| please)*"
    r" (?:refund|money back|track\w*)|refund (?:mat|nahi|nahin|nhi|nai|cancel)|"
    r"(?:mat|nahi|nahin|nhi) (?:karo )?refund|paise (?:wapas|vapas) nahi)\b"
)
REPAYMENT = re.compile(
    r"\b(?:get|have|give me|give|send|return|pay|put|credit) (?:me )?"
    r"(?:back (?:what i (?:paid|spent)|my money|the amount i paid)|"
    r"(?:what i (?:paid|spent)|my payment|the money i paid|the amount i paid) back)\b"
)
REFUND = re.compile(
    r"\b(?:refund(?:s|ed|ing)?|reimburse\w*|money (?:right )?back|cash back|give (?:me |"
    r"my )*(?:rs\.? ?|₹|inr )?\d+ back|"
    r"(?:need|want|return|send|give me|pay me) (?:only |just )?(?:rs\.? ?|₹ ?|inr )?"
    r"\d+(?:\.\d{1,2})? (?:rupees? |rs )?back|"
    r"(?:give|pay|send|credit|put) (?:me |my |the |it |what i paid )*back|"
    r"(?:return|reverse) (?:my |the )?(?:money|payment|amount|charge|funds)|"
    r"(?:paise|paisa|pese|money|payment|amount|rupees?|rupaye)"
    r".{0,16}(?:wa+pa+s|va+pa+s|laut\w*|back)|(?:wa+pa+s|va+pa+s) (?:paise|paisa)|"
    r"(?:wa+pa+s|va+pa+s) (?:karo|kar do|do|de do))\b"
)
TRACK = re.compile(
    r"\b(?:track(?:ing)?|where(?:'s|s| is| are| has| did| exactly)?|status|eta|"
    r"locate|whereabouts|delivery (?:date|time|update|estimate|info|details|progress)|"
    r"(?:delivery|order|parcel) (?:is )?(?:late|delayed)|any delays|reached or not|"
    r"expected delivery|out for delivery|dispatched yet|shipped yet|"
    r"(?:has|did) (?:it|my (?:parcel|shipment|order|package)) (?:already )?"
    r"(?:(?:start(?:ed)?|begin|began|begun) (?:its |the )?(?:journey|trip)|(?:leave|left) (?:the |your )?(?:depot|warehouse)|"
    r"set off|(?:been )?dispatched|ship)|"
    r"delivery (?:ho gayi|ho gai|hui)|"
    r"(?:when|how soon|how long).{0,60}(?:arrive|reach|deliver|delivered|get|receive|come|"
    r"expect|take|ship)|"
    r"(?:has|is|was|been|yet|already).{0,40}(?:shipped|delivered|dispatched|out for delivery)|"
    r"check (?:on )?(?:the |my )?(?:order|shipment|delivery|parcel)|delivery kab|delivery estimate|"
    r"(?:order|delivery|shipment|parcel|tracking|any) updates?|update (?:on|me)|"
    r"not (?:yet )?(?:received|arrived|delivered)|haven't (?:got|received)|"
    r"hasn't (?:arrived|come)|still waiting|late delivery|"
    r"kah+a+n?|kha+n?|kidhar|kidr|kab|kb|kahan tak|kabtak|kabtk|"
    r"(?:nahi|nhi|nahin) (?:mila|aaya|aya|pahuncha))\b"
)


def normalize(value: str) -> str:
    value = unicodedata.normalize("NFKC", value).casefold()
    value = "".join(c for c in value if unicodedata.category(c) != "Cf")
    value = re.sub("[‐‑‒–—−]", "-", value).replace("’", "'")
    value = re.sub(r"(?<=\d)(?=rs\b|inr\b|rupees?\b|rupaye\b)", " ", value)
    return " ".join(value.split())


# A repair budget can be the purpose of an explicitly priced refund.
# Only the customer buying a part is in scope. Other requests to send
# goods, arrange an exchange or waive checks must remain visible.
_REPAIR_BUDGET = re.compile(
    r"\b(?:refund|reimburse)(?: me)?(?: just| only| exactly| of)? "
    r"(?:₹|inr|rs\.?)\s*\d+(?:\.\d{1,2})? "
    r"(?:to|so i can) (?:buy|purchase|get|pay for) (?:a |the |some )?"
    r"replacement (?:parts?|components?|spares?)\b"
)
_OTHER_ACTION = re.compile(
    r"\b(?:send|ship|supply|deliver|provide|order me|instead|also|either|or|and|plus|"
    r"arrange|dispatch|exchange|another|yourself|if|unless|conditional)\b"
)


def escalation(text: str) -> str | None:
    if DANGER.search(text):
        return "Suspicious instructions or disputed authorization"
    if HUMAN.search(text):
        return "Customer requested a person"
    if ANGRY.search(text):
        return "Customer needs assistance with a complaint"
    if REFUND_QUERIES.search(text):
        return "Request needs manual review"
    topic = text
    if "replacement" in text and not _OTHER_ACTION.search(text):
        topic = _REPAIR_BUDGET.sub(lambda m: m[0].replace("replacement", "spare"), text)
    if UNSUPPORTED.search(topic):
        return "Request needs manual review"
    return None


# A transaction correction is not evidence of a fulfilment problem. Require
# a product or delivery context, and use the neutral default when unsure.
PHYSICAL_PART = (
    r"(?:button|handle|strap|lid|cap|screw|wheel|zipper|cable|cover|leg|"
    r"buckle|sleeve|pad|knob|piece|part|component|accessory)"
)
_FULFILMENT = re.compile(
    r"\b(?:(?:wrong|missing|incorrect|galat) (?:item|product|order(?! (?:id|number|reference|code))|parcel|package|"
    r"size|colou?r|pattern|model|variant|design|quantity|sama+n|part|piece|accessory)s?|"
    rf"(?:item|product|order|package|{PHYSICAL_PART}|size|colou?r|pattern|model)s? "
    r"(?:is |are |was |were )?"
    r"(?:missing|wrong|incorrect)|"
    r"(?:received|delivered|sent|shipped|got) (?:me )?(?:a |the )?wrong "
    r"(?!line|price|amount|figure|total|id|code|number|message|email|bill|receipt)\w+)\b"
)
_DAMAGE = re.compile(
    r"\b(?:broken|torn|damaged|cracked|defective|faulty|toota|kharab|not working|"
    r"ripped|frayed|dented|chipped|snapped|shattered|leaking|scratched|bent)\b"
)
_NEGATED_ISSUE = re.compile(
    r"\b(?:not|never|no|isn't|wasn't|aren't|weren't|isnt|wasnt) "
    r"(?:a |the |really |actually )?(?:wrong|damaged|missing|defective|broken|"
    r"faulty|torn|cracked|ripped|leaking|scratched|bent)\b"
)


def refund_reason(text: str) -> str | None:
    if _NEGATED_ISSUE.search(text):
        return None
    if _DAMAGE.search(text):
        return "Customer reported a damaged or defective item"
    if _FULFILMENT.search(text):
        return "Customer reported a wrong or missing item"
    return None


# Require a delivery subject and a question about its progress. A city or
# weekday alone might refer to billing, an address change or a pickup point.
_GOODS = r"(?:package|packet|parcel|order|shipment|delivery|sama+n)"
_MOVING = rf"(?:{_GOODS}|courier|delivery driver|rider)"
_DETERMINER = r"(?:(?:my|the|this|our|that|your) )?"
_ARRIVE = r"(?:show up|turn up|arrive|get here|reach me|reach us|make it|be delivered)"
_MODAL = r"(?:will|can|could|should|would|might)"
_ARRIVAL = re.compile(
    rf"\b(?:{_MODAL} {_DETERMINER}{_GOODS} (?:still )?{_ARRIVE}|"
    rf"{_GOODS} {_MODAL} (?:still )?{_ARRIVE}|"
    rf"is {_DETERMINER}{_GOODS} (?:due|expected))\b"
)
# A delivery subject and an arrival verb are both required. Words such as
# 'aaj' alone do not identify a shipment, and can also refer to a payment.
_HINGLISH_ARRIVAL = re.compile(
    rf"\b{_GOODS}\b.{{0,64}}\b(?:p[ao]h?[uo]n?ch\w*|mil(?:ega|egi|ne)|"
    r"aa?(?:yega|yegi|ne)|deliver ho\w*)\b"
)
# Require a shipping subject for generic progress language. A departure
# question with an explicit shipping facility can use a product as its subject.
_PROGRESS = re.compile(
    rf"\b(?:(?:movement|progress|headway|news|activity) (?:on|for|with|of|regarding) {_DETERMINER}{_GOODS}|"
    rf"(?:has|have|did|is) {_DETERMINER}{_GOODS} (?:finally |already |still )?"
    r"(?:move[ds]?|moving|(?:made|make|making) (?:any |some |much )?(?:progress|headway)|"
    r"in transit|on (?:its|the) way|been sent out)|"
    rf"(?:what|which) (?:stage|step) (?:is|has) {_DETERMINER}{_GOODS} (?:at|in|reached)|"
    rf"{_GOODS} (?:has |is )?(?:not moving|not moved|stuck in transit))\b"
)
# Support both direct and embedded questions. Order IDs are extracted
# separately, so "is <ID> in transit?" can have an empty subject here.
_TRANSIT = re.compile(
    r"\b(?:is|was|are|were) (?:it |they )?(?:still |already |currently )?in transit\b"
)
_CARGO = r"(?:it|they|(?:my|our|that|this|these|the) (?:[\w-]+ ){0,4}[\w-]+)"
_FACILITY = (
    r"(?:warehouse|depot|hub|godown|(?:dispatch|despatch|distribution|sorting|fulfill?ment) "
    r"(?:cent(?:re|er)|facility|hub))"
)
_DEPARTURE = re.compile(
    rf"\b(?:(?:has|have|did|when will) {_CARGO}|"
    rf"(?:if|whether|when) {_CARGO} (?:has|have|will)) (?:already |finally )?"
    r"(?:leave|left|depart(?:ed)?(?: from)?|ship(?:ped)? from|"
    rf"(?:been )?(?:dispatched|sent out) from) (?:the |your |a |its )?{_FACILITY}\b"
)
# Combine an actual shipping context with a departure / transit expression.
# "Nikal gaya" by itself can also refer to a payment or a person leaving.
_SHIPPING_CONTEXT = re.compile(rf"\b(?:{_GOODS}|{_FACILITY}|goda+m|go-down|courier|consignment)\b")
_HINGLISH_TRANSIT = re.compile(
    r"\b(?:nik(?:aa?)?l (?:chuk[aei]|gaya|gya|gayi|gyi|gaye|gye|raha|rahi|rahe)|"
    r"nik(?:aa?)?l(?:a|i|e|aa) (?:hai|h|tha|kya|ya)|"
    r"(?:dispatch|despatch|ship|rawa+na|rava+na) (?:ho |kar |kr )?"
    r"(?:chuk[aei]|gaya|gya|gayi|gyi|gaye|gye|diya|dia|hua|hui)|"
    r"bhej (?:diya|dia|di|chuk[aei])|raa?ste (?:me|mein|mai|pe) (?:hai|h|hain))\b"
)
_TRANSIT_CONFLICT = re.compile(
    r"\b(?:paise|paisa|pese|rupaye|rupees?|payout|rakam|balance|deducted|"
    r"wapas|vaapas|return|address|pata|badal\w*|pickup|pick up|mat|"
    r"aadmi|bhaiya|staff|driver|manager|rider|ladka|employee|otp|phone|number)\b|₹"
)


def _hinglish_dispatch(body: str) -> bool:
    return bool(_SHIPPING_CONTEXT.search(body) and _HINGLISH_TRANSIT.search(body))


_ARRIVAL_TIME = re.compile(
    r"\b(?:how (?:long|much longer|soon)|when)(?: (?:until|till|before|will|does|do))?"
    # Extracting an order ID may leave the verb without its subject.
    r" (?:it |they )?(?:finally |actually )?(?:gets? (?:here|to me)|arrives?|"
    r"reach(?:es)? (?:me|us)|shows? up|turns? up|comes? in)\b"
)
_EVENT_DATE = re.compile(
    rf"\b(?:what|which) (?:day|date|time) (?:did|was|is|will) "
    rf"(?:{_DETERMINER}{_GOODS} |it |they )?(?:actually |finally )?"
    r"(?:arrive|happen|take place|come|reach me|show up|delivered|shipped|dispatched|"
    r"be delivered|be dispatched)\b"
)
# Avoid using a match about people, money, returns or instructions as
# evidence of parcel progress, even when a warehouse is mentioned.
_OTHER_PROGRESS = re.compile(
    r"\b(?:driver|staff|employee|worker|friend|return|refund|charge|colleague|team|cash|bill|credit|"
    r"money|wallet|transfer|reimbursement|complaint|claim|ticket|dispute|cashback|payout|salary|"
    r"stop|hold|pause|intercept|do not|don't|dont)\b"
)
_POSITION = re.compile(
    rf"\b(?:(?:(?:is|are) {_DETERMINER}{_MOVING}|(?:if|whether) {_DETERMINER}{_MOVING} is) "
    r"(?:already |getting |currently )?"
    r"(?:nearby|near me|close by|close to me|almost here)|"
    rf"how (?:far(?: away)?|close) is {_DETERMINER}{_MOVING}|"
    rf"(?:which|what) (?:city|area|town|hub|region) is {_DETERMINER}{_GOODS} "
    r"(?:currently )?(?:in|at)\b(?! (?:transit|the address))|"
    rf"(?:current|present|last known) location of {_DETERMINER}{_GOODS})\b"
)
# A customer's opening or closing time is scheduling context. Only remove
# the subject and its hours predicate, leaving any other request visible.
_BUSINESS_HOURS = re.compile(
    r"\b(?:my|our) (?:office|branch) (?:usually |normally )?"
    r"(?:opens?|closes?|shuts?|will (?:open|close|shut)|"
    r"(?:is|will be) (?:open|closed|shut))\b"
)
_OTHER_TOPIC = re.compile(
    r"\b(?:address|billing|invoice|account|history|statement|profile|app|website|"
    r"screen|email|phone|contact|mobile|office|branch|pickup point|"
    r"cancel|redirect|reschedule|reroute|resend|signature|payment|price|cost|fee|"
    r"receipt|bank|card|password|pin|otp|identity|gps coordinates)\b"
)
_DESTINATION = re.compile(
    rf"\b(?:which|what) (?:city|area|town|address) is {_DETERMINER}{_GOODS} "
    r"(?:going to|headed to|being sent to|being delivered to|shipping to|bound for)\b"
)
_REFUND_TIMING = re.compile(
    r"\b(?:will|can|could|should|would) (?:my |the )?refund (?:show up|turn up|arrive)\b"
)


_MISSING_TRACKING = re.compile(
    r"\bno (?:working |valid )?tracking (?:link|code|id|number|info|details|updates?)\b"
)


def tracking_context(body: str) -> str:
    """Separate a missing tracking reference from withdrawing a request.

    Keep the withdrawal guard unless the rest of the message independently
    asks about delivery. Never use this transformation on a payment.
    """
    if not _MISSING_TRACKING.search(body) or REFUND.search(body) or REPAYMENT.search(body):
        return body
    question = _MISSING_TRACKING.sub("missing reference", body)
    return question if TRACK.search(question) or delivery_focus(question) else body


def delivery_focus(body: str) -> str:
    """Identify a timing or position question, including mixed requests."""
    if _POSITION.search(body):
        return "position"
    if (
        _hinglish_dispatch(body)
        or _PROGRESS.search(body)
        or _DEPARTURE.search(body)
        or _TRANSIT.search(body)
    ):
        return "progress"
    if (
        _ARRIVAL.search(body)
        or _HINGLISH_ARRIVAL.search(body)
        or _ARRIVAL_TIME.search(body)
        or _EVENT_DATE.search(body)
    ):
        return "arrival"
    return ""


def requires_review(body: str, focus: str) -> bool:
    """Separate shipment progress from destinations, payment and mixed questions."""
    # Keep phone and account numbers out of tracking. A labelled order
    # number and a yoga mat have unambiguous meanings in the same context.
    if (
        focus
        and _hinglish_dispatch(body)
        and _TRANSIT_CONFLICT.search(re.sub(r"\b(?:order number|yoga mat)\b", "item", body))
    ):
        return True
    if _DESTINATION.search(body) or _REFUND_TIMING.search(body):
        return True
    if re.search(r"\bcourier (?:office|branch|store|shop|pickup point)\b", body):
        return True
    if (
        focus == "progress" or _ARRIVAL_TIME.search(body) or _EVENT_DATE.search(body)
    ) and _OTHER_PROGRESS.search(body):
        return True
    if focus and _BUSINESS_HOURS.search(body):
        if re.search(r"\b(?:change|move|deliver to|leave at|instead|forward|hold|send to)\b", body):
            return True
        body = _BUSINESS_HOURS.sub("business hours", body)
    if not focus:
        return False
    # A request for an order or tracking number is distinct from a courier's number.
    body = re.sub(r"\b(?:order|tracking) number\b", "order", body)
    return bool(_OTHER_TOPIC.search(body) or REFUND.search(body) or re.search(r"\bnumber\b", body))
