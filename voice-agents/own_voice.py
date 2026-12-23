"""Nishant ki apni awaz (XTTS clone) + top-notch Hindi pronunciation.

Pronunciation ke niyam:
- Saara text Devanagari me bolta hai (Hinglish shabd map ho jate hain),
  kyunki XTTS Hindi me Devanagari sabse saaf padhta hai.
- Number Hindi shabdon me: 4999 -> चार हज़ार नौ सौ निन्यानवे
- ₹ -> रुपये, % -> प्रतिशत, EMI -> ई एम आई, WhatsApp -> व्हाट्सऐप
- Chhote sentences, sahi punctuation = natural human pauses.
Reference recording: OWN_VOICE_REFERENCE env ya voices/nishant_reference.wav
"""
import io
import os
import re
import wave

REFERENCE = os.getenv(
    "OWN_VOICE_REFERENCE",
    os.path.join(os.path.dirname(__file__), "voices", "nishant_reference.wav"),
)

_ONES = ["शून्य", "एक", "दो", "तीन", "चार", "पाँच", "छह", "सात", "आठ", "नौ",
         "दस", "ग्यारह", "बारह", "तेरह", "चौदह", "पंद्रह", "सोलह", "सत्रह",
         "अठारह", "उन्नीस", "बीस", "इक्कीस", "बाईस", "तेईस", "चौबीस",
         "पच्चीस", "छब्बीस", "सत्ताईस", "अट्ठाईस", "उनतीस", "तीस",
         "इकतीस", "बत्तीस", "तैंतीस", "चौंतीस", "पैंतीस", "छत्तीस",
         "सैंतीस", "अड़तीस", "उनतालीस", "चालीस", "इकतालीस", "बयालीस",
         "तैंतालीस", "चवालीस", "पैंतालीस", "छियालीस", "सैंतालीस",
         "अड़तालीस", "उनचास", "पचास", "इक्यावन", "बावन", "तिरपन", "चौवन",
         "पचपन", "छप्पन", "सत्तावन", "अट्ठावन", "उनसठ", "साठ", "इकसठ",
         "बासठ", "तिरसठ", "चौंसठ", "पैंसठ", "छियासठ", "सड़सठ", "अड़सठ",
         "उनहत्तर", "सत्तर", "इकहत्तर", "बहत्तर", "तिहत्तर", "चौहत्तर",
         "पचहत्तर", "छिहत्तर", "सतहत्तर", "अठहत्तर", "उनासी", "अस्सी",
         "इक्यासी", "बयासी", "तिरासी", "चौरासी", "पचासी", "छियासी",
         "सत्तासी", "अट्ठासी", "नवासी", "नब्बे", "इक्यानवे", "बानवे",
         "तिरानवे", "चौरानवे", "पंचानवे", "छियानवे", "सत्तानवे", "अट्ठानवे",
         "निन्यानवे"]


def _num_hindi(n: int) -> str:
    if n < 100:
        return _ONES[n]
    parts = []
    for value, word in ((10_000_000, "करोड़"), (100_000, "लाख"),
                        (1_000, "हज़ार"), (100, "सौ")):
        if n >= value:
            q, n = divmod(n, value)
            parts.append(f"{_num_hindi(q)} {word}")
    if n:
        parts.append(_ONES[n])
    return " ".join(parts)


# Hinglish / English sales shabd -> saaf Devanagari pronunciation
_WORD_MAP = {
    "whatsapp": "व्हाट्सऐप", "emi": "ई एम आई", "price": "प्राइस",
    "discount": "डिस्काउंट", "offer": "ऑफ़र", "customer": "कस्टमर",
    "business": "बिज़नेस", "online": "ऑनलाइन", "demo": "डेमो",
    "free": "फ्री", "plan": "प्लान", "service": "सर्विस",
    "ji": "जी", "bhai": "भाई", "sahab": "साहब", "namaste": "नमस्ते",
    "main": "मैं", "aap": "आप", "aapka": "आपका", "aapki": "आपकी",
    "samajh": "समझ", "sakta": "सकता", "hu": "हूँ", "hoon": "हूँ",
    "pehle": "पहले", "fayda": "फायदा", "dekh": "देख", "lijiye": "लीजिए",
    "keemat": "कीमत", "baad": "बाद", "me": "में", "mein": "में",
    "chhoti": "छोटी", "kisht": "किस्त", "se": "से", "shuru": "शुरू",
    "karte": "करते", "hain": "हैं", "kaisa": "कैसा", "rahega": "रहेगा",
    "bhej": "भेज", "dunga": "दूँगा", "jankari": "जानकारी",
    "chinta": "चिंता", "bilkul": "बिल्कुल", "sahi": "सही",
    "bina": "बिना", "bharose": "भरोसे", "ke": "के", "aage": "आगे",
    "badhna": "बढ़ना", "nahi": "नहीं", "chahiye": "चाहिए",
    "aaj": "आज", "shaam": "शाम", "ya": "या", "kal": "कल",
    "subah": "सुबह", "kis": "किस", "time": "टाइम", "par": "पर",
    "baat": "बात", "karna": "करना", "easy": "आसान", "rahegi": "रहेगी",
    "bohot": "बहुत", "mehenga": "महँगा", "milega": "मिलेगा",
    "kya": "क्या", "ye": "ये", "hai": "है", "aur": "और",
    "dhanyavaad": "धन्यवाद", "shukriya": "शुक्रिया", "sirf": "सिर्फ़",
    "ho": "हो", "jayega": "जाएगा", "saath": "साथ", "tak": "तक",
    "bhi": "भी", "to": "तो", "agar": "अगर", "jab": "जब", "tab": "तब",
}


def normalize_for_speech(text: str) -> str:
    """Bolne se pehle text ko saaf Hindi pronunciation me badlo."""
    text = text.strip()
    text = re.sub(r"₹\s*([\d,]+)", lambda m: _num_hindi(int(m.group(1).replace(",", ""))) + " रुपये", text)
    text = re.sub(r"([\d,]+)\s*%", lambda m: _num_hindi(int(m.group(1).replace(",", ""))) + " प्रतिशत", text)
    text = re.sub(r"\b\d[\d,]*\b", lambda m: _num_hindi(int(m.group(0).replace(",", ""))), text)
    # Hinglish shabd Devanagari me (jo map me hain)
    def _swap(m):
        return _WORD_MAP.get(m.group(0).lower(), m.group(0))
    text = re.sub(r"[A-Za-z]+", _swap, text)
    text = re.sub(r"\s+", " ", text)
    if text and text[-1] not in "।.!?":
        text += "।"
    return text


_tts = None


def _load():
    global _tts
    if _tts is None:
        os.environ.setdefault("COQUI_TOS_AGREED", "1")
        from TTS.api import TTS
        _tts = TTS("tts_models/multilingual/multi-dataset/xtts_v2")
    return _tts


def available() -> bool:
    return os.path.exists(REFERENCE)


def synthesize_wav(text: str) -> bytes:
    """Apni awaz me bolo -> WAV bytes (24 kHz)."""
    if not available():
        raise FileNotFoundError(f"reference recording nahi mili: {REFERENCE}")
    tts = _load()
    # Language detect: Devanagari ya Hinglish -> Hindi awaz;
    # pure English -> English awaz (wahi tumhari voice clone)
    words = re.findall(r"[A-Za-z]+", text.lower())
    hinglish_hits = sum(1 for w in words if w in _WORD_MAP)
    if re.search(r"[\u0900-\u097F]", text) or (words and hinglish_hits / len(words) > 0.3):
        spoken, lang = normalize_for_speech(text), "hi"
    else:
        spoken, lang = text.strip(), "en"
    wav = tts.tts(text=spoken, speaker_wav=REFERENCE, language=lang)
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(24000)
        import array
        samples = array.array("h", (max(-32767, min(32767, int(x * 32767))) for x in wav))
        w.writeframes(samples.tobytes())
    return buf.getvalue()
