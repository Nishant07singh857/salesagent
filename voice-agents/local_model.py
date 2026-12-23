"""
Local Hindi + Hinglish sales model (trained 2026-12-19).

Base: Qwen/Qwen2.5-0.5B-Instruct + LoRA adapter trained on 1,800
Hindi (Devanagari) + Hinglish (Roman Hindi) sales examples.
Customer jis language me bole, agent usi language me jawab deta hai.

Setup:
  pip install -r requirements-local.txt
  Adapter files model/hindi-hinglish-lora/ me rakho
  (adapter_model.safetensors + adapter_config.json + tokenizer.json).
  .env me LLM_PROVIDER=local set karo.

Note: ye chhota model hai — tool-calling (booking wagera) isme nahi hai.
Tools chahiye to LLM_PROVIDER=groq rakho.
"""
import logging
import os
import re
import threading

BASE_MODEL = os.getenv("LOCAL_BASE_MODEL", "Qwen/Qwen2.5-0.5B-Instruct")
ADAPTER_PATH = os.getenv(
    "LOCAL_ADAPTER_PATH",
    os.path.join(os.path.dirname(os.path.abspath(__file__)),
                 "model", "hindi-hinglish-lora"),
)

log = logging.getLogger(__name__)

SYSTEM_PROMPT = (
    "Tum sales representative Nishant ho. Customer ki language "
    "me jawab do: Hindi, Hinglish ya English. 1-2 chhote sentences."
)

_model = None
_tokenizer = None
_lock = threading.Lock()
_gen_lock = threading.Lock()  # parallel calls ek model par na takrayein


_avail_cache = {"sig": None, "ok": False}
_load_failed_sig = None


def _adapter_signature():
    """Teeno zaroori file ki haalat — badle to cache khud refresh."""
    sig = []
    for name in ("adapter_model.safetensors", "adapter_config.json",
                 "tokenizer.json", "tokenizer_config.json"):
        path = os.path.join(ADAPTER_PATH, name)
        try:
            st = os.stat(path)
            sig.append((name, st.st_size, int(st.st_mtime)))
        except OSError:
            sig.append((name, 0, 0))
    return tuple(sig)


def available() -> bool:
    """Adapter tabhi ready jab safetensors + config + tokenizer teeno hon.
    Ek baar fail hua load yaad rakha jata hai — har turn par dobara
    koshish ka kharcha nahi, jab tak files na badlein."""
    sig = _adapter_signature()
    if _avail_cache["sig"] == sig:
        return _avail_cache["ok"] and sig != _load_failed_sig
    sizes = {name: size for name, size, _ in sig}
    ok = (sizes["adapter_model.safetensors"] > 0
          and sizes["adapter_config.json"] > 0
          and (sizes["tokenizer.json"] > 0
               or sizes["tokenizer_config.json"] > 0))
    if not ok:
        missing = [n for n, size, _ in sig if size == 0]
        log.warning("Local adapter adhura hai, missing: %s", ", ".join(missing))
    _avail_cache.update(sig=sig, ok=ok)
    return ok and sig != _load_failed_sig


def _load():
    global _model, _tokenizer
    if _model is not None:
        return _model, _tokenizer
    with _lock:
        if _model is None:
            global _load_failed_sig
            sig = _adapter_signature()
            if sig == _load_failed_sig:
                raise RuntimeError("Local model pehle fail ho chuka hai; "
                                   "adapter files theek karke restart karo.")
            try:
                import torch
                from peft import PeftModel
                from transformers import AutoModelForCausalLM, AutoTokenizer

                torch.set_num_threads(os.cpu_count() or 4)
                tok = AutoTokenizer.from_pretrained(BASE_MODEL)
                base = AutoModelForCausalLM.from_pretrained(
                    BASE_MODEL, dtype=torch.bfloat16)
                model = PeftModel.from_pretrained(base, ADAPTER_PATH)
                model.eval()
            except Exception:
                _load_failed_sig = sig  # har turn par retry ka kharcha band
                raise
            _tokenizer, _model = tok, model
    return _model, _tokenizer


# Apni (male) awaz use ho to female grammar ko male me badlo
_MALE_FIXES = [
    ("sakti hu", "sakta hu"), ("sakti hoon", "sakta hoon"),
    ("chahti hu", "chahta hu"), ("rahi hu", "raha hu"),
    ("rahi hoon", "raha hoon"), ("deti hu", "deta hu"),
    ("leti hu", "leta hu"), ("karungi", "karunga"),
    ("dungi", "dunga"), ("lungi", "lunga"),
    ("bhejti hu", "bhejta hu"), ("samjhati hu", "samjhata hu"),
    ("सकती हूँ", "सकता हूँ"), ("चाहती हूँ", "चाहता हूँ"),
    ("रही हूँ", "रहा हूँ"), ("देती हूँ", "देता हूँ"),
    ("करूँगी", "करूँगा"), ("दूँगी", "दूँगा"), ("लूँगी", "लूँगा"),
    ("भेजती हूँ", "भेजता हूँ"), ("समझाती हूँ", "समझाता हूँ"),
]


def _clean(text: str) -> str:
    text = re.sub(r"[*#_~�]", "", text).strip()
    if os.getenv("VOICE_GENDER", "male").lower() == "male":
        for female, male in _MALE_FIXES:
            text = text.replace(female, male)
    # Adhoora last sentence kaat do (generation limit par ruk gaya ho to)
    parts = re.split(r"(?<=[.!?।])\s+", text)
    parts = [p.strip() for p in parts if p.strip()]
    complete = [p for p in parts if p[-1] in ".!?।"]
    if complete:
        text = " ".join(complete[:2])
    return text.strip()


def local_reply(history: list, user_text: str) -> str:
    """History (role/content dicts) + customer text -> agent reply."""
    import torch

    model, tok = _load()
    messages = [{"role": "system", "content": SYSTEM_PROMPT}]
    for turn in (history or [])[-6:]:
        if turn.get("role") in ("user", "assistant") and turn.get("content"):
            messages.append({"role": turn["role"],
                             "content": str(turn["content"])})
    messages.append({"role": "user", "content": user_text})

    enc = tok.apply_chat_template(messages, tokenize=True,
                                  add_generation_prompt=True,
                                  return_tensors="pt")
    ids = enc["input_ids"] if hasattr(enc, "keys") else enc
    with _gen_lock, torch.no_grad():
        out = model.generate(input_ids=ids, max_new_tokens=90,
                             temperature=0.6, do_sample=True,
                             repetition_penalty=1.1,
                             pad_token_id=tok.eos_token_id)
    reply = tok.decode(out[0][ids.shape[1]:], skip_special_tokens=True)
    return _clean(reply) or "Ji, samajh gaya. Aap aage bataiye."
