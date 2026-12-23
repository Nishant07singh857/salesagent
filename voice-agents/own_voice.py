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
import threading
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


# Sirf Hinglish pehchanne wale shabd — English me bhi aane wale shabd
# (main, to, me, par, time, plan, service...) jaan-boojh kar bahar hain,
# taaki English line galti se Hindi mode me na chali jaye.
_HINGLISH_ONLY = {
    "ji", "bhai", "sahab", "namaste", "aap", "aapka", "aapki", "samajh",
    "sakta", "hu", "hoon", "pehle", "fayda", "lijiye", "keemat", "baad",
    "chhoti", "kisht", "shuru", "karte", "hain", "kaisa", "rahega",
    "bhej", "dunga", "jankari", "chinta", "bilkul", "sahi", "bina",
    "bharose", "aage", "badhna", "nahi", "chahiye", "aaj", "shaam",
    "subah", "kis", "baat", "karna", "rahegi", "bohot", "mehenga",
    "milega", "kya", "ye", "hai", "aur", "dhanyavaad", "shukriya",
    "sirf", "jayega", "saath", "bhi", "agar", "jab", "tab", "mein",
    "ke", "se", "ho", "dekh",
}

_tts = None
_load_lock = threading.Lock()
_synth_lock = threading.Lock()  # XTTS ek samay par ek hi call synthesize kare


def _load_wav_no_torchcodec(uri, frame_offset=0, num_frames=-1,
                            normalize=True, channels_first=True, **_kw):
    """torchaudio.load ka badal — torchcodec/CUDA libs ke bina wav padho.

    CPU machine par torchaudio.load torchcodec se libnvrtc.so.13 maangta
    hai jo hota nahi, aur XTTS reference load par hi fail ho jata hai.
    Pehle soundfile, na mile to stdlib wave (16-bit PCM). Return wahi
    jo torchaudio deta hai: (float tensor (channels, samples), sample_rate).
    """
    import torch

    path = os.fspath(uri)
    try:
        import soundfile as sf
        data, sr = sf.read(path, dtype="float32", always_2d=True,
                           start=frame_offset,
                           frames=num_frames if num_frames > 0 else -1)
        tensor = torch.from_numpy(data.T.copy())  # (channels, samples)
    except ImportError:
        import array
        with wave.open(path, "rb") as w:
            sr, channels = w.getframerate(), w.getnchannels()
            width, total = w.getsampwidth(), w.getnframes()
            if frame_offset:
                w.setpos(min(frame_offset, total))
            want = total - frame_offset if num_frames < 0 else num_frames
            raw = w.readframes(max(0, want))
        if width == 2:
            samples = array.array("h"); samples.frombytes(raw)
            scale = 32768.0
        elif width == 1:
            samples = array.array("b", bytes(b - 128 for b in raw))
            scale = 128.0
        elif width == 4:
            samples = array.array("i"); samples.frombytes(raw)
            scale = 2147483648.0
        else:
            raise ValueError(f"unsupported wav sample width: {width}")
        tensor = torch.tensor(samples, dtype=torch.float32) / scale
        tensor = tensor.view(-1, channels).T.contiguous()
    if not channels_first:
        tensor = tensor.T
    return tensor, sr


def _patch_torchaudio_load():
    """XTTS load hone se pehle torchaudio.load ko upar wale loader se badlo."""
    try:
        import torchaudio
        if getattr(torchaudio.load, "_no_torchcodec", False):
            return
        _load_wav_no_torchcodec._no_torchcodec = True
        torchaudio.load = _load_wav_no_torchcodec
    except Exception as e:  # torchaudio hi na ho to XTTS khud error dega
        print(f"[own-voice] torchaudio patch nahi laga: {e}")


def _load():
    global _tts
    if _tts is not None:
        return _tts
    with _load_lock:  # do call ek saath aaye to model ek hi baar load ho
        if _tts is None:
            os.environ.setdefault("COQUI_TOS_AGREED", "1")
            _patch_torchaudio_load()  # reference wav bina torchcodec load ho
            from TTS.api import TTS
            _tts = TTS("tts_models/multilingual/multi-dataset/xtts_v2")
    return _tts


def _split_chunks(spoken: str, max_len: int = 220) -> list:
    """Lamba text sentence-tukdon me todo (XTTS lambi line par crash hota hai)."""
    sentences = [x.strip() for x in
                 re.split(r"(?<=[.!?।])\s+", spoken) if x.strip()]
    chunks, current = [], ""
    for sent in sentences or [spoken]:
        while len(sent) > max_len:  # ek hi sentence bahut lamba ho to
            cut = sent.rfind(",", 0, max_len)
            if cut < max_len // 2:
                cut = sent.rfind(" ", 0, max_len)
            if cut <= 0:
                cut = max_len
            chunks.append(sent[:cut].strip())
            sent = sent[cut:].strip(" ,")
        if current and len(current) + 1 + len(sent) > max_len:
            chunks.append(current)
            current = sent
        else:
            current = f"{current} {sent}".strip()
    if current:
        chunks.append(current)
    return [c for c in chunks if c]


def available() -> bool:
    return os.path.exists(REFERENCE)


def synthesize_wav(text: str) -> bytes:
    """Apni awaz me bolo -> WAV bytes (24 kHz)."""
    if not text or not text.strip():
        raise ValueError("khaali text — bolne ke liye kuch nahi hai")
    if not available():
        raise FileNotFoundError(f"reference recording nahi mili: {REFERENCE}")
    tts = _load()
    # Language detect: Devanagari ya Hinglish -> Hindi awaz;
    # pure English -> English awaz (wahi tumhari voice clone).
    # Detect sirf Hinglish-only shabdon se, taaki English Hindi na bane.
    words = re.findall(r"[A-Za-z]+", text.lower())
    hinglish_hits = sum(1 for w in words if w in _HINGLISH_ONLY)
    is_hinglish = bool(words) and (hinglish_hits >= 3
                                   or hinglish_hits / len(words) > 0.3)
    if re.search(r"[\u0900-\u097F]", text) or is_hinglish:
        spoken, lang = normalize_for_speech(text), "hi"
    else:
        spoken, lang = text.strip(), "en"
    # Tukdon me synthesize karo, beech me chhoti khamoshi jodo
    wav = []
    with _synth_lock:
        for chunk in _split_chunks(spoken):
            wav.extend(tts.tts(text=chunk, speaker_wav=REFERENCE,
                               language=lang))
            wav.extend([0.0] * int(24000 * 0.15))
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(24000)
        import array
        samples = array.array("h", (max(-32767, min(32767, int(x * 32767))) for x in wav))
        w.writeframes(samples.tobytes())
    return buf.getvalue()
