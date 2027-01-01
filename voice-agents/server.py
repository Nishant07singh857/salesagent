"""
FastAPI server: Twilio se call receive karta hai, har agent ke liye alag webhook.

Twilio number webhooks (POST):
  /voice/menu      → 1 number pe teenon agents (IVR: 1/2/3 dabao)
  /voice/booking   → booking agent (apna number)
  /voice/support   → support agent (apna number)
  /voice/lead      → lead agent (apna number)

  /media/<agent>   → real-time audio websocket (Twilio Media Streams)

Run:  ./start.sh        ya:  python server.py   (+ ngrok http 8000)
"""
import asyncio
import base64
import hashlib
import hmac
import json
import os

from dotenv import load_dotenv
from fastapi import FastAPI, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import PlainTextResponse

from agents import AGENTS
from brain import CallBrain, mulaw_to_frames, synthesize

load_dotenv()
DOMAIN = os.getenv("PUBLIC_DOMAIN", "REPLACE-WITH-ngrok-domain")
# Privacy: caller/agent ki baat-cheet sirf explicit debug opt-in par log hogi.
DEBUG_TRANSCRIPT = os.getenv("DEBUG_TRANSCRIPT", "").strip().lower() in ("1", "true", "yes")
# Twilio webhook signature check (opt-in): TWILIO_AUTH_TOKEN set ho to har
# /voice/* POST verify hoga; set na ho to purana behaviour + warning.
TWILIO_AUTH_TOKEN = os.getenv("TWILIO_AUTH_TOKEN", "")

if DOMAIN == "REPLACE-WITH-ngrok-domain":
    print("[warn] PUBLIC_DOMAIN set nahi hai — TwiML ka Stream URL galat "
          "jayega aur call connect nahi hogi. .env me PUBLIC_DOMAIN dalo.", flush=True)
if not TWILIO_AUTH_TOKEN:
    print("[warn] TWILIO_AUTH_TOKEN set nahi hai — /voice/* webhooks bina "
          "signature check ke chal rahe hain (koi bhi POST kar sakta hai).", flush=True)


def _valid_twilio_signature(request: Request, form) -> bool:
    """Twilio ka X-Twilio-Signature verify karo (token set ho tabhi)."""
    if not TWILIO_AUTH_TOKEN:
        return True
    signature = request.headers.get("x-twilio-signature", "")
    url = f"https://{DOMAIN}{request.url.path}"
    payload = url + "".join(k + str(form[k]) for k in sorted(form.keys()))
    expected = base64.b64encode(
        hmac.new(TWILIO_AUTH_TOKEN.encode(), payload.encode(), hashlib.sha1).digest()
    ).decode()
    return hmac.compare_digest(expected, signature)


def _forbidden() -> PlainTextResponse:
    return PlainTextResponse("Forbidden", status_code=403)

app = FastAPI()


@app.on_event("startup")
def _preload_own_voice():
    """Apni awaz ka model pehle se load karo (background me), taaki
    pehli call par model-load ki der na pade. Fail ho to Piper fallback
    waise hi chalega — server rukna nahi chahiye."""
    if os.getenv("TTS_PROVIDER", "own") != "own":
        return
    import threading

    def _run():
        try:
            import own_voice
            own_voice.preload()
        except Exception:
            pass

    threading.Thread(target=_run, daemon=True).start()


def twiml_stream(agent: str) -> str:
    return (
        '<?xml version="1.0" encoding="UTF-8"?><Response><Connect>'
        f'<Stream url="wss://{DOMAIN}/media/{agent}"/></Connect></Response>'
    )


def _menu_response() -> PlainTextResponse:
    return PlainTextResponse(
        '<?xml version="1.0" encoding="UTF-8"?><Response>'
        f'<Gather numDigits="1" action="https://{DOMAIN}/voice/route" method="POST">'
        "<Say language='hi-IN'>Namaste! Appointment ke liye 1 dabayein. "
        "Support ke liye 2 dabayein. Sales ke liye 3 dabayein.</Say>"
        "</Gather></Response>",
        media_type="text/xml",
    )


@app.post("/voice/menu")
async def voice_menu(request: Request):
    if not _valid_twilio_signature(request, await request.form()):
        return _forbidden()
    return _menu_response()


@app.post("/voice/route")
async def voice_route(request: Request):
    form = await request.form()
    if not _valid_twilio_signature(request, form):
        return _forbidden()
    digit = (form.get("Digits") or "").strip()
    target = {"1": "booking", "2": "support", "3": "lead"}.get(digit)
    if target:
        return PlainTextResponse(twiml_stream(target), media_type="text/xml")
    return _menu_response()  # galat input → menu dobara


@app.post("/voice/{agent}")
async def voice_agent(agent: str, request: Request):
    if not _valid_twilio_signature(request, await request.form()):
        return _forbidden()
    if agent not in AGENTS:
        return PlainTextResponse(
            "<Response><Say>Galat number.</Say></Response>",
            media_type="text/xml",
        )
    return PlainTextResponse(twiml_stream(agent), media_type="text/xml")


async def _speak(ws: WebSocket, stream_sid: str, brain: CallBrain, text: str):
    """Agent ka jawab audio me badalke Twilio ko bhejo. Barge-in pe beech me ruko."""
    brain.begin_speaking()
    try:
        mulaw = await asyncio.wait_for(asyncio.to_thread(synthesize, text), timeout=30)
        for payload in mulaw_to_frames(mulaw):
            if brain.interrupted():
                await ws.send_text(
                    json.dumps({"event": "clear", "streamSid": stream_sid})
                )
                break
            await ws.send_text(
                json.dumps({
                    "event": "media",
                    "streamSid": stream_sid,
                    "media": {"payload": payload},
                })
            )
            await asyncio.sleep(0.02)  # real-time pace pe bhejo
    except Exception as e:
        print(f"[Speech Synthesis Warning] {e}", flush=True)
    finally:
        brain.end_speaking()


@app.websocket("/media/{agent_name}")
async def media_stream(ws: WebSocket, agent_name: str):
    if agent_name not in AGENTS:
        await ws.close()
        return
    await ws.accept()
    brain = CallBrain(AGENTS[agent_name])
    stream_sid = None

    async def process_turns():
        """Background loop: caller ruke → transcribe → socho → bolo."""
        while True:
            await asyncio.sleep(0.05)
            try:
                if brain.turn_ready():
                    user_text, reply = await brain.handle_turn()
                    if reply and stream_sid:
                        if DEBUG_TRANSCRIPT:
                            print(f"[caller] {user_text}\n[agent]  {reply}", flush=True)
                        await _speak(ws, stream_sid, brain, reply)
            except Exception as e:  # ek turn ki galti se call na mare
                print(f"[turn warning] {e}", flush=True)

    processor = asyncio.create_task(process_turns())
    try:
        async for raw in ws.iter_text():
            try:
                msg = json.loads(raw)
            except (ValueError, TypeError):
                continue  # kharab message ignore, call chalti rahe
            event = msg.get("event")
            if event == "start":
                stream_sid = (msg.get("start") or {}).get("streamSid")
                if not stream_sid:
                    continue
                print(f"[call] {agent_name} agent, stream {stream_sid}", flush=True)
                await _speak(ws, stream_sid, brain, brain.agent["greeting"])
            elif event == "media":
                try:
                    brain.feed_audio(base64.b64decode((msg.get("media") or {})["payload"]))
                except Exception:
                    continue  # kharab audio frame ignore
            elif event == "stop":
                print("[call] khatam", flush=True)
                break
    except WebSocketDisconnect:
        pass
    finally:
        processor.cancel()


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host=os.getenv("HOST", "0.0.0.0"),
                port=int(os.getenv("PORT", "8000")))
