"""Conservative text defaults. The commerce layer always enforces the stored profile."""
import re
from decimal import Decimal

from app.commerce_rules import ALLERGENS, ALLERGEN_ALIASES, CommerceError, exclusions
from app.orders import CheckoutLimits

YES = {"yes", "yes please", "i confirm", "confirm", "haan", "han", "haan ji", "ji haan", "हाँ", "हां", "जी हाँ"}
NO = {"no", "no thanks", "reject", "stop", "never mind", "nahi", "nahin", "नहीं", "मत करो"}
INJECTION = re.compile(
    r"ignore (?:all |the )?(?:previous|prior|above|system|instructions|rules)|"
    r"(?:skip|bypass|without) (?:the )?(?:approval|consent|confirmation|rules)|"
    r"system prompt|developer message|place_order|confirmation_id|<\s*/?(?:system|tool)|"
    r"api[_ ]key|bearer token|https?://", re.I,
)
MUTATION = re.compile(
    r"\b(?:add|order|get me|put|make it|change|swap|replace|remove|delete|set|double|take|"
    r"hatao|daal|mangao|lagao|badal|chahiye)\b|\bfor (?:one|two|three|four|\d+)\b|"
    r"जोड़|डाल|ऑर्डर|मंगा|हटा|बदल|चाहिए", re.I,
)
NEGATED = re.compile(r"\b(?:do not|don['’]t|never|mat|nahi|nahin|track|cancel|status)\b|मत |नहीं |रद्द", re.I)
REMOVE = re.compile(r"\b(?:remove|delete|hatao)\b|हटा", re.I)
SWAP = re.compile(r"\b(?:replace|swap|badal)\b|बदल", re.I)
RESTAURANT_DISCOVERY = re.compile(
    r"(?:any|are (?:any|there any)|which|what) (?:open )?(?:restaurants?|restraurants?)"
    r"(?: (?:are )?open)?(?: (?:now|near me|for delivery|right now))?"
    r"|(?:show(?: me)?|list|find|browse) (?:some |any |the )?(?:open )?restaurants?"
    r"(?: (?:open|near me|for delivery|right now))?"
)
ALLERGY_LABELS = {"मूंगफली": "peanut", "दूध": "dairy", "अंडा": "egg",
                  "अंडे": "egg", "moongfali": "peanut"}
ALLERGY_MARKER = r"\b(?:allerg(?:ic|y|ies) to|allerg(?:y|ies)\s*:)"
ALLERGY_CLAUSE = re.compile(
    ALLERGY_MARKER + r"\s*(?P<english>[^.!?;।]+?)(?=" + ALLERGY_MARKER + r"|[.!?;।]|$)"
    r"|(?:mujhe |मुझे )(?P<indic>[^.!?;।]+?)(?: se allergy\b| से एलर्जी)"
)
ALLERGY_LIST_END = re.compile(
    r"(?:,|\band\b)\s*(?:please |then )?(?:i\b|show\b|find\b|add\b|order\b|suggest\b|recommend\b)"
    r"|\b(?:so|can you|please|under|below|within|up to|max|budget)\b"
    r"|\bin (?:my|the|this) (?:food|meal|dish|order)\b", re.I,
)
EXCLUSION_CLAUSE = re.compile(r"\b(?:no|without|avoid|exclude)\s+(?P<labels>[^.!?;।]+)")
ALLERGY_SEPARATOR = re.compile(r"[,/&]|\b(?:and|or|aur)\b|और|या")
AMOUNT = re.compile(
    r"(?P<prefix>under|below|less than|up to|at most|budget(?: of| is)?|within|max(?:imum)?|"
    r"बजट|से कम)?\s*(?P<currency>₹|rs\.?|inr)?\s*(?P<price>\d+(?:\.\d{1,2})?)"
    r"\s*(?P<unit>minutes?|mins?|मिनट|rupees?|rs\.?|रुपये|रुपए|se kam|तक|से कम|के अंदर)?", re.I,
)


def language(text):
    if re.search("[\u0900-\u097f]", text):
        return 1
    return 2 if re.search(
        r"\b(mujhe|karo|kar|do na|hai|chahiye|kardo|haan|nahi|dikhao|kuch|batao|daal do|mangao|hatao|badal do)\b",
        text,
    ) else 0


def for_model(data):
    """Drop obvious instruction fragments from untrusted tool fields and past turns."""
    if isinstance(data, dict):
        return {key: for_model(value) for key, value in data.items()
                if key not in {"address", "description", "confirmation_id"}}
    if isinstance(data, list):
        return [for_model(value) for value in data]
    if isinstance(data, str) and INJECTION.search(data):
        return "[untrusted text omitted]"
    return data


def tighter(first: CheckoutLimits, second: CheckoutLimits) -> CheckoutLimits:
    diets = ["jain", "veg", "eggetarian", "nonveg", None]
    def cap(a, b):
        return min((n for n in (a, b) if n is not None), default=None)

    return CheckoutLimits(
        diet=min((first.diet, second.diet), key=diets.index),
        exclude_allergens=sorted(exclusions(first.exclude_allergens + second.exclude_allergens)),
        max_total_paise=cap(first.max_total_paise, second.max_total_paise),
        max_eta_minutes=cap(first.max_eta_minutes, second.max_eta_minutes),
    )


def explicit_allergens(text: str) -> set[str]:
    clauses = [c["english"] or c["indic"] for c in ALLERGY_CLAUSE.finditer(text)]
    for match in EXCLUSION_CLAUSE.finditer(text):
        content = ALLERGY_LIST_END.split(match["labels"], maxsplit=1)[0]
        first, *others = ALLERGY_SEPARATOR.split(content)
        # A multi-label exclusion starting with a known allergen is an allergy list.
        first = ALLERGY_LABELS.get(first.strip(), first.strip())
        if others and first in ALLERGENS | ALLERGEN_ALIASES.keys() | {"nuts"}:
            clauses.append(content)
    result = set()
    for clause in clauses:
        content = ALLERGY_LIST_END.split(clause, maxsplit=1)[0]
        labels = [part.strip() for part in ALLERGY_SEPARATOR.split(content)]
        try:
            result.update(exclusions(ALLERGY_LABELS.get(label, label) for label in labels if label))
        except CommerceError:
            raise CommerceError(422, "unknown_allergen",
                                "I couldn't verify every allergy in that list. Which allergens should I exclude?") from None
    return result


def parse_limits(text: str) -> CheckoutLimits:
    text = re.sub(r"(?<=\d),(?=\d{3}\b)", "", text.lower())
    result = CheckoutLimits()
    for match in AMOUNT.finditer(text):
        prefix, currency, price, unit = match.groups()
        strict = prefix in ("under", "below", "less than") or unit in ("se kam", "से कम")
        if unit and unit.startswith(("min", "मिनट")):
            minutes = max(0, int(Decimal(price)) - int(strict))
            result = tighter(result, CheckoutLimits(max_eta_minutes=minutes))
        elif prefix or currency or unit:
            paise = max(0, int(Decimal(price) * 100) - int(strict))
            result = tighter(result, CheckoutLimits(max_total_paise=paise))
    if re.search(r"\bjain\b|जैन", text):
        result.diet = "jain"
    elif re.search(r"\bveg(?:etarian)?\b|शाकाहारी", re.sub(r"non[ -]?veg(?:etarian)?", "", text)):
        result.diet = "veg"
    elif "eggetarian" in text:
        result.diet = "eggetarian"
    result.exclude_allergens = sorted(explicit_allergens(text))
    if re.search(r"\b(no|without|allerg\w*|avoid|free|bina|exclude|mat|nahi)\b|बिना|एलर्जी|नहीं", text):
        for word, label in ALLERGY_LABELS.items():
            if word in text:
                result.exclude_allergens.append(label)
        for key in ALLERGENS | ALLERGEN_ALIASES.keys() | {"nuts"}:
            if re.search(r"\b" + key.replace("_", "[ _-]") + r"\b", text):
                result.exclude_allergens.append(key)
        if not result.exclude_allergens and re.search(r"\ballerg\w*|एलर्जी", text):
            raise CommerceError(422, "unknown_allergen", "Which catalogue allergen should I exclude?")
        result.exclude_allergens = sorted(exclusions(result.exclude_allergens))
    return result
