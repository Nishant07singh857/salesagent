# 🎙️ SalesAgent AI — Real-Time Autonomous Duplex Voice Sales Architecture

> **Ek Hindi/Hinglish voice sales agent ka work-in-progress repo: browser web agent, Twilio phone agent aur Android SIM bridge ka source. Sach wali sthiti neeche "Current Project Status" me hai — Twilio live call, Android APK aur web agent ka asal mic test abhi pending hain, isliye ise production-ready mat samjho.**

---

## 📑 Table of Contents
1. [Executive Overview](#-executive-overview)
2. [Current Project Status (क्या-क्या बन चुका है vs क्या बाकी है)](#-current-project-status)
   - [✅ Verified (live test hua hai)](#-1-verified--live-test-hua-hai)
   - [🚧 Roadmap & Next Steps](#-2-what-is-in-progress--roadmap-kya-baki-hai)
3. [Architecture Overview](#-architecture-overview)
4. [Subsystem Breakdown](#-subsystem-breakdown)
   - [1. Realtime Web Voice Agent (`realtime-voice-agent/`)](#1-realtime-web-voice-agent-realtime-voice-agent)
   - [2. Telephony Voice Agent (`voice-agents/`)](#2-telephony-voice-agent-voice-agents)
   - [3. Android Physical SIM Bridge (`android-bridge-source/`)](#3-android-physical-sim-bridge-android-bridge-source)
5. [Sales Intelligence & Datasets (60,000 English lines)](#-sales-intelligence--datasets-60000-english-lines)
6. [Quick Start & Installation](#-quick-start--installation)
   - [Web Voice Agent Setup](#a-real-time-web-agent)
   - [Telephony Python Agent Setup](#b-telephony-agent)
7. [Model Fine-Tuning Guide (Google Colab + Unsloth)](#-model-fine-tuning-guide-colab--unsloth)
8. [Repository Directory Structure](#-repository-directory-structure)
9. [License & Credits](#-license--credits)

---

## 🌟 Executive Overview

**SalesAgent AI** is designed to solve the critical hurdles of commercial voice bots:
- **Groq brain (cloud mode):** Groq inference (`openai/gpt-oss-120b` — purana `llama-3.3-70b` model band ho chuka hai) aur sentence-boundary streaming TTS. Asal latency ka koi measured number abhi nahi hai, isliye "<500ms" jaisa daava nahi kiya gaya.
- **Browser DSP constraints:** Web agent mic par `echoCancellation` / `noiseSuppression` / `autoGainControl` mangta hai. Ye shor kam kar sakta hai, khatm karne ki guarantee nahi — asal mic test abhi pending hai.
- **Barge-In (code me hai, live verify pending):** User beech me bole to playback rokne aur pending generation abort karne ka code hai; asal browser call par ye abhi test nahi hua.
- **Telephony (pending):** Twilio Media Streams ka code hai lekin live Twilio call abhi nahi hui. Android SIM bridge sirf source hai, APK bana/test nahi hua — "carrier bill bachega" wala daava abhi sabit nahi hai.
- **60,000 English Dataset Lines:** Sales dialogue datasets (see dataset section). Note: ye lines English me hain, Hindi training ke liye alag hand-written Hindi+Hinglish data use hua hai.

---

## 📊 Current Project Status

### ✅ 1. Verified — live test hua hai

Sirf wahi "done" likha hai jo asal me chala kar test hua hai:

| Component | Status | Details |
| :--- | :---: | :--- |
| **Phone agent Hindi voice (Priyamvada)** | `Verified` | Piper female Hindi voice `brain.synthesize()` se live test: 8.88 second Hindi greeting, 445 Twilio 20ms frames. Fresh clone par `python download_voice.py` se voice aati hai (61 MB file repo me nahi hai). |
| **Local Hindi+Hinglish model** | `Verified (small model)` | Qwen2.5-0.5B LoRA, 1,800 examples par trained, 8/8 test me language match (Hindi→Hindi, Hinglish→Hinglish). Kuch jawab garbled/truncated ho sakte hain — ye bada production model nahi hai. Adapter binary repo me nahi hai, zip se rakhna padta hai (setup dekho). |
| **Model + voice integration** | `Verified` | End-to-end test: Hindi sawal → local model ka Hindi jawab → Priyamvada awaz → Twilio frames. Local mode me booking tools nahi chalte, unke liye `LLM_PROVIDER=groq` chahiye. |
| **Loud + clean voice output** | `Verified` | `VOICE_GAIN` soft-clip ke saath, awaz tez lekin phat-ti nahi. |
| **Web agent server boot** | `Partial` | Server start hota hai, page aur Start Call UI load hota hai, voice config `hi-IN-SwaraNeural` hai. **Asli Hindi web call test abhi pending hai** (apni machine par Groq key ke saath karna hai). |
| **Sales datasets** | `Present` | Kul **60,000 lines, sab English** (neeche dataset section dekho). Devanagari Hindi lines inme zero hain. |
| **Android SIM bridge** | `Source only` | Sirf Kotlin source code hai. **APK abhi bana/test nahi hua hai.** |
| **Own voice clone** | `Bana hai, slow hai` | Clone ban gaya hai lekin CPU par **1-2 minute per line** lagta hai — live call ke liye abhi kaam ka nahi. Quality par user ka verdict pending hai (Chatterbox test abhi suna nahi gaya). |
| **1.5B model** | `Trained, integrated nahi` | 1.5B model train ho chuka hai lekin repo me integrated **nahi** hai — chalta abhi 0.5B hi hai. |
| **3B training pack** | `Ready, chalana baki` | 3B Colab pack ready hai, user ko khud chalana hai. Train/integrate dono baki. |

---

### 🚧 2. Pending / Roadmap (क्या बाकी है)

| Feature | Status |
| :--- | :--- |
| **Web agent Hindi call test** | Pending — apni machine par `GROQ_API_KEY` ke saath real call test karna hai. |
| **Twilio live call** | Pending — Twilio account, number aur public domain/ngrok ke saath asal phone call test abhi nahi hua. |
| **Android APK** | Pending — source hai, APK build + SIM call test baki hai. |
| **Own voice clone quality/speed** | Pending — clone bana hai par CPU par 1-2 min/line hai; quality verdict (Chatterbox test) pending hai. GPU/pre-render ke bina live call mushkil hai. |
| **1.5B model integration** | Pending — trained hai, repo me lagana aur test karna baki hai. |
| **3B model training** | Pending — Colab pack ready hai, user ko chalana hai; uske baad integration bhi baki. |
| **Guardrail (jhute wade rokna)** | Lag raha hai — agent price/discount/guarantee/refund jaisi baatein khud se na bole, is par kaam chal raha hai. Abhi ise pakka mat samjho; customer demo se pehle test zaroori hai. |
| **Production deployment** | Pending — hosting, CI/eval aur real customer testing baki hai. |
| **Production database** | Pending — abhi local `leads.csv` / `bookings.json` hai. ⚠️ Dono par gitignore pattern hai par file **tracked** hain, isliye asal customer data commit me ja sakta hai — untrack karna baki hai (neeche PII warning dekho). |

---

## 🏗 Architecture Overview

```mermaid
flowchart TD
    subgraph ClientLayer ["Client Layer (Caller)"]
        Browser["Web Browser (WebRTC / Mic)"]
        PhoneSIM["Android Physical SIM (InCallService)"]
        TwilioPhone["Standard Phone Call (Twilio / SIP)"]
    end

    subgraph AudioProcessing ["Audio Preprocessing & DSP"]
        DSP["Hardware Noise Suppression & AEC"]
        RMS["RMS Energy Gating (RMS > 480)"]
    end

    subgraph SpeechToText ["Speech-To-Text (STT)"]
        WebSTT["Web Speech API (en-IN / hi-IN)"]
        GroqWhisper["Groq Cloud Whisper-large-v3"]
        LocalWhisper["Faster-Whisper (Silero VAD)"]
    end

    subgraph LLMStreaming ["Intelligence Core"]
        GroqLPU["Groq Engine (openai/gpt-oss-120b)"]
        Tools["Dynamic Tool Dispatcher (Booking/Lead/FAQ)"]
        LocalOllama["Local Model (Qwen2.5-0.5B LoRA, integrated)"]
    end

    subgraph TextToSpeech ["Voice Synthesis (TTS)"]
        EdgeTTS["Microsoft Edge TTS (Swara female / Madhur male)"]
        PiperTTS["Piper Neural TTS (8kHz mu-law)"]
    end

    Browser --> DSP --> WebSTT --> GroqLPU
    TwilioPhone --> RMS --> GroqWhisper --> GroqLPU
    PhoneSIM --> WebSocketsBridge --> GroqLPU

    GroqLPU --> Tools --> GroqLPU
    GroqLPU --> EdgeTTS --> Browser
    GroqLPU --> PiperTTS --> TwilioPhone
```

---

## 📦 Subsystem Breakdown

### 1. Realtime Web Voice Agent (`realtime-voice-agent/`)
- **Frontend (`public/`):**
  - Card UI with clean responsive design and real-time conversation transcript.
  - Active DSP microphone stream (`echoCancellation: true`, `noiseSuppression: true`, `autoGainControl: true`).
  - Barge-in code: speaker buffer `AudioBufferSourceNode.stop(0)` se rokta hai. **Asal mic call par test pending hai.**
- **Backend (`src/`):**
  - Node.js Express server with native WebSockets.
  - `llm.service.js`: Streams completion chunks on punctuation pauses (`[.!?।\n]`) with `AbortController` cancellation.
  - `tts.service.js`: Cleans markdown and robotic symbols, synthesizes natural audio using Microsoft Edge TTS, auto-selecting Hindi or English voices.

### 2. Telephony Voice Agent (`voice-agents/`)
- **FastAPI Core (`server.py`):**
  - Handles Twilio voice webhooks: `/voice/menu`, `/voice/booking`, `/voice/support`, `/voice/lead`.
  - Real-time bidirectional WebSocket stream (`/media/{agent_name}`) transcoding 8kHz $\mu$-law.
- **Brain Engine (`brain.py`):**
  - `CallBrain`: Maintains turn-taking state, conversational history, and barge-in detection.
  - Multi-tier STT: Groq Cloud `whisper-large-v3` + local Faster-Whisper with Silero VAD fallback.
  - Hallucination rejection blacklist against repetitive Whisper artifacts.
- **Agents & Tools (`agents.py`, `tools_impl.py`):**
  - **Booking Agent:** Checks available slots and writes confirmed bookings to `data/bookings.json`.
  - **Support Agent:** Searches knowledge base in `data/faq.md` or logs callbacks to `data/leads.csv`.
  - **Lead Agent:** Collects client needs, budget, and timeline, writing qualified entries to `data/leads.csv`.

### 3. Android Physical SIM Bridge (`android-bridge-source/`) — SOURCE ONLY, APK pending
- **Android InCallService (`VoiceAgentCallService.kt`):**
  - Android default dialer framework (InCallService) se judne ka source code hai.
  - **APK build aur asal SIM call test abhi nahi hua** — ye design hai, sabit feature nahi.
- **WebSocket Manager (`WebSocketManager.kt`):**
  - PCM audio WebSocket se voice agent server tak bhejne ka source hai. Carrier charge bachega ya nahi, ye APK test ke baad hi pata chalega.

---

## 🧠 Sales Intelligence & Datasets (60,000 English lines)

Kul **60,000 dataset lines** hain aur **sab English me hain** — inme Devanagari Hindi lines zero hain. Ek chhota Hinglish subset hai lekin uske jawab templated hain aur aksar objection se match nahi karte, isliye Hindi+Hinglish model in raw files par train nahi hua; uske liye alag hand-written Hindi+Hinglish examples bane the. Files `realtime-voice-agent/` me hain:

```
realtime-voice-agent/
├── sales_training_30000.jsonl     # 30,000 English lines (Alpaca + ChatML format)
├── topseller_10000_data.jsonl     # 10,000 Cross-Domain Top Seller Conversations
├── b2b_5000_data.jsonl            # 5,000 Enterprise B2B SPIN & Objection Dialogues
├── b2c_5000_data.jsonl            # 5,000 Retail B2C Price & Risk Dialogues
├── premium_sales_5000.jsonl       # 5,000 Multi-Turn Voice-Optimized Dialogues
├── nirvya_premium_chunk_1.jsonl   # 1,000 Nirvya Website Design & Automation Pitches
├── indian_1000_data.jsonl         # 1,000 Indian High-Energy Sales Scripts
├── aggressors_1000_data.jsonl     # 1,000 Modern Aggressive Closing Scripts
├── titans_1000_data.jsonl         # 1,000 Western Sales Titans Scripts
└── mindset_1000_data.jsonl        # 1,000 Persuasion & Mindset Frameworks
```

### Research Playbooks Included:
- [`research_titans.md`](realtime-voice-agent/research_titans.md): Brian Tracy, Tom Hopkins, Jeffrey Gitomer, Oren Klaff, Neil Rackham.
- [`research_indian_legends.md`](realtime-voice-agent/research_indian_legends.md): Sonu Sharma, Harshvardhan Jain, Pushkar Raj Thakur, Rajiv Talreja, Sneh Desai.
- [`research_aggressors.md`](realtime-voice-agent/research_aggressors.md): Alex Hormozi ($100M Offers), Andy Elliott, Jeb Blount, Victor Antonio, Ed Mylett.
- [`research_mindset.md`](realtime-voice-agent/research_mindset.md): Tony Robbins, Sandeep Maheshwari, Santosh Nair, Deepak Bajaj, Les Brown.

---

## 🚀 Quick Start & Installation

### A. Real-Time Web Agent

1. Navigate to the web agent folder:
   ```bash
   cd realtime-voice-agent
   ```
2. Install dependencies:
   ```bash
   npm install
   ```
3. Configure your `.env` file (copy from `.env.example`):
   ```env
   PORT=3000
   GROQ_API_KEY=gsk_your_groq_api_key_here
   GROQ_MODEL=openai/gpt-oss-120b
   TTS_VOICE=hi-IN-SwaraNeural
   ```
   - `GROQ_MODEL=openai/gpt-oss-120b` zaroor rakho — purana
     `llama-3.3-70b` model Groq par band ho chuka hai, wo rakha to
     jawab nahi aayega.
   - Node.js chahiye (`npm install` ke liye); repo me Node version
     pin nahi hai.
   - `TTS_VOICE=hi-IN-SwaraNeural` = female Hindi voice (current default).
     Male Hindi voice chahiye to `TTS_VOICE=hi-IN-MadhurNeural` rakho.
   - Apni `GROQ_API_KEY` sirf apni `.env` me rakho, kahin share/commit mat karo.
   - Hindi jawab ke liye `.env` ke `SYSTEM_PROMPT` me likho ki agent hamesha
     Hindi (Devanagari) me 1-2 chhote sentences me jawab de, warna English
     text Hindi awaz me sunai dega.
4. Start the server:
   ```bash
   npm start
   ```
5. Open your browser at `http://localhost:3000` and click **Start Call**. **Note:** server boot test hua hai, asal Hindi mic call ka test abhi pending hai — pehli baar chalane par mic permission aur awaz dhyaan se check karo.

---

### B. Telephony Agent (phone agent)

1. Folder me jao, virtual environment banao aur basic dependencies lagao:
   ```bash
   cd voice-agents
   python -m venv .venv
   # Windows: .venv\Scripts\activate   |   Linux/Mac: source .venv/bin/activate
   pip install -r requirements.txt
   ```
   (Shortcut: `./start.sh` pehli baar `.env` bana kar ruk jata hai aur
   dependencies bhi laga deta hai — lekin local model / own voice ke
   extra requirements alag se lagane padenge, neeche dekho.)
2. **Hindi voice download karo** (Priyamvada female, ~61 MB — repo me nahi hoti):
   ```bash
   python download_voice.py
   ```
   Ye `voices/hi_IN.onnx` aur `voices/hi_IN.onnx.json` bana dega.
3. **Local Hindi+Hinglish model lagao** (bina Groq API ke jawab dene ke liye):
   ```bash
   pip install -r requirements-local.txt
   ```
   Phir trained-model zip se **dono** file is jagah rakho:
   ```
   voice-agents/model/hindi-hinglish-lora/adapter_model.safetensors
   voice-agents/model/hindi-hinglish-lora/tokenizer.json
   ```
   (Adapter binary GitHub repo me nahi hai, isliye zip se rakhna padta hai.
   `adapter_config.json` repo me pehle se hai. `tokenizer.json` bhool gaye
   to local model load nahi hoga — code teeno file check karta hai.
   Dhyaan: chalta sirf 0.5B model hai; 1.5B trained hai par integrated
   nahi, 3B pack alag se chalana hai.)
4. **Apni awaz (own voice clone) — optional:**
   ```bash
   pip install -r requirements-own-voice.txt
   ```
   Apni saaf, loud reference recording (20-30 second, background clean) is
   jagah rakho:
   ```
   voice-agents/voices/nishant_reference.wav
   ```
   Ye file personal hai, `.gitignore` me hai — commit mat karo.
   **Speed warning:** clone CPU par 1-2 minute per line leta hai, isliye
   live call me ye abhi kaam nahi karega; ye sirf test/pre-render ke
   liye hai. Quality par final verdict abhi pending hai.
5. `.env` banao (`.env.example` copy karke) aur settings rakho:
   ```env
   LLM_PROVIDER=local
   TTS_PROVIDER=own
   VOICE_GENDER=male
   GROQ_MODEL=openai/gpt-oss-120b
   ```
   - `GROQ_MODEL=openai/gpt-oss-120b` rakho — purana `llama-3.3-70b`
     band ho chuka hai (Groq mode me ye galat rakha to jawab nahi aayega).
   - `LLM_PROVIDER=local` = trained Hindi+Hinglish model. Booking/support
     tools chahiye to `LLM_PROVIDER=groq` rakho aur apni `GROQ_API_KEY` dalo.
   - `TTS_PROVIDER=own` = apni awaz ka clone (reference recording chahiye).
     `TTS_PROVIDER=piper` = Priyamvada female Hindi voice.
   - `VOICE_GENDER=male` = jawab male grammar me ("samajh sakta hu").
     Priyamvada voice ke saath `VOICE_GENDER=female` rakho.
   - Twilio live call ke liye `PUBLIC_DOMAIN`, `TWILIO_ACCOUNT_SID` aur
     `TWILIO_AUTH_TOKEN` bhi apni `.env` me dalo (kabhi commit mat karo).
6. Server chalao:
   ```bash
   python server.py
   ```

> **Status sach me:** phone agent ki voice aur local model sandbox me
> end-to-end test hue hain. Asli Twilio phone call aur apni machine par
> poora run abhi pending hai.

---

## 🎓 Model Fine-Tuning Guide (Colab + Unsloth)

> **Note:** Ye ek generic guide hai English dataset par. Asal Hindi+Hinglish model is guide se nahi bana tha — wo alag hand-written Hindi+Hinglish data par 0.5B LoRA hai (1.5B trained, integrated nahi; 3B Colab pack alag ready hai). GGUF/Ollama wala rasta is repo me integrated nahi hai.

To train your own local open-weight model on `sales_training_30000.jsonl`:

1. Open a new notebook in [Google Colab](https://colab.research.google.com/) and enable the **free T4 GPU** (`Runtime > Change runtime type > T4`).
2. Install Unsloth:
   ```python
   !pip install "unsloth[colab-new] @ git+https://github.com/unslothai/unsloth.git"
   !pip install --no-deps "xformers<0.0.29" trl peft accelerate bitsandbytes
   ```
3. Load base model (`Qwen2.5-3B-Instruct` or `Llama-3.1-8B-Instruct`):
   ```python
   from unsloth import FastLanguageModel
   model, tokenizer = FastLanguageModel.from_pretrained(
       model_name = "unsloth/Qwen2.5-3B-Instruct",
       max_seq_length = 2048,
       load_in_4bit = True,
   )
   model = FastLanguageModel.get_peft_model(model, r = 16)
   ```
4. Upload `sales_training_30000.jsonl` and train via `SFTTrainer`.
5. Export to GGUF for Ollama:
   ```python
   model.save_pretrained_gguf("my_sales_model", tokenizer, quantization_method = "q4_k_m")
   ```

---

## 📂 Repository Directory Structure

```text
salesagent/  (repo root)
├── README.md                      # Comprehensive project documentation
├── .gitignore                     # Git ignore rules for node_modules, .env, and large binaries
├── android-bridge-source/         # Android SIM bridge — SOURCE ONLY, APK pending
│   ├── AndroidManifest.xml
│   ├── dependencies.gradle
│   ├── MainActivity.kt
│   ├── VoiceAgentCallService.kt
│   └── WebSocketManager.kt
├── realtime-voice-agent/          # Duplex WebSocket Voice Agent
│   ├── .env.example
│   ├── package.json
│   ├── sales_training_30000.jsonl # 30,000 English lines (kul dataset 60,000 English)
│   ├── topseller_10000_data.jsonl
│   ├── b2b_5000_data.jsonl
│   ├── b2c_5000_data.jsonl
│   ├── premium_sales_5000.jsonl
│   ├── nirvya_premium_chunk_1.jsonl
│   ├── indian_1000_data.jsonl
│   ├── aggressors_1000_data.jsonl
│   ├── titans_1000_data.jsonl
│   ├── mindset_1000_data.jsonl
│   ├── research_*.md             # 4 sales psychology research playbooks
│   ├── public/
│   │   ├── index.html            # WebRTC audio frontend UI
│   │   └── app.js                # Web Audio DSP, barge-in cut-off, & STT
│   └── src/
│       ├── server.js             # Express & WebSocket server
│       ├── config/env.js         # Environment configuration
│       └── services/
│           ├── llm.service.js    # Groq LPU low-latency sentence streamer
│           └── tts.service.js    # Edge-TTS synthesizer with auto-Hindi/English
└── voice-agents/                  # Telephony & Tool-Calling Voice Agent
    ├── .env.example
    ├── requirements.txt
    ├── requirements-local.txt     # local model ke liye
    ├── requirements-own-voice.txt # apni awaz clone ke liye
    ├── download_voice.py          # Priyamvada voice download
    ├── local_model.py             # trained Hindi+Hinglish model
    ├── own_voice.py               # apni awaz clone + pronunciation
    ├── server.py                 # FastAPI Twilio media stream gateway
    ├── brain.py                  # CallBrain, RMS noise filter, & Whisper STT
    ├── agents.py                 # Booking, Support, & Lead agent prompts
    ├── tools_impl.py             # Slot checker, booking, lead CSV, and FAQ tools
    ├── smoke_test.py             # tool validation smoke test
    ├── demo_booking.py           # Interactive booking agent CLI
    ├── demo_support.py           # Interactive support agent CLI
    ├── demo_lead.py              # Interactive lead qualification CLI
    ├── model/hindi-hinglish-lora/ # adapter_config.json repo me; safetensors + tokenizer.json zip se
    ├── voices/                    # repo me NAHI hai — hi_IN.onnx download se, nishant_reference.wav personal
    └── data/
        ├── bookings.json         # booking data (gitignore pattern hai, par file abhi tracked hai — neeche warning)
        ├── faq.md                # Knowledge base articles
        ├── leads.csv             # lead entries (gitignore pattern hai, par file abhi tracked hai — neeche warning)
        └── slots.json            # Available appointment schedule

> **⚠️ PII warning:** `data/leads.csv` aur `data/bookings.json` par
> `.gitignore` pattern laga hai, lekin dono file pehle se git me
> **tracked** hain — tracked file ko gitignore nahi rokta. Matlab agent
> inme asal customer data likhega to wo commit me ja sakta hai. Asal
> istemal se pehle `git rm --cached voice-agents/data/leads.csv
> voice-agents/data/bookings.json` karke untrack karna hoga (file
> disk par rahegi). Abhi dono lagbhag khaali hain.
```

---

## 📄 License & Credits

- **License: is repo me koi `LICENSE` file nahi hai.** Matlab code ke istemal/baantne ki koi likhit permission abhi nahi di gayi hai — license jodna repo malik ka faisla hai.
- Built with [Groq Cloud LPU](https://groq.com/), [Microsoft Edge TTS](https://github.com/rany2/msedge-tts), [Faster-Whisper](https://github.com/SYSTRAN/faster-whisper), and [FastAPI](https://fastapi.tiangolo.com/).
- Dataset architecture and sales psychology frameworks synthesized from proven enterprise closing methodologies.
