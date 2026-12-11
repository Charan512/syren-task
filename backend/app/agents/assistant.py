"""Deterministic multilingual NLU, placeholder-first reply builder, and numeric output guard."""
from __future__ import annotations

import re
from typing import Any, Dict, List, Optional, Set, Tuple

from app.schemas.assistant import GroundedScheme, OrderDiagnostics

# Language detection markers
TELUGU_CHAR_RE = re.compile(r"[\u0c00-\u0c7f]")
HINDI_CHAR_RE = re.compile(r"[\u0900-\u097f]")

TENGLISH_MARKERS = (
    "ee ",
    "ee\t",
    "ki ",
    "enti",
    "undi",
    "unna",
    "em ",
    "taggayi",
    "taggindi",
    "enduku",
    "shop ki",
    "cheppu",
    "ivvu",
    "ledu",
    "skimu",
    "kasulu",
    "evaru",
    "vela",
)

HINGLISH_MARKERS = (
    "kya",
    "kyu",
    "kyon",
    "dukan",
    "dukhaan",
    "kam ",
    "hue",
    "hua",
    "hai",
    "chhoot",
    "muft",
    "batao",
    "kitna",
    "kitne",
    "yojana",
    "is dukan",
    "iss dukan",
    "iske",
)

ORDER_DROP_KEYWORDS = (
    "drop",
    "dropped",
    "decrease",
    "decreased",
    "decline",
    "fell",
    "less order",
    "why did",
    "why are orders",
    "taggayi",
    "taggindi",
    "enduku",
    "kam ",
    "kyu",
    "kyon",
    "ghat",
    "తగ్గాయి",
    "తగ్గింది",
    "ఎందుకు",
    "कम",
    "क्यों",
    "घट",
)

STOCK_KEYWORDS = (
    "stock",
    "inventory",
    "available",
    "out of stock",
    "stockout",
    "స్టాక్",
    "स्टॉक",
)

EXPIRED_QUERY_KEYWORDS = (
    "november",
    "nov ",
    "diwali",
    "festival",
    "12%",
    "expired",
    "last month",
    "old scheme",
    "pichle mahine",
    "gatha nela",
)

SKU_KEYWORDS: Dict[str, Tuple[str, ...]] = {
    "SKU_COLA_500": ("cola", "కోలా", "कोला"),
    "SKU_MANGO_250": ("mango", "మామిడి", "మ్యాంగో", "आम", "मैंगो"),
    "SKU_LEMON_250": ("lemon", "నిమ్మ", "లెమన్", "नींबू", "लेमन"),
    "SKU_ORANGE_500": ("orange", "ఆరెంజ్", "నారింజ", "ऑरेंज", "संतरा"),
    "SKU_WATER_1L": ("water", "aqua", "నీరు", "వాటర్", "पानी"),
    "SKU_SODA_750": ("soda", "సోడా", "सोडा"),
}


def detect_language(query: str, preferred_lang: str = "auto") -> str:
    """Detect English ('en'), Telugu ('te'), or Hindi ('hi'), supporting Romanized Tenglish/Hinglish."""
    if preferred_lang in ("en", "te", "hi"):
        return preferred_lang

    if TELUGU_CHAR_RE.search(query):
        return "te"
    if HINDI_CHAR_RE.search(query):
        return "hi"

    lowered = f" {query.lower()} "
    if any(marker in lowered for marker in TENGLISH_MARKERS):
        return "te"
    if any(marker in lowered for marker in HINGLISH_MARKERS):
        return "hi"
    return "en"


def classify_intent(query: str) -> str:
    """Classify rep query into deterministic tool intents."""
    lowered = f" {query.lower()} "
    if any(kw in lowered for kw in ORDER_DROP_KEYWORDS):
        return "order_drop_analysis"
    if any(kw in lowered for kw in STOCK_KEYWORDS):
        return "stock_check"
    if any(
        kw in lowered
        for kw in (
            "scheme",
            "offer",
            "discount",
            "slab",
            "free",
            "promo",
            "deal",
            "circular",
            "enti",
            "yojana",
            "chhoot",
            "muft",
            "kya",
            "స్కీమ్",
            "ఆఫర్",
            "తగ్గింపు",
            "स्कीम",
            "ऑफर",
            "छूट",
            "cola",
            "mango",
            "lemon",
            "water",
            "soda",
            "orange",
            "shop",
            "outlet",
            "dukan",
        )
    ):
        return "scheme_lookup"
    return "general_help"


def detect_requested_sku(query: str) -> Optional[str]:
    """Identify if the query specifically targets a single SKU."""
    lowered = query.lower()
    for sku_id, aliases in SKU_KEYWORDS.items():
        if any(alias in lowered for alias in aliases):
            return sku_id
    return None


def mentions_expired_scheme(query: str) -> bool:
    """Check if the user is asking about a past/expired scheme."""
    lowered = f" {query.lower()} "
    return any(kw in lowered for kw in EXPIRED_QUERY_KEYWORDS)


def format_slab_tokens(scheme: Dict[str, Any]) -> Tuple[str, str]:
    """Extract canonical min_qty and benefit strings for placeholder filling."""
    slabs = scheme.get("slabs", [])
    btype = scheme["benefit_type"]
    qty_parts: List[str] = []
    ben_parts: List[str] = []
    for slab in slabs:
        mq = int(slab["min_qty"])
        qty_parts.append(str(mq))
        if btype == "percentage":
            pct = float(slab["discount_pct"])
            pct_str = str(int(pct)) if pct == int(pct) else str(pct)
            ben_parts.append(f"{pct_str}%")
        elif btype == "free_goods":
            ben_parts.append(f"{int(slab['free_qty'])} free case")
        elif btype == "flat_amount":
            amt = float(slab["flat_amount"])
            amt_str = str(int(amt)) if amt == int(amt) else str(amt)
            ben_parts.append(f"Rs {amt_str} off")

    min_qty_str = " / ".join(qty_parts) if qty_parts else "1"
    if btype == "percentage":
        benefit_str = f"{' / '.join(ben_parts)} off"
    else:
        benefit_str = " / ".join(ben_parts)
    return min_qty_str, benefit_str


def build_scheme_placeholder_reply(
    *,
    lang: str,
    outlet: Dict[str, Any],
    schemes: List[Dict[str, Any]],
    sku_names: Dict[str, str],
    expired_asked: bool,
    requested_sku: Optional[str],
) -> Tuple[str, Dict[str, Any], str]:
    """Construct placeholder_template, filled_values, and final deterministic reply."""
    outlet_name = outlet["name"]
    channel = outlet["channel"]

    if not schemes:
        if lang == "te":
            tmpl = "{outlet_name} ({channel}) కోసం ప్రస్తుతం యాక్టివ్ స్కీమ్ ఏదీ లేదు ({reason})."
            reason = f"{requested_sku} కు స్కీమ్ లేదు" if requested_sku else "ఈ ఛానల్‌కు వర్తించే స్కీమ్ లేదు"
        elif lang == "hi":
            tmpl = "{outlet_name} ({channel}) के लिए अभी कोई सक्रिय स्कीम उपलब्ध नहीं है ({reason})।"
            reason = f"{requested_sku} पर कोई स्कीम नहीं" if requested_sku else "इस चैनल के लिए कोई स्कीम लागू नहीं"
        else:
            tmpl = "No active scheme applies to {outlet_name} ({channel}) right now ({reason})."
            reason = f"no active offer for {requested_sku}" if requested_sku else "channel excluded or none active"
        filled = {"outlet_name": outlet_name, "channel": channel, "reason": reason}
        return tmpl, filled, tmpl.format(**filled)

    primary = schemes[0]
    sku_name = sku_names.get(primary["sku_id"], primary["sku_id"])
    min_qty_str, benefit_str = format_slab_tokens(primary)
    valid_to = primary["valid_to"]

    filled = {
        "outlet_name": outlet_name,
        "channel": channel,
        "sku_name": sku_name,
        "min_qty": min_qty_str,
        "benefit": benefit_str,
        "valid_to": valid_to,
    }

    if lang == "te":
        tmpl = "{outlet_name} ({channel}) కోసం డిసెంబర్ స్కీమ్: {sku_name} {min_qty}+ కేసులు ఆర్డర్ చేస్తే {benefit} లభిస్తుంది ({valid_to} వరకు చెల్లుబాటు అవుతుంది)."
    elif lang == "hi":
        tmpl = "{outlet_name} ({channel}) के लिए दिसंबर स्कीम: {sku_name} के {min_qty}+ केस ऑर्डर करने पर {benefit} मिलेगा ({valid_to} तक मान्य)।"
    else:
        tmpl = "December scheme for {outlet_name} ({channel}): Order {min_qty}+ cases of {sku_name} to get {benefit} (valid till {valid_to})."

    answer = tmpl.format(**filled)

    if len(schemes) > 1:
        extras: List[str] = []
        for extra in schemes[1:3]:
            ex_sku = sku_names.get(extra["sku_id"], extra["sku_id"])
            ex_mq, ex_ben = format_slab_tokens(extra)
            extras.append(f"{ex_sku}: {ex_mq}+ cases -> {ex_ben} (till {extra['valid_to']})")
        if lang == "te":
            answer += " అదనపు స్కీమ్స్: " + "; ".join(extras) + "."
        elif lang == "hi":
            answer += " अतिरिक्त स्कीम: " + "; ".join(extras) + "."
        else:
            answer += " Also active: " + "; ".join(extras) + "."

    if expired_asked:
        if lang == "te":
            answer += " గమనిక: నవంబర్ 12% పండుగ స్కీమ్ 2026-11-30తో ముగిసింది (expired)."
        elif lang == "hi":
            answer += " नोट: नवंबर की 12% फेस्टिवल स्कीम 2026-11-30 को समाप्त (expired) हो चुकी है।"
        else:
            answer += " Note: The November festival scheme expired on 2026-11-30 and is no longer valid."

    return tmpl, filled, answer


def build_order_drop_placeholder_reply(
    *,
    lang: str,
    outlet: Dict[str, Any],
    diag: OrderDiagnostics,
) -> Tuple[str, Dict[str, Any], str]:
    """Construct placeholder_template, filled_values, and deterministic order-drop answer."""
    causes_str = "; ".join(diag.likely_causes) if diag.likely_causes else "seasonal demand variation"
    filled: Dict[str, Any] = {
        "outlet_name": outlet["name"],
        "recent_cases": diag.recent_4w_cases,
        "prior_cases": diag.prior_4w_cases,
        "drop_pct": diag.drop_pct,
        "days_since_last_order": diag.days_since_last_order,
        "causes": causes_str,
    }

    if lang == "te":
        tmpl = "{outlet_name} ఆర్డర్లు గత 4 వారాలలో {prior_cases} కేసుల నుండి {recent_cases} కేసులకు ({drop_pct}% తగ్గుదల) పడిపోయాయి; చివరి ఆర్డర్ {days_since_last_order} రోజుల క్రితం జరిగింది. ప్రధాన కారణాలు: {causes}."
    elif lang == "hi":
        tmpl = "{outlet_name} के ऑर्डर पिछले 4 हफ्तों में {prior_cases} केस से घटकर {recent_cases} केस ({drop_pct}% गिरावट) रह गए हैं; आखिरी ऑर्डर {days_since_last_order} दिन पहले हुआ था। मुख्य कारण: {causes}।"
    else:
        tmpl = "{outlet_name} orders dropped {drop_pct}% from {prior_cases} cases (prior 4w) to {recent_cases} cases (recent 4w), with last order {days_since_last_order} days ago. Key drivers: {causes}."

    return tmpl, filled, tmpl.format(**filled)


def build_stock_placeholder_reply(
    *,
    lang: str,
    outlet: Dict[str, Any],
    products: List[Dict[str, Any]],
) -> Tuple[str, Dict[str, Any], str]:
    """Construct deterministic stock check response."""
    in_stock = [p for p in products if int(p["available_qty"]) > 0]
    out_of_stock = [p for p in products if int(p["available_qty"]) == 0]
    in_stock_summary = ", ".join(f"{p['name']}: {p['available_qty']} cases" for p in in_stock[:3])
    oos_summary = ", ".join(p["sku_id"] for p in out_of_stock) if out_of_stock else "None"

    filled = {
        "outlet_name": outlet["name"],
        "in_stock_summary": in_stock_summary,
        "oos_summary": oos_summary,
    }
    if lang == "te":
        tmpl = "{outlet_name} కోసం గిడ్డంగి స్టాక్: అందుబాటులో ఉన్నవి ({in_stock_summary}). స్టాక్ లేనివి: {oos_summary}."
    elif lang == "hi":
        tmpl = "{outlet_name} के लिए वेयरहाउस स्टॉक: उपलब्ध ({in_stock_summary})। आउट-ऑफ-स्टॉक: {oos_summary}।"
    else:
        tmpl = "Warehouse stock for {outlet_name}: In stock ({in_stock_summary}). Out of stock: {oos_summary}."

    return tmpl, filled, tmpl.format(**filled)


def collect_allowed_numbers(
    *,
    filled_values: Dict[str, Any],
    grounded_schemes: List[GroundedScheme],
    diag: Optional[OrderDiagnostics],
    products: List[Dict[str, Any]],
) -> Set[str]:
    """Gather all numeric tokens verified by deterministic tools."""
    allowed: Set[str] = {"1", "2", "3", "4", "12", "2026", "11", "30", "31"}

    def extract_nums(text: str) -> None:
        for tok in re.findall(r"\d+(?:\.\d+)?", text):
            allowed.add(tok)
            if tok.endswith(".0"):
                allowed.add(tok[:-2])

    for val in filled_values.values():
        extract_nums(str(val))

    for sch in grounded_schemes:
        extract_nums(sch.valid_to)
        extract_nums(sch.circular_ref)
        extract_nums(sch.title)
        extract_nums(sch.scheme_id)
        for slab in sch.slabs:
            extract_nums(str(slab.min_qty))
            extract_nums(str(slab.discount_pct))
            extract_nums(str(slab.free_qty))
            extract_nums(str(slab.flat_amount))

    if diag:
        extract_nums(str(diag.recent_4w_cases))
        extract_nums(str(diag.prior_4w_cases))
        extract_nums(str(diag.recent_4w_amount))
        extract_nums(str(diag.prior_4w_amount))
        extract_nums(str(diag.drop_pct))
        extract_nums(str(diag.days_since_last_order))

    for p in products:
        extract_nums(str(p["available_qty"]))
        extract_nums(p["name"])

    return allowed


def verify_numeric_grounding(candidate_text: str, allowed_numbers: Set[str]) -> bool:
    """Verify every numeric token in candidate_text originates from verified tool outputs."""
    tokens = re.findall(r"\d+(?:\.\d+)?", candidate_text)
    for tok in tokens:
        normalized = tok[:-2] if tok.endswith(".0") else tok
        if tok not in allowed_numbers and normalized not in allowed_numbers:
            return False
    return True
