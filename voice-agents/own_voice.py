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
    if n < 0:
        return "माइनस " + _num_hindi(-n)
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
    "free": "फ़्री", "plan": "प्लान", "service": "सर्विस",
    "ji": "जी", "bhai": "भाई", "sahab": "साहब", "namaste": "नमस्ते",
    "main": "मैं", "aap": "आप", "aapka": "आपका", "aapki": "आपकी",
    "samajh": "समझ", "sakta": "सकता", "hu": "हूँ", "hoon": "हूँ",
    "pehle": "पहले", "fayda": "फ़ायदा", "dekh": "देख", "lijiye": "लीजिए",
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
    # English loanwords — sahi Devanagari, nukta/anusvara ke saath
    # (फ़ = f, ज़ = z, ऑ = o, ऐ = a; bina nukta XTTS galat padhta hai)
    "computer": "कंप्यूटर", "mobile": "मोबाइल", "recharge": "रिचार्ज",
    "delivery": "डिलीवरी", "payment": "पेमेंट", "guarantee": "गारंटी",
    "upi": "यूपीआई", "gst": "जीएसटी", "invoice": "इनवॉइस",
    "booking": "बुकिंग", "cancel": "कैंसल", "refund": "रिफंड",
    "support": "सपोर्ट", "team": "टीम", "trial": "ट्रायल",
    "call": "कॉल", "message": "मैसेज", "link": "लिंक", "form": "फ़ॉर्म",
    "submit": "सबमिट", "confirm": "कन्फर्म", "update": "अपडेट",
    "account": "अकाउंट", "balance": "बैलेंस", "charge": "चार्ज",
    "tax": "टैक्स", "bill": "बिल", "receipt": "रसीद",
    "warranty": "वारंटी", "product": "प्रोडक्ट", "quality": "क्वालिटी",
    "brand": "ब्रांड", "company": "कंपनी", "market": "मार्केट",
    "target": "टारगेट", "profit": "प्रॉफ़िट", "loss": "लॉस",
    "investment": "इन्वेस्टमेंट", "salary": "सैलरी", "job": "जॉब",
    "interview": "इंटरव्यू", "training": "ट्रेनिंग", "meeting": "मीटिंग",
    "report": "रिपोर्ट", "result": "रिज़ल्ट", "growth": "ग्रोथ",
    "digital": "डिजिटल", "website": "वेबसाइट", "app": "ऐप",
    "software": "सॉफ़्टवेयर", "video": "वीडियो", "photo": "फ़ोटो",
    "camera": "कैमरा", "battery": "बैटरी", "charger": "चार्जर",
    "network": "नेटवर्क", "signal": "सिग्नल", "data": "डेटा",
    "internet": "इंटरनेट", "wifi": "वाई-फ़ाई",
    # aam plural/roop bhi
    "customers": "कस्टमर्स", "offers": "ऑफ़र्स", "products": "प्रोडक्ट्स",
    "calls": "कॉल्स", "messages": "मैसेज", "videos": "वीडियो",
    "photos": "फ़ोटो", "apps": "ऐप्स", "details": "डिटेल्स",
    "detail": "डिटेल", "number": "नंबर", "numbers": "नंबर",
    "address": "एड्रेस", "email": "ईमेल", "otp": "ओटीपी",
    "password": "पासवर्ड", "login": "लॉगिन", "download": "डाउनलोड",
    "upload": "अपलोड", "install": "इंस्टॉल", "setting": "सेटिंग",
    "settings": "सेटिंग्स", "screen": "स्क्रीन", "button": "बटन",
    "file": "फ़ाइल", "folder": "फ़ोल्डर", "copy": "कॉपी",
    "print": "प्रिंट", "scan": "स्कैन", "share": "शेयर",
    "order": "ऑर्डर", "orders": "ऑर्डर्स", "stock": "स्टॉक",
    "rate": "रेट", "rates": "रेट्स", "total": "टोटल",
    "advance": "एडवांस", "pending": "पेंडिंग", "process": "प्रोसेस",
    "system": "सिस्टम", "machine": "मशीन", "power": "पावर",
    "light": "लाइट", "fan": "फ़ैन", "ac": "एसी", "tv": "टीवी",
    "laptop": "लैपटॉप", "tablet": "टैबलेट", "sim": "सिम",
    "card": "कार्ड", "cash": "कैश", "bank": "बैंक",
    "loan": "लोन", "interest": "इंटरेस्ट", "insurance": "इंश्योरेंस",
    "policy": "पॉलिसी", "scheme": "स्कीम", "bonus": "बोनस",
    "commission": "कमीशन", "dealer": "डीलर", "distributor": "डिस्ट्रीब्यूटर",
    "wholesale": "होलसेल", "retail": "रिटेल", "shop": "शॉप",
    "showroom": "शोरूम", "godown": "गोदाम", "transport": "ट्रांसपोर्ट",
    "courier": "कूरियर", "parcel": "पार्सल", "packing": "पैकिंग",
    "size": "साइज़", "colour": "कलर", "color": "कलर",
    "design": "डिज़ाइन", "model": "मॉडल", "version": "वर्ज़न",
    "feature": "फ़ीचर", "features": "फ़ीचर्स", "option": "ऑप्शन",
    "options": "ऑप्शन्स", "choice": "चॉइस", "best": "बेस्ट",
    "top": "टॉप", "premium": "प्रीमियम", "standard": "स्टैंडर्ड",
    "basic": "बेसिक", "advanced": "एडवांस्ड", "special": "स्पेशल",
    "regular": "रेगुलर", "monthly": "मंथली", "yearly": "ईयरली",
    "daily": "डेली", "weekly": "वीकली", "per": "पर",
    "sir": "सर", "madam": "मैडम", "hello": "हेलो",
    "sorry": "सॉरी", "please": "प्लीज़", "thanks": "थैंक्स",
    "welcome": "वेलकम", "ok": "ओके", "okay": "ओके",
    "yes": "येस", "no": "नो", "rating": "रेटिंग", "check": "चेक",
    "weak": "वीक", "strong": "स्ट्रॉन्ग", "fast": "फ़ास्ट",
    "slow": "स्लो", "dono": "दोनों", "chalega": "चलेगा",
    "pasand": "पसंद", "aaye": "आए", "mera": "मेरा", "meri": "मेरी",
    "ko": "को", "ka": "का", "ki": "की", "ne": "ने", "se": "से",
    "bhi": "भी", "hi": "ही", "mat": "मत", "kuch": "कुछ",
    "sab": "सब", "har": "हर", "kab": "कब", "kyun": "क्यों",
    "kaise": "कैसे", "kahan": "कहाँ", "kaun": "कौन",
    "kitna": "कितना", "kitne": "कितने", "kitni": "कितनी",
    "abhi": "अभी", "phir": "फिर", "lekin": "लेकिन", "magar": "मगर",
    "isliye": "इसलिए", "kyunki": "क्योंकि", "warna": "वरना",
    "chalo": "चलो", "dekho": "देखो", "suno": "सुनो",
    "batao": "बताओ", "bataiye": "बताइए", "kijiye": "कीजिए",
    "dijiye": "दीजिए", "lijiyega": "लीजिएगा", "kijiyega": "कीजिएगा",
    "hoga": "होगा", "hogi": "होगी", "honge": "होंगे",
    "tha": "था", "thi": "थी", "the": "थे", "raha": "रहा",
    "rahi": "रही", "rahe": "रहे", "gaya": "गया", "gayi": "गयी",
    "aaya": "आया", "aayi": "आयी", "kiya": "किया",
    "diya": "दिया", "liya": "लिया", "bola": "बोला",
    "kaam": "काम", "baat": "बात", "din": "दिन", "raat": "रात",
    "mahina": "महीना", "mahine": "महीने", "saal": "साल",
    "hafta": "हफ़्ता", "ghanta": "घंटा", "ghante": "घंटे",
    "minute": "मिनट", "second": "सेकंड", "paisa": "पैसा",
    "paise": "पैसे", "rupaye": "रुपये", "rupees": "रुपये",
    "ghar": "घर", "dukaan": "दुकान", "bazaar": "बाज़ार",
    "sheher": "शहर", "gaon": "गाँव", "log": "लोग",
    "aadmi": "आदमी", "aurat": "औरत", "bachcha": "बच्चा",
    "parivaar": "परिवार", "dost": "दोस्त", "partner": "पार्टनर",
    "malik": "मालिक", "graahak": "ग्राहक", "grahak": "ग्राहक",
    "naya": "नया", "nayi": "नयी", "purana": "पुराना",
    "achha": "अच्छा", "achhi": "अच्छी", "bura": "बुरा",
    "bada": "बड़ा", "badi": "बड़ी", "chhota": "छोटा",
    "zyada": "ज़्यादा", "kam": "कम", "bahut": "बहुत",
    "thoda": "थोड़ा", "thodi": "थोड़ी", "poora": "पूरा",
    "saara": "सारा", "asli": "असली", "nakli": "नकली",
    "sasta": "सस्ता", "sasti": "सस्ती", "mehngi": "महँगी",
    "mushkil": "मुश्किल", "aasan": "आसान", "zaroor": "ज़रूर",
    "zaroori": "ज़रूरी", "zaroorat": "ज़रूरत", "majboori": "मजबूरी",
    "samasya": "समस्या", "dikkat": "दिक्कत", "pareshani": "परेशानी",
    "hal": "हल", "ilaaj": "इलाज", "mauka": "मौका",
    "samay": "समय", "waqt": "वक़्त", "der": "देर",
    "jaldi": "जल्दी", "turant": "तुरंत", "faayda": "फ़ायदा",
    "nuksaan": "नुक़सान", "nuksan": "नुक़सान", "bharosa": "भरोसा",
    "vishwas": "विश्वास", "shak": "शक", "sawaal": "सवाल",
    "sawal": "सवाल", "jawaab": "जवाब", "jawab": "जवाब",
    "baatcheet": "बातचीत", "salaah": "सलाह", "salah": "सलाह",
    "ray": "राय", "faisla": "फ़ैसला", "soch": "सोच",
    "samajhdaari": "समझदारी", "galti": "ग़लती", "galat": "ग़लत",
    "theek": "ठीक", "thik": "ठीक", "pakka": "पक्का",
    "pakki": "पक्की", "kaccha": "कच्चा", "mazboot": "मज़बूत",
    "kamzor": "कमज़ोर", "taakat": "ताक़त", "himmat": "हिम्मत", "na": "ना", "kar": "कर",
    "karna": "करना", "karne": "करने", "karke": "करके",
    # audit 30 Dec: pehle ye aam shabd Latin me reh jate the
    "baje": "बजे", "bajkar": "बजकर", "saadhe": "साढ़े", "dhai": "ढाई",
    "lakh": "लाख", "lakhs": "लाख", "crore": "करोड़", "crores": "करोड़",
    "hazar": "हज़ार", "hazaar": "हज़ार", "sau": "सौ", "arab": "अरब",
    "rs": "रुपये", "off": "ऑफ़", "degree": "डिग्री",
    "minus": "माइनस", "plus": "प्लस",
    "aapko": "आपको", "aapne": "आपने", "aapke": "आपके",
    "dikha": "दिखा", "dikhao": "दिखाओ", "dikhaiye": "दिखाइए",
    "karo": "करो", "bhejo": "भेजो", "tarikh": "तारीख़", "tareekh": "तारीख़",
    "karenge": "करेंगे", "karunga": "करूँगा", "dekhiye": "देखिए",
    "suniye": "सुनिए", "boliye": "बोलिए", "samajhiye": "समझिए",
    "chahte": "चाहते", "chahta": "चाहता", "chahti": "चाहती",
    "milegi": "मिलेगी", "milenge": "मिलेंगे", "denge": "देंगे",
    "lenge": "लेंगे", "aayega": "आएगा", "aayegi": "आएगी",
    "wala": "वाला", "wali": "वाली", "wale": "वाले", "bhaiya": "भैया",
    "kripya": "कृपया", "haan": "हाँ", "bata": "बता", "samjha": "समझा",
    "samjhao": "समझाओ", "ruko": "रुको", "rukiye": "रुकिए",
    "chaliye": "चलिए", "aaiye": "आइए", "baithiye": "बैठिए",
    "jao": "जाओ", "aao": "आओ", "do": "दो",
    "gmail": "जीमेल", "yahoo": "याहू", "outlook": "आउटलुक", "com": "कॉम",
    "pan": "पैन", "aadhaar": "आधार", "aadhar": "आधार", "kyc": "केवाईसी",
    "crm": "सीआरएम", "ifsc": "आईएफ़एससी", "sale": "सेल",
    "new": "नया", "old": "पुराना", "big": "बड़ा", "small": "छोटा",
    "hindi": "हिंदी", "english": "इंग्लिश",
    # mahine (may/mar jaan-boojh kar bahar: may=English verb, mar=मार)
    "january": "जनवरी", "february": "फ़रवरी", "march": "मार्च",
    "april": "अप्रैल", "june": "जून", "july": "जुलाई", "august": "अगस्त",
    "september": "सितंबर", "october": "अक्टूबर", "november": "नवंबर",
    "december": "दिसंबर", "jan": "जनवरी", "feb": "फ़रवरी",
    "apr": "अप्रैल", "jun": "जून", "jul": "जुलाई", "aug": "अगस्त",
    "sep": "सितंबर", "sept": "सितंबर", "oct": "अक्टूबर",
    "nov": "नवंबर", "dec": "दिसंबर",
}


_MONTHS_HI = ["जनवरी", "फ़रवरी", "मार्च", "अप्रैल", "मई", "जून",
              "जुलाई", "अगस्त", "सितंबर", "अक्टूबर", "नवंबर", "दिसंबर"]


def _digits_hindi(digits: str) -> str:
    """Phone/OTP: ek-ek ank bolo — 98765 -> नौ, आठ, सात, छह, पाँच."""
    return ", ".join(_ONES[int(d)] for d in digits if d.isdigit())


_LETTERS_HI = {
    "A": "ए", "B": "बी", "C": "सी", "D": "डी", "E": "ई", "F": "एफ़",
    "G": "जी", "H": "एच", "I": "आई", "J": "जे", "K": "के", "L": "एल",
    "M": "एम", "N": "एन", "O": "ओ", "P": "पी", "Q": "क्यू", "R": "आर",
    "S": "एस", "T": "टी", "U": "यू", "V": "वी", "W": "डब्ल्यू",
    "X": "एक्स", "Y": "वाई", "Z": "ज़ेड",
}

_CURRENCY_HI = {"₹": "रुपये", "rs": "रुपये", "$": "डॉलर",
                "€": "यूरो", "£": "पाउंड"}


def _number_words(token: str) -> str:
    """'4,999.50' -> चार हज़ार नौ सौ निन्यानवे दशमलव पाँच शून्य
    '-3.5' -> माइनस तीन दशमलव पाँच; '.5' -> शून्य दशमलव पाँच"""
    token = token.replace(",", "")
    sign = ""
    if token.startswith("-"):
        sign, token = "माइनस ", token[1:]
    if "." in token:
        whole, frac = token.split(".", 1)
        words = ((_num_hindi(int(whole)) if whole else "शून्य")
                 + " दशमलव "
                 + " ".join(_ONES[int(d)] for d in frac if d.isdigit()))
    else:
        words = _num_hindi(int(token))
    return sign + words


def normalize_for_speech(text: str) -> str:
    """Bolne se pehle text ko saaf Hindi pronunciation me badlo."""
    if not text:
        return ""
    text = text.strip()
    # Markdown/emoji TTS ko mat do (**offer**, 🙏)
    text = re.sub(r"[*#`~_]+", " ", text)
    text = re.sub(r"[\U0001F000-\U0001FAFF\u2600-\u27BF\uFE0F]", " ", text)
    text = text.replace("—", ", ").replace("–", ", ").replace("…", ".")
    # URL bolna bekaar hai -> लिंक; email me @/. saaf bolo
    text = re.sub(r"https?://\S+|www\.\S+", " लिंक ", text)
    text = re.sub(r"([\w.+-]+)@([\w-]+)\.(\w+)",
                  r"\1 ऐट \2 डॉट \3", text)
    text = re.sub(r"(?<=[A-Za-z])\.(?=[A-Za-z])", " डॉट ", text)
    # Phone number (10 ank, +91/91 ke saath ya bina, space ho ya na ho)
    # — ank-dar-ank bolo, warna bada number ban jayega.
    text = re.sub(
        r"(?<!\d)(?:\+91[\s-]?|91[\s-]|0[\s-]?)?[6-9]\d{4}[\s-]?\d{5}\b",
        lambda m: _digits_hindi(re.sub(r"\D", "", m.group(0))[-10:]), text)
    # OTP/code/PIN ke paas ke 4-8 ank bhi ank-dar-ank (123456 != ek lakh...)
    text = re.sub(
        r"\b(otp|code|pin)\b(\D{0,12}?)(\d{4,8})\b",
        lambda m: m.group(1) + m.group(2) + _digits_hindi(m.group(3)),
        text, flags=re.I)
    text = re.sub(
        r"\b(\d{4,8})\b(\s+(?:otp|code|pin)\b)",
        lambda m: _digits_hindi(m.group(1)) + m.group(2),
        text, flags=re.I)
    # Bahut lambi digit-string (account number) ank-dar-ank
    text = re.sub(r"\b\d{11,}\b",
                  lambda m: _digits_hindi(m.group(0)), text)
    # Date: 23/12/2026 ya 5/6/26 -> तेईस दिसंबर दो हज़ार छब्बीस
    def _date(m):
        d, mo, y = int(m.group(1)), int(m.group(2)), int(m.group(3))
        if y < 100:
            y += 2000
        month_days = [31, 29 if y % 4 == 0 and (y % 100 or y % 400 == 0)
                      else 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]
        if 1 <= mo <= 12 and 1 <= d <= month_days[mo - 1]:
            return f"{_num_hindi(d)} {_MONTHS_HI[mo - 1]} {_num_hindi(y)}"
        return m.group(0)
    text = re.sub(r"\b(\d{1,2})[/-](\d{1,2})[/-](\d{4}|\d{2})\b",
                  _date, text)
    # Time: period pehle rakho taaki "11:30 am par" -> "सुबह ग्यारह बजकर
    # तीस मिनट पर" bane, "मिनट सुबह पर" nahi. 24-ghante wala bhi samjho,
    # galat time (25:70) chhedo mat.
    def _time(m):
        h, mi = int(m.group(1)), int(m.group(2))
        mer = (m.group(3) or "").lower()
        if mi > 59 or h > 23 or (mer and not 1 <= h <= 12):
            return m.group(0)
        if mer == "am":
            period = "रात" if h == 12 else "सुबह"
        elif mer == "pm":
            period = ("दोपहर" if h == 12 or h <= 4
                      else "शाम" if h <= 7 else "रात")
        elif h == 0:
            period, h = "रात", 12
        elif h > 12:
            period = "दोपहर" if h <= 16 else "शाम" if h <= 19 else "रात"
            h -= 12
        else:
            period = ""
        core = (f"{_num_hindi(h)} बजे" if mi == 0
                else f"{_num_hindi(h)} बजकर {_num_hindi(mi)} मिनट")
        return f"{period} {core}" if period else core
    text = re.sub(r"\b(\d{1,2}):(\d{2})\s*(am|pm)?\b", _time,
                  text, flags=re.I)
    def _currency_range(m):
        unit = _CURRENCY_HI[m.group(1).lower().rstrip(".")]
        return (_number_words(m.group(2)) + " से "
                + _number_words(m.group(3)) + " " + unit)
    text = re.sub(r"(₹|\bRs\.?|\$|€|£)\s*([\d,]+(?:\.\d+)?)"
                  r"\s*-\s*([\d,]+(?:\.\d+)?)",
                  _currency_range, text, flags=re.I)
    # Range: 10-15 -> दस से पंद्रह (yeh minus nahi hai) — negative se pehle
    for _ in range(3):
        text = re.sub(r"(\d)\s*-\s*(\d)", r"\1 से \2", text)
    # Currency/percent/decimal ek saath, sign ke saath — order ulta ho to
    # ₹4,999.50 aur 3.5% dono bigadte the (audit 30 Dec).
    def _currency(m):
        unit = _CURRENCY_HI[m.group(2).lower().rstrip(".")]
        return _number_words(m.group(1) + m.group(3)) + " " + unit
    text = re.sub(r"(-?)\s*(₹|\bRs\.?|\$|€|£)\s*([\d,]+(?:\.\d+)?|\.\d+)",
                  _currency, text, flags=re.I)
    text = re.sub(r"(-?(?:[\d,]+(?:\.\d+)?|\.\d+))\s*%",
                  lambda m: _number_words(m.group(1)) + " प्रतिशत", text)
    # Version: 2.5.1 -> दो दशमलव पाँच दशमलव एक
    text = re.sub(
        r"\b\d+(?:\.\d+){2,}\b",
        lambda m: " दशमलव ".join(_num_hindi(int(x))
                                  for x in m.group(0).split(".")), text)
    # Decimal (sign ke saath / bina poore ank ke bhi): -4.5, .5
    text = re.sub(r"-?(?:\d+\.\d+|\.\d+)",
                  lambda m: _number_words(m.group(0)), text)
    # Negative: -500 -> माइनस पाँच सौ
    text = re.sub(r"-\s*(\d[\d,]*)",
                  lambda m: "माइनस " + _num_hindi(
                      int(m.group(1).replace(",", ""))), text)
    # Ordinal: 1st/2nd/3rd/4th/21st -> पहला/दूसरा/तीसरा/चौथा/इक्कीसवाँ
    def _ordinal(m):
        n = int(m.group(1))
        if n == 0:
            return m.group(0)
        return {1: "पहला", 2: "दूसरा", 3: "तीसरा", 4: "चौथा"}.get(
            n, _num_hindi(n) + "वाँ")
    text = re.sub(r"\b(\d+)(?:st|nd|rd|th)\b", _ordinal, text,
                  flags=re.I)
    # Slash/colon: ank ke beech = बटा (10/10, 2:1), baaki jagah pause
    for _ in range(3):
        text = re.sub(r"(\d)\s*/\s*(\d)", r"\1 बटा \2", text)
        text = re.sub(r"(\d)\s*:\s*(\d)", r"\1 बटा \2", text)
    text = text.replace("/", " ").replace(":", ", ")
    text = re.sub(r"(?<=[A-Za-z])-(?=[A-Za-z])", " ", text)  # follow-up
    text = text.replace(" - ", ", ")
    # Baaki ank Hindi shabdon me
    text = re.sub(r"\b\d[\d,]*\b",
                  lambda m: _num_hindi(int(m.group(0).replace(",", ""))),
                  text)
    # Akele bache chinh
    for sym, word in (("₹", " रुपये "), ("%", " प्रतिशत "),
                      ("$", " डॉलर "), ("€", " यूरो "), ("£", " पाउंड "),
                      ("&", " और "), ("+", " प्लस "), ("=", " बराबर "),
                      ("@", " ऐट ")):
        text = text.replace(sym, word)
    # Hinglish shabd Devanagari me; map me na ho aur ALL-CAPS ho to
    # acronym samajh kar akshar-dar-akshar bolo (CRM -> सी आर एम)
    def _swap(m):
        word = m.group(0)
        mapped = _WORD_MAP.get(word.lower())
        if mapped:
            return mapped
        if word.isupper() and 2 <= len(word) <= 6:
            return " ".join(_LETTERS_HI[ch] for ch in word)
        return word
    text = re.sub(r"[A-Za-z]+", _swap, text)
    text = re.sub(r"\s+", " ", text).strip()
    text = re.sub(r"\s+([।.!?,])", r"\1", text)
    if text and text[-1] not in "।.!?":
        text += "।"
    return text


# Sirf Hinglish pehchanne wale shabd — English me bhi aane wale shabd
# (main, to, me, par, time, plan, service...) jaan-boojh kar bahar hain,
# taaki English line galti se Hindi mode me na chali jaye.
_HINGLISH_ONLY = {
    "ji", "bhai", "sahab", "namaste", "aap", "aapka", "aapki", "aapko",
    "aapne", "samajh", "sakta", "hu", "hoon", "pehle", "fayda", "lijiye",
    "keemat", "baad", "chhoti", "kisht", "shuru", "karte", "hain",
    "kaisa", "rahega", "bhej", "bhejo", "dunga", "jankari", "chinta",
    "bilkul", "sahi", "bina", "bharose", "aage", "badhna", "nahi",
    "chahiye", "aaj", "shaam", "subah", "kis", "baat", "karna", "karo",
    "rahegi", "bohot", "mehenga", "milega", "milegi", "kya", "ye",
    "hai", "aur", "dhanyavaad", "shukriya", "sirf", "jayega", "saath",
    "bhi", "agar", "jab", "tab", "mein", "ke", "se", "ho", "dekh",
    # audit 30 Dec: "Kal subah call karenge" pehle English classify hota tha
    "kal", "haan", "theek", "thik", "zyada", "kam", "karenge",
    "karunga", "dekhiye", "suniye", "boliye", "bataiye", "kijiye",
    "dijiye", "chahte", "chahta", "denge", "lenge", "aayega", "wala",
    "wali", "bhaiya", "kripya", "tarikh", "hoga", "hogi", "tha", "thi",
    "raha", "rahi", "gaya", "aaya", "kiya", "diya", "liya", "kaam",
    "mahina", "mahine", "saal", "paisa", "paise", "rupaye", "ghar",
    "dukaan", "aadmi", "dost", "malik", "grahak", "graahak", "naya",
    "purana", "achha", "achhi", "bada", "badi", "chhota", "thoda",
    "thodi", "poora", "sasta", "mushkil", "aasan", "zaroor", "zaroori",
    "samasya", "dikkat", "pareshani", "mauka", "samay", "waqt",
    "jaldi", "bharosa", "sawaal", "sawal", "jawaab", "jawab", "salaah",
    "salah", "faisla", "galti", "pakka", "mazboot", "kamzor",
    "himmat", "kuch", "sab", "kab", "kyun", "kaise", "kahan", "kaun",
    "kitna", "kitne", "kitni", "abhi", "phir", "lekin", "magar",
    "isliye", "kyunki", "chalo", "dekho", "suno", "batao", "dono",
    "chalega", "pasand", "aaye", "mera", "meri", "ko", "ka", "ki",
    "ne",
}

def detect_language(text: str) -> str:
    """'hi' ya 'en': Devanagari/Hinglish -> Hindi awaz, pure English ->
    English awaz (wahi voice clone). Detect sirf Hinglish-only shabdon
    se, taaki English line galti se Hindi mode me na chali jaye."""
    if re.search(r"[\u0900-\u097F]", text or ""):
        return "hi"
    words = re.findall(r"[A-Za-z]+", (text or "").lower())
    hits = sum(1 for w in words if w in _HINGLISH_ONLY)
    if words and (hits >= 3 or hits / len(words) > 0.3):
        return "hi"
    return "en"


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
    return [c for c in chunks
            if re.search(r"[A-Za-z0-9\u0900-\u097F]", c)]


def available() -> bool:
    """Reference recording sach me hai (file hai, khaali nahi)?"""
    try:
        return os.path.isfile(REFERENCE) and os.path.getsize(REFERENCE) > 0
    except OSError:
        return False


def is_loaded() -> bool:
    """XTTS model memory me load ho chuka hai?"""
    return _tts is not None


def preload() -> bool:
    """XTTS model pehle se load kar lo — server startup par call karo,
    taaki pehli customer call par model-load ki der (CPU par minutes,
    pehli baar download bhi) na lage. Thread-safe hai (_load ka lock),
    aur fail ho to False deta hai, crash nahi karta — caller bina
    apni-awaz ke fallback par ja sakta hai."""
    if not available():
        print("[own-voice] preload skip: reference recording nahi hai")
        return False
    try:
        _load()
        return True
    except Exception as e:
        print(f"[own-voice] preload fail: {type(e).__name__}: {e}")
        return False


def _voice_speed(lang: str) -> float:
    """VOICE_SPEED env galat ho to crash nahi, default par raho."""
    default = 1.3 if lang == "hi" else 1.25
    try:
        speed = float(os.getenv("VOICE_SPEED", str(default)))
    except ValueError:
        speed = default
    return min(2.0, max(0.5, speed))


def synthesize_wav(text: str) -> bytes:
    """Apni awaz me bolo -> WAV bytes (24 kHz)."""
    if not text or not re.search(r"[A-Za-z0-9\u0900-\u097F]", text):
        raise ValueError("khaali text — bolne ke liye kuch nahi hai")
    if not available():
        raise FileNotFoundError("reference recording nahi mili")
    tts = _load()
    # Language detect: Devanagari/Hinglish -> Hindi, pure English -> English
    lang = detect_language(text)
    spoken = normalize_for_speech(text) if lang == "hi" else text.strip()
    chunks = _split_chunks(spoken)
    if not chunks:
        raise ValueError("khaali text — bolne ke liye kuch nahi hai")
    # Top salesperson flow: Hindi 120-140 wpm, English 145-165 wpm.
    # Clone default dheere bolta hai, isliye speed badhai hai.
    speed = _voice_speed(lang)
    wav = []
    with _synth_lock:
        for i, chunk in enumerate(chunks):
            if i:  # sentence ke beech insaan jaisa pause 0.3s
                wav.extend([0.0] * int(24000 * 0.3))
            wav.extend(tts.tts(text=chunk, speaker_wav=REFERENCE,
                               language=lang, speed=speed,
                               temperature=0.65, repetition_penalty=2.0,
                               top_k=50, top_p=0.85))
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(24000)
        import array
        samples = array.array("h", (max(-32767, min(32767, int(x * 32767))) for x in wav))
        w.writeframes(samples.tobytes())
    return buf.getvalue()
