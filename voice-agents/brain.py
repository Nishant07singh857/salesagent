"""
Brain: Sunna (Whisper STT with Noise Suppression) -> Sochna (local Hindi+Hinglish model / Groq LLM + tools) -> Bolna (Piper TTS)

Audio format: Twilio 8kHz mu-law frames.
  - STT ke liye: 8kHz mu-law -> 16kHz PCM (Whisper ko 16k chahiye)
  - TTS ke baad: Piper WAV -> 8kHz mu-law (Twilio ko wapas bhejne ke liye)

Features:
  - Ambient noise filtering via RMS energy gating
  - Hallucination rejection
  - Real-time barge-in cut-off
  - Groq Whisper Cloud (fast, zero DLL issues) + local faster-whisper fallback
"""
import asyncio
import audioop
import base64
import io
import json
import os
import re
import subprocess
import wave

import httpx
from dotenv import load_dotenv

load_dotenv()

WHISPER_MODEL = os.getenv("WHISPER_MODEL", "small")
# Auto-detect default: Hindi / Hinglish / English teeno transcribe hon.
# .env me WHISPER_LANGUAGE=hi jaisi value do to wahi language force hogi.
_wl = os.getenv("WHISPER_LANGUAGE", "").strip().lower()
WHISPER_LANGUAGE = None if _wl in ("", "auto") else _wl
GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")
GROQ_MODEL = os.getenv("GROQ_MODEL", "openai/gpt-oss-120b")
_BASE_DIR = os.path.dirname(os.path.abspath(__file__))


def _abs_path(env_name: str, default_rel: str) -> str:
    """Env path relative ho to voice-agents/ folder se resolve karo,
    taaki server kisi bhi directory se start ho, voice mil jaye."""
    path = os.getenv(env_name, default_rel)
    return path if os.path.isabs(path) else os.path.join(_BASE_DIR, path)


PIPER_MODEL = _abs_path("PIPER_MODEL_PATH", "voices/hi_IN.onnx")
PIPER_CONFIG = _abs_path("PIPER_CONFIG_PATH", "voices/hi_IN.onnx.json")
LLM_PROVIDER = os.getenv("LLM_PROVIDER", "local")  # local | groq
def _voice_gain() -> float:
    """VOICE_GAIN galat value par crash nahi — default 1.6, clamp 0.5-3.0."""
    try:
        return min(3.0, max(0.5, float(os.getenv("VOICE_GAIN", "1.6"))))
    except (TypeError, ValueError):
        return 1.6


VOICE_GAIN = _voice_gain()  # awaz thodi loud

GROQ_URL = "https://api.groq.com/openai/v1/chat/completions"

# Repetitive hallucination phrases emitted by Whisper on faint noise or silence
# Sirf silence-hallucination phrase. "haan"/"achha"/"bye" asli jawab ho
# sakte hain, isliye blacklist me NAHI hain.
HALLUCINATION_BLACKLIST = {
    "thank you", "thank you.", "thanks for watching", "subtitles by",
    "you", "...", "so", "the"
}

_model = None
_groq_client = None


def _get_groq_client():
    global _groq_client
    if _groq_client is None and GROQ_API_KEY and "demo" not in GROQ_API_KEY.lower():
        try:
            from groq import Groq
            _groq_client = Groq(api_key=GROQ_API_KEY)
        except Exception as e:
            print(f"[Brain] Could not initialize Groq SDK: {e}")
    return _groq_client


def _whisper():
    """Local faster-whisper model lazy-load (fallback if available)."""
    global _model
    if _model is None:
        try:
            from faster_whisper import WhisperModel
            _model = WhisperModel(WHISPER_MODEL, device="cpu", compute_type="int8")
        except Exception as e:
            print(f"[Brain] Local faster-whisper unavailable ({e}), using cloud STT.")
    return _model


def _http_client() -> httpx.AsyncClient:
    proxy_url = os.environ.get("https_proxy") or os.environ.get("HTTPS_PROXY")
    return httpx.AsyncClient(timeout=8, trust_env=False, proxy=proxy_url)


def transcribe(pcm_8k: bytes) -> str:
    """
    8kHz 16-bit PCM bytes -> clean transcribed text.
    Filters out background noise, ambient room hiss, and whisper hallucinations.
    """
    if not pcm_8k or len(pcm_8k) < 8000:  # < 0.5s is too short
        return ""

    # 1. Noise Floor Gate: If overall RMS is below 480, it is ambient room noise/silence
    rms = audioop.rms(pcm_8k, 2)
    if rms < 480:
        return ""

    # 2. Resample 8kHz -> 16kHz
    pcm_16k, _ = audioop.ratecv(pcm_8k, 2, 1, 8000, 16000, None)
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(16000)
        w.writeframes(pcm_16k)
    buf.seek(0)
    buf.name = "audio.wav"

    raw_text = ""

    # 3. Prefer Groq Whisper Cloud (fastest, most accurate, zero DLL dependencies)
    groq = _get_groq_client()
    if groq is not None:
        try:
            stt_kwargs = {"model": "whisper-large-v3", "file": buf,
                          "temperature": 0.0}
            if WHISPER_LANGUAGE:
                stt_kwargs["language"] = WHISPER_LANGUAGE
            res = groq.audio.transcriptions.create(**stt_kwargs)
            raw_text = (res.text or "").strip()
        except Exception as err:
            print(f"[Brain STT] Groq cloud transcription notice: {err}")

    # 4. Fallback to local faster-whisper if Groq cloud was unavailable
    if not raw_text:
        model = _whisper()
        if model is not None:
            try:
                buf.seek(0)
                segments, _ = model.transcribe(
                    buf,
                    language=WHISPER_LANGUAGE,
                    beam_size=1,
                    vad_filter=True,
                    vad_parameters=dict(min_silence_duration_ms=500, threshold=0.5)
                )
                filtered = []
                for s in segments:
                    if getattr(s, 'no_speech_prob', 0) > 0.6:
                        continue
                    filtered.append(s.text)
                raw_text = "".join(filtered).strip()
            except Exception as e:
                print(f"[Brain STT] Local whisper transcription error: {e}")

    # 5. Hallucination & Low-Quality Filter
    cleaned = raw_text.strip().strip(".?! ")
    if not cleaned or len(cleaned) < 2:
        return ""

    if cleaned.lower() in HALLUCINATION_BLACKLIST:
        return ""

    return cleaned


async def llm_reply(agent: dict, history: list, user_text: str) -> str:
    """
    Groq LLM call + tool-calling loop.
    Returns: agent ka jawab (text).
    """
    # Local Hindi+Hinglish trained model (default). Tools isme nahi hain;
    # booking tools chahiye to .env me LLM_PROVIDER=groq rakho.
    if LLM_PROVIDER == "local":
        try:
            import local_model
            if local_model.available():
                return await asyncio.to_thread(
                    local_model.local_reply, history, user_text)
            print("[Brain LLM] Local adapter nahi mila, Groq par ja raha hu.")
        except Exception as ex:
            print(f"[Brain LLM] Local model error ({ex}), Groq fallback.")

    from tools_impl import dispatch

    messages = [{"role": "system", "content": agent["system_prompt"]}]
    messages += history
    messages.append({"role": "user", "content": user_text})

    # Model fallback list (dedupe, order same). Galat/nonexistent model nahi.
    candidate_models = list(dict.fromkeys(
        [GROQ_MODEL, "openai/gpt-oss-120b", "openai/gpt-oss-20b"]))

    async with _http_client() as client:
        for _ in range(3):  # tool -> result -> (tool) -> final jawab
            resp = None
            for model_name in candidate_models:
                try:
                    resp = await client.post(
                        GROQ_URL,
                        headers={"Authorization": f"Bearer {GROQ_API_KEY}"},
                        json={
                            "model": model_name,
                            "messages": messages,
                            "tools": agent.get("tools", []),
                            "tool_choice": "auto" if agent.get("tools") else None,
                            "temperature": 0.6,
                            "max_tokens": 150,  # short response for phone pace
                        },
                    )
                    resp.raise_for_status()
                    break
                except httpx.HTTPStatusError as ex:
                    print(f"[Brain LLM] Model {model_name} attempt: {ex}")
                    code = ex.response.status_code
                    if 400 <= code < 500 and code != 429:
                        # Auth/bad-request galti dusre model se bhi nahi
                        # sudhregi — retry band, call par khamoshi mat badhao.
                        return "Haanji, ek second rukiye..."
                except Exception as ex:
                    print(f"[Brain LLM] Model {model_name} attempt: {ex}")

            if not resp or resp.status_code != 200:
                return "Haanji, ek second rukiye..."

            try:
                msg = resp.json()["choices"][0]["message"]
            except Exception as ex:
                print(f"[Brain LLM] Malformed Groq response: {ex}")
                return "Haanji, ek second rukiye..."
            messages.append(msg)

            tool_calls = msg.get("tool_calls") or []
            if not tool_calls:
                content = (msg.get("content") or "").strip()
                # Clean out any thought tokens or markdown
                content = re.sub(r"<think>.*?</think>", "", content, flags=re.DOTALL)
                content = re.sub(r"[*#_~]", "", content).strip()
                return content or "Theek hai, samajh gaya."

            for tc in tool_calls:
                try:
                    args = json.loads(tc["function"]["arguments"] or "{}")
                    result = dispatch(tc["function"]["name"], args)
                except Exception as ex:
                    print(f"[Brain LLM] Tool error: {ex}")
                    result = "Tool chal nahi paya, customer se maafi maang kar aage badho."
                messages.append(
                    {"role": "tool", "tool_call_id": tc.get("id", ""),
                     "content": str(result)}
                )

    return "Hmm, samajh gaya."


TTS_PROVIDER = os.getenv("TTS_PROVIDER", "own")  # own (apni awaz) | piper


def synthesize(text: str) -> bytes:
    """Text -> 8 kHz mu-law bytes (Twilio-ready).
    Pehle apni awaz (own voice clone), na mile to Priyamvada (Piper)."""
    if TTS_PROVIDER == "own":
        try:
            import own_voice
            if own_voice.available():
                return _wav_to_mulaw(own_voice.synthesize_wav(text))
        except Exception as e:
            print(f"[own-voice fallback to piper] {e}")
    return _synthesize_piper(text)


def _wav_to_mulaw(wav_bytes: bytes) -> bytes:
    with wave.open(io.BytesIO(wav_bytes), "rb") as w:
        rate, pcm = w.getframerate(), w.readframes(w.getnframes())
    if rate != 8000:
        pcm, _ = audioop.ratecv(pcm, 2, 1, rate, 8000, None)
    return _loud_mulaw(pcm)


def _loud_mulaw(pcm: bytes) -> bytes:
    if VOICE_GAIN != 1.0:
        import array, math
        samples = array.array("h")
        samples.frombytes(pcm)
        pcm = array.array("h", (
            int(32000 * math.tanh((x * VOICE_GAIN) / 32000)) for x in samples)).tobytes()
    return audioop.lin2ulaw(pcm, 2)


def _synthesize_piper(text: str) -> bytes:
    """
    Text -> 8kHz mu-law bytes (Twilio ready) via Piper.
    Raises RuntimeError agar Piper model files nahi milein.
    """
    if not (os.path.exists(PIPER_MODEL) and os.path.exists(PIPER_CONFIG)):
        raise RuntimeError(
            f"Piper voice files nahi milein: {PIPER_MODEL}. "
            "piper-voices repo se Hindi voice download karke voices/ me rakho."
        )
    # NOTE: do not pass --quiet. Current piper-tts (1.9.x) has no --quiet
    # flag and silently truncates the audio to ~0.5s when it is passed.
    try:
        proc = subprocess.run(
            ["piper", "--model", PIPER_MODEL, "--config", PIPER_CONFIG,
             "--output_file", "-"],
            input=(text.rstrip() + "\n").encode("utf-8"),
            capture_output=True,
            timeout=30,
        )
    except subprocess.TimeoutExpired:
        raise RuntimeError("Piper timeout (30s) — awaz nahi bani.")
    if proc.returncode != 0:
        raise RuntimeError(f"Piper error: {proc.stderr.decode()[:200]}")
    with wave.open(io.BytesIO(proc.stdout), "rb") as w:
        pcm = w.readframes(w.getnframes())
        rate = w.getframerate()
    if rate != 8000:
        pcm, _ = audioop.ratecv(pcm, 2, 1, rate, 8000, None)
    return _loud_mulaw(pcm)


def mulaw_to_frames(mulaw: bytes, ms: int = 20):
    """mu-law bytes -> base64 frames (20ms = 160 bytes @ 8kHz)."""
    chunk = int(8000 * ms / 1000)
    for i in range(0, len(mulaw), chunk):
        yield base64.b64encode(mulaw[i:i + chunk]).decode()


class CallBrain:
    """
    Ek call ka poora state: audio buffer, noise gating, barge-in, conversation history.

    Flow: feed_audio() har 20ms frame pe -> turn_ready() jab caller ruk jaye ->
          handle_turn() = transcribe -> llm_reply (+tools).
    """

    SILENCE_END_MS = 650   # itni khamoshi = caller ne baat khatam ki
    SPEECH_RMS = 480       # background noise floor filter
    BARGE_RMS = 1400       # bolte waqt isse zyada = caller ne beech me toka

    def __init__(self, agent: dict):
        self.agent = agent
        self.history: list = []
        self._buf = bytearray()
        self._silence_ms = 0
        self._speaking = False
        self._interrupt = asyncio.Event()

    # ---- speaking state (barge-in ke liye) ----
    def begin_speaking(self):
        self._speaking = True
        self._interrupt.clear()

    def end_speaking(self):
        self._speaking = False
        self._interrupt.clear()

    def interrupted(self) -> bool:
        return self._interrupt.is_set()

    # ---- incoming audio ----
    def feed_audio(self, mulaw_frame: bytes):
        """Twilio ka har 20ms audio frame yahan aata hai."""
        pcm = audioop.ulaw2lin(mulaw_frame, 2)
        rms = audioop.rms(pcm, 2)

        if self._speaking:
            if rms > self.BARGE_RMS:  # caller ne beech me bola -> ruko
                self._interrupt.set()
            return

        if rms > self.SPEECH_RMS:
            self._buf.extend(pcm)
            self._silence_ms = 0
        elif self._buf:
            self._silence_ms += 20
            self._buf.extend(pcm)  # chhota pause bhi buffer me

    def turn_ready(self) -> bool:
        return bool(self._buf) and self._silence_ms >= self.SILENCE_END_MS

    # ---- ek poora turn ----
    async def handle_turn(self):
        """
        Returns: (caller_text, agent_reply).
        (None, None) agar audio background noise tha ya kuch samajh nahi aaya.
        """
        pcm = bytes(self._buf)
        self._buf.clear()
        self._silence_ms = 0

        if len(pcm) < 8000:  # < 0.5 sec = noise, ignore
            return None, None

        # Check total buffer energy to eliminate low hum
        total_rms = audioop.rms(pcm, 2)
        if total_rms < self.SPEECH_RMS:
            return None, None

        user_text = await asyncio.to_thread(transcribe, pcm)
        if not user_text or len(user_text.strip()) < 2:
            return None, None

        reply = await llm_reply(self.agent, self.history, user_text)
        if not reply:
            return None, None

        self.history += [
            {"role": "user", "content": user_text},
            {"role": "assistant", "content": reply},
        ]
        self.history = self.history[-10:]  # keep recent turns
        return user_text, reply
