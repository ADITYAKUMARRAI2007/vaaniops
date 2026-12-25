from __future__ import annotations

import re
import unicodedata

from app.core.validate import ALLOWED_TAGS

_TAG_STRIP_RE = re.compile(r"<[^<>\s]{1,24}>|\[[^\[\]\s]{1,24}\]")
_PUNCT_RE = re.compile(r"""[.,!?;:"'()\[\]{}<>\-–—…।॥/|\\]+""")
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


def strip_tags(text: str) -> str:
    nfc = unicodedata.normalize("NFC", text or "")
    def _repl(match: re.Match[str]) -> str:
        tok = match.group(0)
        return " " if tok in ALLOWED_TAGS else tok
    return _SPACE_RE.sub(" ", _TAG_STRIP_RE.sub(_repl, nfc)).strip()


def normalize_for_comparison(text: str) -> str:
    nfc = unicodedata.normalize("NFC", text or "")
    # Remove ZWJ/ZWNJ for fair comparison only
    nfc = nfc.replace("\u200c", "").replace("\u200d", "")
    nfc = nfc.translate(_NATIVE_DIGIT_MAP)
    nfc = nfc.lower()
    nfc = _PUNCT_RE.sub(" ", nfc)
    return _SPACE_RE.sub(" ", nfc).strip()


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
    norm_ref = normalize_for_comparison(reference_text)
    norm_hyp = normalize_for_comparison(hypothesis_text)

    ref_words = norm_ref.split() if norm_ref else []
    hyp_words = norm_hyp.split() if norm_hyp else []
    wer = (_levenshtein(ref_words, hyp_words) / len(ref_words)) if ref_words else (0.0 if not hyp_words else 1.0)

    ref_chars = list(norm_ref.replace(" ", ""))
    hyp_chars = list(norm_hyp.replace(" ", ""))
    cer = (_levenshtein(ref_chars, hyp_chars) / len(ref_chars)) if ref_chars else (0.0 if not hyp_chars else 1.0)

    return norm_ref, norm_hyp, round(wer, 4), round(cer, 4)
