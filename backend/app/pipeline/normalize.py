from __future__ import annotations

import re
import unicodedata

from app.core.validate import ALLOWED_TAGS

_TAG_STRIP_RE = re.compile(r"<[^<>\s]{1,24}>|\[[^\[\]\s]{1,24}\]")
_PUNCT_RE = re.compile(r"""[.,!?;:"'()\[\]{}<>\-–—…।॥/|\\₹]+""")
_SPACE_RE = re.compile(r"\s+")

_DIGIT_BLOCKS = (
    "०१२३४५६७८९",  # Devanagari
    "০১২৩৪৫৬৭৮৯",  # Bengali
    "૦૧૨૩૪૫૬૭૮૯",  # Gujarati
    "੦੧੨੩੪੫੬੭੮੯",  # Gurmukhi
    "௦௧௨௩௪௫௬௭௮௯",  # Tamil
    "౦౧౨౩౪౫౬౭౮౯",  # Telugu
    "೦೧೨೩೪೫೬೭೮೯",  # Kannada
    "൦൧൨൩൪൫൬൭൮൯",  # Malayalam
    "୦୧୨୩୪୫୬୭୮୯",  # Odia
)
_NATIVE_DIGIT_MAP = str.maketrans("".join(_DIGIT_BLOCKS), "0123456789" * len(_DIGIT_BLOCKS))

# Spoken Hindi number words -> integer values for QA normalization
_HINDI_UNITS: dict[str, int] = {
    "शून्य": 0, "जीरो": 0, "एक": 1, "दो": 2, "तीन": 3, "चार": 4, "पाँच": 5, "पांच": 5,
    "छह": 6, "छ": 6, "सात": 7, "आठ": 8, "नौ": 9, "दस": 10, "ग्यारह": 11, "बारह": 12,
    "तेरह": 13, "चौदह": 14, "पंद्रह": 15, "सोलह": 16, "सत्रह": 17, "अठारह": 18, "उन्नीस": 19,
    "बीस": 20, "पच्चीस": 25, "तीस": 30, "चालीस": 40, "अड़तालीस": 48, "पचास": 50,
    "साठ": 60, "सत्तर": 70, "अस्सी": 80, "नब्बे": 90, "निन्यानबे": 99, "निन्यानवे": 99,
}
_HINDI_MULTIPLIERS: dict[str, int] = {
    "सौ": 100,
    "हज़ार": 1000,
    "हजार": 1000,
    "लाख": 100000,
    "करोड़": 10000000,
}


def strip_tags(text: str) -> str:
    nfc = unicodedata.normalize("NFC", text or "")
    def _repl(match: re.Match[str]) -> str:
        tok = match.group(0)
        return " " if tok in ALLOWED_TAGS else tok
    return _SPACE_RE.sub(" ", _TAG_STRIP_RE.sub(_repl, nfc)).strip()


def collapse_indian_commas(text: str) -> str:
    return re.sub(r"(?<=\d),(?=\d)", "", text)


def hindi_number_words_to_digits(text: str) -> str:
    tokens = text.split()
    out: list[str] = []
    i = 0
    while i < len(tokens):
        if tokens[i] in _HINDI_UNITS or tokens[i] in _HINDI_MULTIPLIERS:
            total = 0
            current = 0
            consumed = 0
            j = i
            while j < len(tokens):
                tok = tokens[j]
                if tok in _HINDI_UNITS:
                    current += _HINDI_UNITS[tok]
                    consumed += 1
                elif tok in _HINDI_MULTIPLIERS:
                    mult = _HINDI_MULTIPLIERS[tok]
                    if current == 0:
                        current = 1
                    if mult >= 1000:
                        total += current * mult
                        current = 0
                    else:
                        current *= mult
                    consumed += 1
                else:
                    break
                j += 1
            if consumed > 0:
                out.append(str(total + current))
                i = j
                continue
        out.append(tokens[i])
        i += 1
    return " ".join(out)


def extract_numbers(text: str) -> list[int]:
    nfc = unicodedata.normalize("NFC", text or "").translate(_NATIVE_DIGIT_MAP)
    nfc = collapse_indian_commas(nfc)
    nfc = _PUNCT_RE.sub(" ", nfc)
    nfc = hindi_number_words_to_digits(nfc)
    return [int(m) for m in re.findall(r"\d+", nfc)]


def normalize_for_comparison(text: str, convert_hindi_numbers: bool = True) -> str:
    nfc = unicodedata.normalize("NFC", text or "")
    nfc = nfc.replace("\u200c", "").replace("\u200d", "")
    nfc = nfc.translate(_NATIVE_DIGIT_MAP)
    nfc = collapse_indian_commas(nfc)
    nfc = nfc.lower()
    nfc = _PUNCT_RE.sub(" ", nfc)
    nfc = _SPACE_RE.sub(" ", nfc).strip()
    if convert_hindi_numbers:
        nfc = hindi_number_words_to_digits(nfc)
    return nfc


def has_latin_to_indic_transliteration(reference_text: str, hypothesis_text: str) -> bool:
    """Detect when reference has Latin words/digits that STT rendered in Indic script or spoken words."""
    ref_latin = re.findall(r"[A-Za-z]{2,}", reference_text or "")
    hyp_latin = re.findall(r"[A-Za-z]{2,}", hypothesis_text or "")
    if len(ref_latin) > len(hyp_latin) and len(ref_latin) >= 1:
        return True
    # Also check if reference had digits that hypothesis spelled out as spoken words
    ref_digits = re.findall(r"\d+", (reference_text or "").translate(_NATIVE_DIGIT_MAP))
    hyp_digits = re.findall(r"\d+", (hypothesis_text or "").translate(_NATIVE_DIGIT_MAP))
    if ref_digits and not hyp_digits:
        return True
    return False


def _levenshtein(seq_a: list[str], seq_b: list[str]) -> int:
    if not seq_a:
        return len(seq_b)
    if not seq_b:
        return len(seq_a)
    prev = list(range(len(seq_b) + 1))
    for i, a in enumerate(seq_a, start=1):
        curr = [i] + [0] * len(seq_b)
        for j, b in enumerate(seq_b, start=1):
            cost = 0 if a == b else 1
            curr[j] = min(prev[j] + 1, curr[j - 1] + 1, prev[j - 1] + cost)
        prev = curr
    return prev[-1]


def compute_wer_cer(reference_text: str, hypothesis_text: str) -> tuple[str, str, float, float]:
    norm_ref = normalize_for_comparison(reference_text, convert_hindi_numbers=True)
    norm_hyp = normalize_for_comparison(hypothesis_text, convert_hindi_numbers=True)

    ref_words = norm_ref.split() if norm_ref else []
    hyp_words = norm_hyp.split() if norm_hyp else []
    wer = (_levenshtein(ref_words, hyp_words) / len(ref_words)) if ref_words else (0.0 if not hyp_words else 1.0)

    ref_chars = list(norm_ref.replace(" ", ""))
    hyp_chars = list(norm_hyp.replace(" ", ""))
    cer = (_levenshtein(ref_chars, hyp_chars) / len(ref_chars)) if ref_chars else (0.0 if not hyp_chars else 1.0)

    return norm_ref, norm_hyp, round(wer, 4), round(cer, 4)
