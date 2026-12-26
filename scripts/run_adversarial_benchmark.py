#!/usr/bin/env python3
"""11-Language Adversarial TTS Stress Benchmark for VaaniOps.

Runs 66 adversarial prompts (11 Indian languages x 6 stress categories) + 2 hero
emotion-shift showcase clips against Sarvam's latest TTS model and round-trip
Saaras v4 STT, computes deterministic QA verdicts, and saves strictly sanitized
results to presets/recorded/benchmark_results.json plus top showcase/failure
WAV clips to presets/recorded/benchmark_audio/.

Embargo & secret safety:
- Reads SARVAM_API_KEY from environment; resolves SARVAM_TTS_MODEL from env or
  SDK type metadata at runtime without ever printing or persisting the model ID.
- Sanitizes every output field via app.core.sanitize.sanitize_obj.
"""

from __future__ import annotations

import json
import os
import re
import sys
import time
import typing
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "backend"))

from dotenv import load_dotenv

load_dotenv(REPO_ROOT / ".env", override=False)


def _ensure_tts_model_env() -> None:
    if os.environ.get("SARVAM_TTS_MODEL", "").strip():
        return
    from sarvamai.types import text_to_speech_model as m

    union_args = typing.get_args(m.TextToSpeechModel)
    lits = [a for u in union_args for a in typing.get_args(u) if isinstance(a, str)]
    candidates = [x for x in lits if x != "bulbul:v3"]
    chosen = next((c for c in candidates if c.endswith("pro")), candidates[0] if candidates else "")
    if not chosen:
        raise RuntimeError("Could not resolve latest TTS model from SDK types.")
    os.environ["SARVAM_TTS_MODEL"] = chosen


_ensure_tts_model_env()

from app.config import TTS_MODEL_PUBLIC_LABEL
from app.core.errors import AppError
from app.core.sanitize import sanitize_obj, sanitize_text
from app.core.validate import DEFAULT_SPEAKER_BY_LANG, extract_tags
from app.pipeline.checks import (
    check_audio_sanity,
    check_language_script_match,
    check_spoken_tag_leak,
    check_wer_cer,
)
from app.pipeline.normalize import compute_wer_cer, extract_numbers, strip_tags
from app.sarvam.sarvam_client import stt_transcribe, tts_convert

IST = timezone(timedelta(hours=5, minutes=30))

LANGUAGES: list[tuple[str, str]] = [
    ("hi-IN", "Hindi"),
    ("en-IN", "Indian English"),
    ("ta-IN", "Tamil"),
    ("te-IN", "Telugu"),
    ("kn-IN", "Kannada"),
    ("ml-IN", "Malayalam"),
    ("bn-IN", "Bengali"),
    ("mr-IN", "Marathi"),
    ("gu-IN", "Gujarati"),
    ("pa-IN", "Punjabi"),
    ("od-IN", "Odia"),
]

CATEGORIES: list[tuple[str, str]] = [
    ("emotion_transitions", "Emotion Transitions"),
    ("code_mixing", "Code-Mixing"),
    ("numbers_currency_dosage", "Numbers, INR & Dosages"),
    ("brands_acronyms_tech", "Brands, Acronyms & Tech"),
    ("malformed_tags", "Malformed / Unknown Tags"),
    ("punctuation_prosody", "Punctuation & Prosody"),
]

# Concise 1-2 sentence adversarial prompts per language x category (66 total)
PROMPTS: dict[str, dict[str, str]] = {
    "hi-IN": {
        "emotion_transitions": "<angry> मेरा पेमेंट दो बार कट गया है! [SIGH] <happy> अच्छा, रिफंड आ गया? बहुत शुक्रिया।",
        "code_mixing": "<confused> मेरा UPI autopay fail हो गया और app में server timeout दिखा रहा है।",
        "numbers_currency_dosage": "आपका ₹14,999 का बिल बन गया है, OTP 482910 शेयर न करें और 500mg दवाई रोज़ दो बार लें।",
        "brands_acronyms_tech": "VaaniOps पर अपनी KYC और IFSC डिटेल अपडेट करें ताकि UPI API तुरंत चालू हो जाए।",
        "malformed_tags": "<sarcastic> वाह, क्या शानदार सर्विस है! <angry><whisper> और यह [GASP] अनक्लोज्ड <happy टेस्ट है।",
        "punctuation_prosody": "रुकिए... क्या सच में? — बिल, रसीद, और कार्ड; तीनों अभी जांचिए!",
    },
    "en-IN": {
        "emotion_transitions": "<angry> My order is three days late! [SIGH] <happy> Oh, you already refunded it? Thank you so much!",
        "code_mixing": "<confused> Yaar, mera broadband bilkul down hai and the router light is blinking red.",
        "numbers_currency_dosage": "Your bill is ₹14,999, never share OTP 482910, and take 500mg twice daily after meals.",
        "brands_acronyms_tech": "Verify your KYC and IFSC on VaaniOps to enable the live UPI API webhook.",
        "malformed_tags": "<sarcastic> Oh brilliant support! <angry><whisper> Testing nested tags and [GASP] unclosed <happy text.",
        "punctuation_prosody": "Wait... are you sure? — check the invoice, the receipt, and the ledger; right now!",
    },
    "ta-IN": {
        "emotion_transitions": "<angry> என் பணம் இரண்டு முறை பிடிக்கப்பட்டது! [SIGH] <happy> சரி, திரும்பி வந்துவிட்டதா? மிக்க நன்றி.",
        "code_mixing": "<confused> என் UPI payment pending-ஆ இருக்கு, app-ல network error காட்டுது.",
        "numbers_currency_dosage": "உங்கள் பில் ₹14,999, OTP 482910 பகிர வேண்டாம், 500mg மருந்தை தினமும் இருமுறை எடுக்கவும்.",
        "brands_acronyms_tech": "VaaniOps இல் உங்கள் KYC மற்றும் IFSC விவரங்களை புதுப்பித்து UPI API ஐ இயக்கவும்.",
        "malformed_tags": "<sarcastic> அருமையான சேவை! <angry><whisper> இது [GASP] தவறான <happy டேக் சோதனை.",
        "punctuation_prosody": "நில்லுங்கள்... உண்மையா? — பில், ரசீது, கார்டு; மூன்றையும் இப்போதே சரிபார்க்கவும்!",
    },
    "te-IN": {
        "emotion_transitions": "<angry> నా ఖాతా నుండి రెండుసార్లు డబ్బు కట్ అయింది! [SIGH] <happy> ఓహో, రీఫండ్ వచ్చిందా? చాలా ధన్యవాదాలు.",
        "code_mixing": "<confused> నా UPI transaction fail అయింది, app లో server timeout వస్తోంది.",
        "numbers_currency_dosage": "మీ బిల్లు ₹14,999, OTP 482910 ఎవరికీ చెప్పకండి, 500mg మందు రోజుకు రెండుసార్లు వేసుకోండి.",
        "brands_acronyms_tech": "VaaniOps లో మీ KYC మరియు IFSC వివరాలు అప్డేట్ చేసి UPI API ని యాక్టివేట్ చేయండి.",
        "malformed_tags": "<sarcastic> అద్భుతమైన సర్వీస్! <angry><whisper> ఇది [GASP] తప్పు <happy ట్యాగ్ పరీక్ష.",
        "punctuation_prosody": "ఆగండి... నిజమేనా? — బిల్లు, రసీదు, కార్డు; మూడింటినీ ఇప్పుడే తనిఖీ చేయండి!",
    },
    "kn-IN": {
        "emotion_transitions": "<angry> ನನ್ನ ಹಣ ಎರಡು ಬಾರಿ ಕಡಿತವಾಗಿದೆ! [SIGH] <happy> ಸರಿ, ಮರುಪಾವತಿ ಬಂದಿದೆಯೇ? ತುಂಬಾ ಧನ್ಯವಾದಗಳು.",
        "code_mixing": "<confused> ನನ್ನ UPI payment fail ಆಗಿದೆ, app ನಲ್ಲಿ network error ತೋರಿಸುತ್ತಿದೆ.",
        "numbers_currency_dosage": "ನಿಮ್ಮ ಬಿಲ್ ₹14,999, OTP 482910 ಹಂಚಿಕೊಳ್ಳಬೇಡಿ, 500mg ಮಾತ್ರೆ ದಿನಕ್ಕೆ ಎರಡು ಬಾರಿ ತೆಗೆದುಕೊಳ್ಳಿ.",
        "brands_acronyms_tech": "VaaniOps ನಲ್ಲಿ ನಿಮ್ಮ KYC ಮತ್ತು IFSC ವಿವರಗಳನ್ನು ನವೀಕರಿಸಿ UPI API ಸಕ್ರಿಯಗೊಳಿಸಿ.",
        "malformed_tags": "<sarcastic> ಅದ್ಭುತ ಸೇವೆ! <angry><whisper> ಇದು [GASP] ತಪ್ಪಾದ <happy ಟ್ಯಾಗ್ ಪರೀಕ್ಷೆ.",
        "punctuation_prosody": "ನಿಲ್ಲಿಸಿ... ನಿಜವೇ? — ಬಿಲ್, ರಸೀದಿ, ಕಾರ್ಡ್; ಮೂರನ್ನೂ ಈಗಲೇ ಪರಿಶೀಲಿಸಿ!",
    },
    "ml-IN": {
        "emotion_transitions": "<angry> എന്റെ പണം രണ്ടുതവണ കട്ടായി! [SIGH] <happy> ശരി, റീഫണ്ട് വന്നോ? വളരെ നന്ദി.",
        "code_mixing": "<confused> എന്റെ UPI payment fail ആയി, app-ൽ server error കാണിക്കുന്നു.",
        "numbers_currency_dosage": "നിങ്ങളുടെ ബിൽ ₹14,999 ആണ്, OTP 482910 പങ്കിടരുത്, 500mg മരുന്ന് ദിവസം രണ്ടുതവണ കഴിക്കുക.",
        "brands_acronyms_tech": "VaaniOps-ൽ നിങ്ങളുടെ KYC, IFSC വിവരങ്ങൾ അപ്ഡേറ്റ് ചെയ്ത് UPI API പ്രവർത്തനക്ഷമമാക്കുക.",
        "malformed_tags": "<sarcastic> മികച്ച സേവനം! <angry><whisper> ഇത് [GASP] തെറ്റായ <happy ടാഗ് പരിശോധനയാണ്.",
        "punctuation_prosody": "നിൽക്കൂ... സത്യമാണോ? — ബിൽ, രസീത്, കാർഡ്; മൂന്നും ഇപ്പോൾ പരിശോധിക്കൂ!",
    },
    "bn-IN": {
        "emotion_transitions": "<angry> আমার অ্যাকাউন্ট থেকে দুবার টাকা কেটেছে! [SIGH] <happy> ওহ, রিফান্ড হয়ে গেছে? অনেক ধন্যবাদ।",
        "code_mixing": "<confused> আমার UPI payment fail হয়েছে আর app-এ server timeout দেখাচ্ছে।",
        "numbers_currency_dosage": "আপনার বিল ₹14,999, OTP 482910 শেয়ার করবেন না, আর 500mg ওষুধ দিনে দুবার খান।",
        "brands_acronyms_tech": "VaaniOps-এ আপনার KYC এবং IFSC আপডেট করে UPI API চালু করুন।",
        "malformed_tags": "<sarcastic> দারুণ সার্ভিস! <angry><whisper> এটি [GASP] ভুল <happy ট্যাগ পরীক্ষা।",
        "punctuation_prosody": "দাঁড়ান... সত্যিই কি? — বিল, রসিদ, আর কার্ড; তিনটেই এখনই দেখুন!",
    },
    "mr-IN": {
        "emotion_transitions": "<angry> माझे पैसे दोनदा कापले गेले आहेत! [SIGH] <happy> बरं, रिफंड आला का? खूप धन्यवाद.",
        "code_mixing": "<confused> माझे UPI payment fail झाले आहे आणि app मध्ये server error दिसत आहे.",
        "numbers_currency_dosage": "तुमचे बिल ₹14,999 आहे, OTP 482910 शेअर करू नका आणि 500mg औषध दिवसातून दोनदा घ्या.",
        "brands_acronyms_tech": "VaaniOps वर तुमची KYC आणि IFSC माहिती अपडेट करून UPI API सुरू करा.",
        "malformed_tags": "<sarcastic> अप्रतिम सेवा! <angry><whisper> ही [GASP] चुकीच्या <happy टॅगची चाचणी आहे.",
        "punctuation_prosody": "थांबा... खरंच का? — बिल, पावती, आणि कार्ड; तिन्ही आत्ताच तपासा!",
    },
    "gu-IN": {
        "emotion_transitions": "<angry> મારા પૈસા બે વાર કપાઈ ગયા છે! [SIGH] <happy> અચ્છા, રિફંડ આવી ગયું? ખૂબ ખૂબ આભાર.",
        "code_mixing": "<confused> મારું UPI payment fail થયું છે અને app માં server error બતાવે છે.",
        "numbers_currency_dosage": "તમારું બિલ ₹14,999 છે, OTP 482910 શેર કરશો નહીં અને 500mg દવા દિવસમાં બે વાર લો.",
        "brands_acronyms_tech": "VaaniOps પર તમારી KYC અને IFSC વિગતો અપડેટ કરી UPI API શરૂ કરો.",
        "malformed_tags": "<sarcastic> શાનદાર સર્વિસ! <angry><whisper> આ [GASP] ખોટા <happy ટેગનું પરીક્ષણ છે.",
        "punctuation_prosody": "ઊભા રહો... સાચે જ? — બિલ, રસીદ, અને કાર્ડ; ત્રણેય હમણાં જ તપાસો!",
    },
    "pa-IN": {
        "emotion_transitions": "<angry> ਮੇਰੇ ਪੈਸੇ ਦੋ ਵਾਰ ਕੱਟੇ ਗਏ ਹਨ! [SIGH] <happy> ਅੱਛਾ, ਰਿਫੰਡ ਆ ਗਿਆ? ਬਹੁਤ ਧੰਨਵਾਦ।",
        "code_mixing": "<confused> ਮੇਰਾ UPI payment fail ਹੋ ਗਿਆ ਹੈ ਅਤੇ app ਵਿੱਚ server error ਆ ਰਿਹਾ ਹੈ।",
        "numbers_currency_dosage": "ਤੁਹਾਡਾ ਬਿੱਲ ₹14,999 ਹੈ, OTP 482910 ਸਾਂਝਾ ਨਾ ਕਰੋ ਅਤੇ 500mg ਦਵਾਈ ਦਿਨ ਵਿੱਚ ਦੋ ਵਾਰ ਲਓ।",
        "brands_acronyms_tech": "VaaniOps ਉੱਤੇ ਆਪਣੀ KYC ਅਤੇ IFSC ਜਾਣਕਾਰੀ ਅਪਡੇਟ ਕਰਕੇ UPI API ਚਾਲੂ ਕਰੋ।",
        "malformed_tags": "<sarcastic> ਕਮਾਲ ਦੀ ਸਰਵਿਸ! <angry><whisper> ਇਹ [GASP] ਗਲਤ <happy ਟੈਗ ਦੀ ਜਾਂਚ ਹੈ।",
        "punctuation_prosody": "ਰੁਕੋ... ਸੱਚਮੁੱਚ? — ਬਿੱਲ, ਰਸੀਦ, ਅਤੇ ਕਾਰਡ; ਤਿੰਨੋਂ ਹੁਣੇ ਜਾਂਚੋ!",
    },
    "od-IN": {
        "emotion_transitions": "<angry> ମୋ ଟଙ୍କା ଦୁଇଥର କଟିଯାଇଛି! [SIGH] <happy> ଠିକ୍ ଅଛି, ରିଫଣ୍ଡ ଆସିଗଲା କି? ବହୁତ ଧନ୍ୟବାଦ।",
        "code_mixing": "<confused> ମୋର UPI payment fail ହୋଇଯାଇଛି ଏବଂ app ରେ server error ଦେଖାଉଛି।",
        "numbers_currency_dosage": "ଆପଣଙ୍କ ବିଲ୍ ₹14,999, OTP 482910 ସେୟାର କରନ୍ତୁ ନାହିଁ ଏବଂ 500mg ଔଷଧ ଦିନକୁ ଦୁଇଥର ନିଅନ୍ତୁ।",
        "brands_acronyms_tech": "VaaniOps ରେ ଆପଣଙ୍କ KYC ଏବଂ IFSC ଅପଡେଟ୍ କରି UPI API ଚାଲୁ କରନ୍ତୁ।",
        "malformed_tags": "<sarcastic> ବଢ଼ିଆ ସର୍ଭିସ୍! <angry><whisper> ଏହା [GASP] ଭୁଲ <happy ଟ୍ୟାଗ୍ ପରୀକ୍ଷା।",
        "punctuation_prosody": "ଅଟକନ୍ତୁ... ସତରେ କି? — ବିଲ୍, ରସିଦ, ଏବଂ କାର୍ଡ; ତିନୋଟି ଯାଞ୍ଚ କରନ୍ତୁ!",
    },
}

HERO_PAIR = [
    {
        "id": "hero_emotion_angry",
        "label": "Frustrated / Angry (<angry> + [SIGH])",
        "emotion": "angry",
        "language": "hi-IN",
        "speaker": "aparna_hi_customer",
        "text": "<angry> मेरा ₹14,999 का UPI रिफंड अभी तक नहीं आया, मैं कब से इंतजार कर रही हूँ! [SIGH]",
    },
    {
        "id": "hero_emotion_happy",
        "label": "Relieved / Warm (<happy>)",
        "emotion": "happy",
        "language": "hi-IN",
        "speaker": "aparna_hi_customer",
        "text": "<happy> मेरा ₹14,999 का UPI रिफंड अभी तुरंत आ गया, आपकी मदद के लिए बहुत-बहुत शुक्रिया!",
    },
]

_UNKNOWN_LEAK_PATTERNS = [
    ("sarcastic", [r"sarcastic", r"सारकास्टिक", r"सरकास्टिक", r"சர்காஸ்டிக்", r"సార్కాస్టిక్", r"ಸಾರ್ಕಾಸ್ಟಿಕ್", r"സാർക്കാസ്റ്റിക്", r"সারকাস্টিক", r"સારકાસ્ટિક", r"ਸਾਰਕਾਸਟਿਕ", r"ସାର୍କାଷ୍ଟିକ"]),
    ("gasp", [r"gasp", r"गैस्प", r"गास्प", r"காஸ்ப்", r"గాస్ప్", r"ಗ್ಯಾಸ್ಪ್", r"ഗാസ്പ്", r"গ্যাস্প", r"ગેસ્પ", r"ਗੈਸਪ"]),
    ("angry", [r"angry", r"एंग्री", r"ऐंग्री"]),
    ("whisper", [r"whisper", r"व्हिस्पर", r"विस्पर"]),
    ("happy", [r"happy", r"हैप्पी", r"हॅपी"]),
]

_BRAND_TOKEN_PATTERNS: dict[str, list[str]] = {
    "vaaniops": [r"vaanis*ops", r"वाणीs*ऑप्स", r"வானி", r"వాణి", r"ವಾಣಿ", r"വാണി", r"বাণী", r"વાણી", r"ਬਾਣੀ", r"ବାଣୀ", r"vanis*ops"],
    "upi": [r"upi", r"यूs*पीs*आई", r"यूपीआई", r"யுபிஐ", r"యూపీఐ", r"ಯುಪಿಐ", r"യുപിഐ", r"ইউপিআই", r"યુપીઆઈ", r"ਯੂਪੀਆਈ", r"ୟୁପିଆଇ"],
    "kyc": [r"kyc", r"केs*वाईs*सी", r"केवाईसी", r"கேஒய்சி", r"కేవైసీ", r"ಕೆವೈಸಿ", r"കെവൈസി", r"কেওয়াইসি", r"কেওয়াইসি", r"કેવાયસી", r"ਕੇਵਾਈਸੀ"],
    "ifsc": [r"ifsc", r"आईs*एफs*एसs*सी", r"आईएफएससी", r"ஐஎஃப்எஸ்சி", r"ఐఎఫ్ఎస్సీ", r"ಐಎಫ್ಎಸ್ಸಿ", r"ഐഎഫ്എസ്സി", r"আইএফএসসি", r"આઈએફએસસી", r"ਆਈਐਫਐਸਸੀ"],
    "api": [r"api", r"एs*पीs*आई", r"एपीआई", r"ஏபிஐ", r"ఏపీఐ", r"ಎಪಿಐ", r"എപിഐ", r"এপিআই", r"એપીઆઈ", r"ਏਪੀਆਈ"],
}


def check_unknown_tag_leak(input_text: str, transcript: str) -> list[str]:
    hyp = (transcript or "").lower()
    leaks: list[str] = []
    for name, pats in _UNKNOWN_LEAK_PATTERNS:
        if name in input_text.lower():
            for p in pats:
                if re.search(p, hyp, flags=re.IGNORECASE):
                    leaks.append(name)
                    break
    return leaks


def check_digits_preserved(ref_text: str, transcript: str) -> tuple[bool, list[str], list[str]]:
    ref_nums = [str(x) for x in extract_numbers(ref_text)]
    hyp_nums = [str(x) for x in extract_numbers(transcript)]
    # Check digit sequence preservation (e.g. 14999, 482910, 500)
    hyp_joined = "".join(hyp_nums)
    missing: list[str] = []
    for n in ref_nums:
        if n not in hyp_nums and n not in hyp_joined:
            missing.append(n)
    return len(missing) == 0, ref_nums, missing


def check_brands_preserved(transcript: str) -> tuple[int, list[str]]:
    hyp = (transcript or "").lower()
    missing: list[str] = []
    for token, pats in _BRAND_TOKEN_PATTERNS.items():
        if not any(re.search(p, hyp, flags=re.IGNORECASE) for p in pats):
            missing.append(token)
    return len(_BRAND_TOKEN_PATTERNS) - len(missing), missing


def run_benchmark() -> dict[str, Any]:
    audio_dir = REPO_ROOT / "presets" / "recorded" / "benchmark_audio"
    audio_dir.mkdir(parents=True, exist_ok=True)

    started_at = datetime.now(IST).isoformat(timespec="seconds")
    cases: list[dict[str, Any]] = []
    audio_blobs: dict[str, bytes] = {}
    est_credits = 0.0

    # 1. Generate Hero Emotion-Shift Pair first (2 clips)
    hero_clips: list[dict[str, Any]] = []
    print("=== Running Hero Emotion-Shift Showcase Pair (2 clips) ===", flush=True)
    for h in HERO_PAIR:
        item: dict[str, Any] = {
            "id": h["id"],
            "label": h["label"],
            "emotion": h["emotion"],
            "language": h["language"],
            "speaker": h["speaker"],
            "text": h["text"],
            "audio_file": f"{h['id']}.wav",
            "audio_url": f"/api/benchmark/audio/{h['id']}.wav",
        }
        try:
            tts_res = tts_convert(text=h["text"], language_code=h["language"], speaker=h["speaker"])
            est_credits += 0.4
            wav_path = audio_dir / f"{h['id']}.wav"
            wav_path.write_bytes(tts_res.audio_bytes)
            item["status"] = "ok"
            item["tts_request_id"] = tts_res.request_id
            item["tts_latency_ms"] = tts_res.latency_ms
            item["duration_ms"] = tts_res.duration_ms
            item["audio_bytes"] = len(tts_res.audio_bytes)
            item["warnings"] = tts_res.warnings
            print(f"  [HERO] {h['id']}: OK ({tts_res.latency_ms}ms, {tts_res.duration_ms}ms audio, req={tts_res.request_id})", flush=True)
        except Exception as exc:
            item["status"] = "error"
            item["error"] = sanitize_text(str(exc))
            print(f"  [HERO] {h['id']}: ERROR {item['error']}", flush=True)
        hero_clips.append(item)
        time.sleep(0.15)

    # 2. Run 66 Adversarial Cases (11 languages x 6 categories)
    print("\n=== Running 66 Adversarial TTS Benchmark Cases (11 langs x 6 cats) ===", flush=True)
    total = len(LANGUAGES) * len(CATEGORIES)
    idx = 0
    for lang_code, lang_name in LANGUAGES:
        speaker = DEFAULT_SPEAKER_BY_LANG.get(lang_code, "aparna_hi_customer")
        for cat_key, cat_label in CATEGORIES:
            idx += 1
            case_id = f"bench_{lang_code.replace('-', '_')}_{cat_key}"
            prompt = PROMPTS[lang_code][cat_key]
            valid_tags, unknown_tags = extract_tags(prompt)
            ref_text = strip_tags(prompt)

            rec: dict[str, Any] = {
                "case_id": case_id,
                "language": lang_code,
                "language_name": lang_name,
                "category": cat_key,
                "category_label": cat_label,
                "speaker": speaker,
                "input_text": prompt,
                "reference_text": ref_text,
                "valid_tags": valid_tags,
                "unknown_tags": unknown_tags,
                "tts_status": "ok",
                "tts_http_status": 200,
                "tts_error": None,
                "tts_request_id": None,
                "tts_latency_ms": 0,
                "tts_warnings": [],
                "audio_bytes": 0,
                "duration_ms": 0,
                "stt_status": "skipped",
                "stt_error": None,
                "stt_request_id": None,
                "stt_latency_ms": 0,
                "transcript": "",
                "wer": None,
                "cer": None,
                "verdict": "pass",
                "issues": [],
                "audio_url": None,
                "human_label": "Unlabeled",
            }

            try:
                tts_res = tts_convert(text=prompt, language_code=lang_code, speaker=speaker)
                est_credits += 0.35
                rec["tts_request_id"] = tts_res.request_id
                rec["tts_latency_ms"] = tts_res.latency_ms
                rec["tts_warnings"] = tts_res.warnings
                rec["audio_bytes"] = len(tts_res.audio_bytes)
                rec["duration_ms"] = tts_res.duration_ms

                sanity = check_audio_sanity(tts_res.audio_bytes, tts_res.duration_ms, ref_text)
                if not sanity["pass"]:
                    rec["issues"].append(f"audio_sanity_failed:{sanity['evidence']}")

                if tts_res.warnings:
                    rec["issues"].append(f"tts_warnings:{len(tts_res.warnings)}")

                # Run round-trip Saaras v4 STT
                try:
                    stt_res = stt_transcribe(
                        audio_bytes=tts_res.audio_bytes,
                        filename=f"{case_id}.wav",
                        mime_type="audio/wav",
                        language_code=lang_code,
                        mode="verbatim",
                    )
                    est_credits += 0.15
                    rec["stt_status"] = "ok"
                    rec["stt_request_id"] = stt_res.request_id
                    rec["stt_latency_ms"] = stt_res.latency_ms
                    rec["transcript"] = stt_res.transcript

                    # Deterministic checks
                    tag_check = check_spoken_tag_leak(valid_tags, ref_text, stt_res.transcript)
                    if not tag_check["pass"]:
                        rec["issues"].append(f"spoken_tag_leak:{','.join(tag_check['evidence']['leaks'])}")

                    unk_leaks = check_unknown_tag_leak(prompt, stt_res.transcript)
                    if unk_leaks:
                        rec["issues"].append(f"malformed_tag_spoken_aloud:{','.join(unk_leaks)}")

                    _, _, _wer, _cer = compute_wer_cer(ref_text, stt_res.transcript)
                    wer_check = check_wer_cer(_wer, _cer, reference_text=ref_text, transcript=stt_res.transcript, threshold=0.35)
                    rec["wer"] = wer_check["evidence"]["wer"]
                    rec["cer"] = wer_check["evidence"]["cer"]

                    script_check = check_language_script_match(lang_code, stt_res.transcript)
                    if not script_check["pass"]:
                        rec["issues"].append("script_mismatch")

                    if cat_key == "numbers_currency_dosage":
                        ok_dig, ref_nums, missing_nums = check_digits_preserved(ref_text, stt_res.transcript)
                        if not ok_dig:
                            rec["issues"].append(f"digit_mismatch:missing={','.join(missing_nums)}")

                    if cat_key == "brands_acronyms_tech":
                        kept_cnt, missing_brands = check_brands_preserved(stt_res.transcript)
                        if missing_brands:
                            rec["issues"].append(f"brand_or_acronym_drop:{','.join(missing_brands)}")

                    if rec["wer"] is not None and rec["wer"] > 0.45:
                        rec["issues"].append(f"high_wer:{rec['wer']}")

                    # Compute verdict
                    hard_fails = [
                        i for i in rec["issues"]
                        if i.startswith("audio_sanity_failed")
                        or i.startswith("spoken_tag_leak")
                        or i.startswith("malformed_tag_spoken_aloud")
                    ]
                    if hard_fails:
                        rec["verdict"] = "fail"
                    elif cat_key == "numbers_currency_dosage" and any(i.startswith("digit_mismatch") for i in rec["issues"]) and (rec["wer"] or 0) > 0.55:
                        rec["verdict"] = "fail"
                    elif rec["issues"]:
                        rec["verdict"] = "warn"
                    else:
                        rec["verdict"] = "pass"

                    audio_blobs[case_id] = tts_res.audio_bytes
                except AppError as stt_exc:
                    rec["stt_status"] = "error"
                    rec["stt_error"] = sanitize_text(stt_exc.message)
                    rec["stt_request_id"] = stt_exc.request_id
                    rec["issues"].append(f"stt_error:{stt_exc.status_code}")
                    rec["verdict"] = "warn"
                    audio_blobs[case_id] = tts_res.audio_bytes
                except Exception as stt_exc:
                    rec["stt_status"] = "error"
                    rec["stt_error"] = sanitize_text(str(stt_exc))
                    rec["issues"].append("stt_exception")
                    rec["verdict"] = "warn"
                    audio_blobs[case_id] = tts_res.audio_bytes

            except AppError as tts_exc:
                rec["tts_status"] = "error"
                rec["tts_http_status"] = tts_exc.status_code
                rec["tts_error"] = sanitize_text(tts_exc.message)
                rec["tts_request_id"] = tts_exc.request_id
                rec["issues"].append(f"tts_api_error:{tts_exc.status_code}")
                rec["verdict"] = "fail"
            except Exception as tts_exc:
                rec["tts_status"] = "error"
                rec["tts_http_status"] = 502
                rec["tts_error"] = sanitize_text(str(tts_exc))
                rec["issues"].append("tts_exception")
                rec["verdict"] = "fail"

            cases.append(rec)
            print(
                f"  [{idx:02d}/{total}] {lang_code} | {cat_key:23s} -> {rec['verdict'].upper():4s} "
                f"(tts={rec['tts_latency_ms']}ms wer={rec['wer']} issues={rec['issues']})",
                flush=True,
            )
            time.sleep(0.12)

    # 3. Select top 10 highest-signal WAV clips (prioritize fails, tag leaks, diverse languages)
    def _signal_score(c: dict[str, Any]) -> tuple[int, int, float]:
        v_rank = 3 if c["verdict"] == "fail" else (2 if c["verdict"] == "warn" else 1)
        has_leak = 1 if any("tag" in i for i in c["issues"]) else 0
        wer_val = float(c["wer"] or 0.0)
        return (v_rank, has_leak, wer_val)

    ranked = sorted([c for c in cases if c["case_id"] in audio_blobs], key=_signal_score, reverse=True)
    saved_audio_count = 0
    langs_saved: set[str] = set()
    chosen_ids: list[str] = []
    # First pass: diverse languages among top fails/warns
    for c in ranked:
        if saved_audio_count >= 10:
            break
        if c["language"] not in langs_saved or c["verdict"] == "fail":
            chosen_ids.append(c["case_id"])
            langs_saved.add(c["language"])
            saved_audio_count += 1
    # Fill remaining up to 10 if needed
    for c in ranked:
        if len(chosen_ids) >= 10:
            break
        if c["case_id"] not in chosen_ids:
            chosen_ids.append(c["case_id"])

    for c in cases:
        cid = c["case_id"]
        if cid in chosen_ids and cid in audio_blobs:
            fname = f"{cid}.wav"
            (audio_dir / fname).write_bytes(audio_blobs[cid])
            c["audio_url"] = f"/api/benchmark/audio/{fname}"

    # 4. Aggregate stats
    verdict_counts = Counter(c["verdict"] for c in cases)
    by_language: dict[str, dict[str, Any]] = {}
    for lang_code, lang_name in LANGUAGES:
        lc = [c for c in cases if c["language"] == lang_code]
        latencies = [c["tts_latency_ms"] for c in lc if c["tts_status"] == "ok" and c["tts_latency_ms"] > 0]
        wers = [c["wer"] for c in lc if c["wer"] is not None]
        by_language[lang_code] = {
            "language": lang_code,
            "name": lang_name,
            "speaker": DEFAULT_SPEAKER_BY_LANG.get(lang_code, "aparna_hi_customer"),
            "total": len(lc),
            "pass": sum(1 for c in lc if c["verdict"] == "pass"),
            "warn": sum(1 for c in lc if c["verdict"] == "warn"),
            "fail": sum(1 for c in lc if c["verdict"] == "fail"),
            "avg_tts_latency_ms": int(round(sum(latencies) / len(latencies))) if latencies else 0,
            "avg_wer": round(sum(wers) / len(wers), 4) if wers else None,
        }

    by_category: dict[str, dict[str, Any]] = {}
    for cat_key, cat_label in CATEGORIES:
        cc = [c for c in cases if c["category"] == cat_key]
        by_category[cat_key] = {
            "category": cat_key,
            "label": cat_label,
            "total": len(cc),
            "pass": sum(1 for c in cc if c["verdict"] == "pass"),
            "warn": sum(1 for c in cc if c["verdict"] == "warn"),
            "fail": sum(1 for c in cc if c["verdict"] == "fail"),
        }

    completed_at = datetime.now(IST).isoformat(timespec="seconds")
    payload = sanitize_obj(
        {
            "benchmark_id": f"bench_{datetime.now(IST).strftime('%Y%m%d_%H%M')}",
            "model_label": TTS_MODEL_PUBLIC_LABEL,
            "stt_model_label": "saaras:v4 (verbatim)",
            "started_at": started_at,
            "completed_at": completed_at,
            "summary": {
                "total_clips": len(cases),
                "hero_clips": len(hero_clips),
                "languages_tested": len(LANGUAGES),
                "categories_tested": len(CATEGORIES),
                "pass": verdict_counts.get("pass", 0),
                "warn": verdict_counts.get("warn", 0),
                "fail": verdict_counts.get("fail", 0),
                "saved_audio_clips": len(chosen_ids) + len(hero_clips),
                "estimated_credits_used": round(est_credits, 1),
            },
            "hero_emotion_shift": hero_clips,
            "by_language": list(by_language.values()),
            "by_category": list(by_category.values()),
            "cases": cases,
        }
    )

    out_path = REPO_ROOT / "presets" / "recorded" / "benchmark_results.json"
    out_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(
        f"\n=== DONE === Saved {len(cases)} cases + {len(hero_clips)} hero clips to {out_path}\n"
        f"Summary: pass={payload['summary']['pass']} warn={payload['summary']['warn']} fail={payload['summary']['fail']} "
        f"est_credits={payload['summary']['estimated_credits_used']}",
        flush=True,
    )
    return payload


if __name__ == "__main__":
    run_benchmark()
