const talkBtn = document.getElementById('talkBtn');
const statusDiv = document.getElementById('status');
const chatLog = document.getElementById('chatLog');

let ws = null;
let isCallActive = false;
let isStartingCall = false;
let reconnectAttempts = 0;
let reconnectTimer = null;
let recognition = null;
let recognitionRestartAttempts = 0;
let recognitionRestartTimer = null;
let recognitionStartedAt = 0;
let audioQueue = [];
let isPlaying = false;
let currentSource = null;
let micMediaStream = null;
let audioContext = null;

// Ensure AudioContext is initialized
function getAudioContext() {
    if (!audioContext) {
        audioContext = new (window.AudioContext || window.webkitAudioContext)();
    }
    if (audioContext.state === 'suspended') {
        audioContext.resume();
    }
    return audioContext;
}

function scheduleReconnect() {
    if (reconnectTimer) return;
    reconnectAttempts += 1;
    // 1s, 2s, 4s, 8s... max 30s; halka jitter taaki sab client ek saath na aayein.
    const baseDelay = Math.min(1000 * (2 ** (reconnectAttempts - 1)), 30_000);
    const delay = baseDelay + Math.floor(Math.random() * 250);
    statusDiv.innerText = `Disconnected. ${Math.ceil(delay / 1000)} second me reconnect hoga...`;
    reconnectTimer = setTimeout(() => {
        reconnectTimer = null;
        connectWebSocket();
    }, delay);
}

// Connect WebSocket with exponential-backoff auto-reconnect
function connectWebSocket() {
    if (ws && (ws.readyState === WebSocket.OPEN || ws.readyState === WebSocket.CONNECTING)) {
        return;
    }

    const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
    ws = new WebSocket(`${protocol}//${window.location.host}`);

    ws.onopen = () => {
        console.log('[WebSocket] Connected');
        reconnectAttempts = 0;
        if (!isCallActive && !isStartingCall) {
            statusDiv.innerText = "Connected to Server. Ready to call.";
        }
    };

    ws.onmessage = async (event) => {
        if (event.data instanceof Blob) {
            // Received audio chunk (Edge TTS MP3)
            const arrayBuffer = await event.data.arrayBuffer();
            if (audioQueue.length >= 50) audioQueue.shift();
            audioQueue.push(arrayBuffer);
            playNextAudio();
        } else {
            try {
                const data = JSON.parse(event.data);
                if (data.type === 'error') {
                    statusDiv.innerText = data.message || 'Kuch gadbad ho gayi, dobara boliye.';
                } else if (data.type === 'agent_response_end') {
                    if (isCallActive) {
                        statusDiv.innerText = "Agent finished. Listening to you...";
                    }
                    if (data.text) {
                        appendLog("Agent", data.text);
                    }
                }
            } catch (e) {
                console.error('[WebSocket] Failed to parse message:', e);
            }
        }
    };

    ws.onclose = () => {
        console.log('[WebSocket] Disconnected');
        ws = null;
        scheduleReconnect();
    };

    ws.onerror = (err) => {
        console.error('[WebSocket] Error:', err);
        // onclose ke baad hi reconnect schedule hoga; yahan duplicate timer nahi.
    };
}

// Stop currently playing audio immediately (barge-in support)
function stopCurrentAudio() {
    if (currentSource) {
        try {
            currentSource.onended = null;
            currentSource.stop(0);
            currentSource.disconnect();
        } catch (e) {}
        currentSource = null;
    }
    audioQueue = [];
    isPlaying = false;
}

// Play audio chunks sequentially
async function playNextAudio() {
    if (isPlaying || audioQueue.length === 0) return;
    isPlaying = true;
    const arrayBuffer = audioQueue.shift();

    try {
        const ctx = getAudioContext();
        const audioBuffer = await ctx.decodeAudioData(arrayBuffer.slice(0));
        const source = ctx.createBufferSource();
        source.buffer = audioBuffer;
        source.connect(ctx.destination);

        currentSource = source;

        source.onended = () => {
            currentSource = null;
            isPlaying = false;
            playNextAudio();
        };

        source.start(0);
    } catch (e) {
        console.error("[Audio] Playback decode error:", e);
        currentSource = null;
        isPlaying = false;
        playNextAudio();
    }
}

// Initialize Speech Recognition with Hardware DSP & Ambient Noise Filters
async function startAudioSession() {
    const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (!SpeechRecognition) {
        statusDiv.innerText = "Is browser me speech recognition support nahi hai. Google Chrome ya Microsoft Edge use karo.";
        return false;
    }
    if (!navigator.mediaDevices?.getUserMedia) {
        statusDiv.innerText = "Microphone access available nahi hai. Secure page (HTTPS/localhost) par Chrome ya Edge use karo.";
        return false;
    }

    try {
        // Activate WebRTC MediaStream with DSP: Hardware Echo Cancellation & Noise Suppression
        micMediaStream = await navigator.mediaDevices.getUserMedia({
            audio: {
                echoCancellation: true,
                noiseSuppression: true,
                autoGainControl: true,
                channelCount: 1,
            }
        });
        console.log('[Audio] Hardware Noise Suppression and Echo Cancellation active');
    } catch (err) {
        console.warn('[Audio] Microphone access failed:', err?.name || err?.message || err);
        if (err?.name === 'NotAllowedError' || err?.name === 'SecurityError') {
            statusDiv.innerText = "Microphone permission denied. Browser settings me mic allow karke dobara Start Call dabao.";
        } else if (err?.name === 'NotFoundError' || err?.name === 'OverconstrainedError') {
            statusDiv.innerText = "Microphone nahi mila. Mic connect karke dobara try karo.";
        } else {
            statusDiv.innerText = "Microphone start nahi ho paya. Dobara try karo.";
        }
        return false;
    }

    recognition = new SpeechRecognition();
    recognition.continuous = true;
    recognition.interimResults = true;
    // 'hi-IN' default: Hindi/Hinglish sahi pehchanta hai (customer zyada tar Hindi bolta hai)
    recognition.lang = 'hi-IN';
    recognition.maxAlternatives = 1;

    let finalTranscript = '';
    const activeRecognition = recognition;

    recognition.onstart = () => {
        recognitionStartedAt = Date.now();
    };

    recognition.onspeechstart = () => {
        // Instant barge-in: If user starts speaking while agent is talking, cut off agent audio immediately
        if (isPlaying || audioQueue.length > 0) {
            console.log('[Barge-In] User spoke while agent was talking - cutting agent audio');
            stopCurrentAudio();
            if (ws && ws.readyState === WebSocket.OPEN) {
                ws.send(JSON.stringify({ type: 'user_interrupt' }));
            }
        }
    };

    recognition.onresult = (event) => {
        let interim = '';

        for (let i = event.resultIndex; i < event.results.length; ++i) {
            const result = event.results[i];
            const transcript = result[0].transcript.trim();

            // Filter out low-confidence hallucinations and background whispers
            if (result[0].confidence !== undefined && result[0].confidence > 0 && result[0].confidence < 0.35) {
                continue;
            }

            if (result.isFinal) {
                finalTranscript = finalTranscript ? `${finalTranscript} ${transcript}` : transcript;
            } else {
                interim += transcript;
            }
        }

        // Interrupt agent audio if intermediate speech detected
        if ((interim.length > 3 || finalTranscript.length > 2) && (isPlaying || audioQueue.length > 0)) {
            stopCurrentAudio();
            if (ws && ws.readyState === WebSocket.OPEN) {
                ws.send(JSON.stringify({ type: 'user_interrupt' }));
            }
        }

        if (finalTranscript.length > 1) {
            const spokenText = finalTranscript;
            finalTranscript = '';

            // Filter out common ambient noise artifacts / breath sounds
            const cleaned = spokenText.replace(/^(ah|um|uh|hmm|shh|psst)\b/gi, '').trim();
            if (cleaned.length < 2) return;

            appendLog("You", cleaned);
            statusDiv.innerText = "Thinking...";

            // Send clean speech to backend
            if (ws && ws.readyState === WebSocket.OPEN) {
                ws.send(JSON.stringify({
                    type: 'user_speech',
                    text: cleaned
                }));
            }
        }
    };

    recognition.onerror = (event) => {
        if (event.error === 'no-speech' || event.error === 'aborted') {
            // Normal silence/manual stop; onend delayed restart sambhalega.
            return;
        }
        console.warn("[Speech] Recognition notice:", event.error);
        if (event.error === 'not-allowed' || event.error === 'service-not-allowed') {
            endCall();
            statusDiv.innerText = "Microphone permission denied. Browser settings me mic allow karke dobara Start Call dabao.";
        } else if (event.error === 'audio-capture') {
            endCall();
            statusDiv.innerText = "Microphone nahi mila. Mic connect karke dobara Start Call dabao.";
        } else if (event.error === 'network') {
            statusDiv.innerText = "Speech service ka network atka hai, dobara try ho raha hai...";
        }
    };

    recognition.onend = () => {
        if (!isCallActive || recognition !== activeRecognition) return;

        // Turant restart se error loop/CPU spam hota hai. 500ms se shuru karke
        // exponential backoff, max 10 second. Lambi stable session ke baad reset.
        if (Date.now() - recognitionStartedAt > 5000) {
            recognitionRestartAttempts = 0;
        }
        recognitionRestartAttempts += 1;
        const delay = Math.min(
            500 * (2 ** (recognitionRestartAttempts - 1)),
            10_000,
        );
        clearTimeout(recognitionRestartTimer);
        recognitionRestartTimer = setTimeout(() => {
            recognitionRestartTimer = null;
            if (!isCallActive || recognition !== activeRecognition) return;
            try {
                activeRecognition.start();
            } catch (e) {
                console.warn('[Speech] Recognition restart failed:', e?.message || e);
            }
        }, delay);
    };

    try {
        recognition.start();
        return true;
    } catch (e) {
        console.error("[Speech] Start error:", e);
        return false;
    }
}

async function startCall() {
    if (isCallActive || isStartingCall) return;

    if (!ws || ws.readyState !== WebSocket.OPEN) {
        statusDiv.innerText = "Server se connection ready nahi hai. Connect hone par dobara Start Call dabao.";
        connectWebSocket();
        return;
    }

    isStartingCall = true;
    talkBtn.disabled = true;
    talkBtn.setAttribute('aria-pressed', 'true');
    statusDiv.innerText = "Microphone permission check ho raha hai...";

    try {
        getAudioContext();
        // Recognition onend isi flag ko dekhta hai; mic fail ho to rollback hoga.
        isCallActive = true;
        const started = await startAudioSession();
        if (started && (!ws || ws.readyState !== WebSocket.OPEN)) {
            endCall();
            statusDiv.innerText = "Server se connection toot gaya. Connect hone par dobara Start Call dabao.";
            connectWebSocket();
            return;
        }
        if (!started) {
            isCallActive = false;
            talkBtn.innerText = "Start Call";
            talkBtn.classList.remove('listening');
            talkBtn.setAttribute('aria-pressed', 'false');
            if (micMediaStream) {
                micMediaStream.getTracks().forEach(track => track.stop());
                micMediaStream = null;
            }
            recognition = null;
            return;
        }

        talkBtn.innerText = "End Call";
        talkBtn.classList.add('listening');
        statusDiv.innerText = "Listening... Speak naturally.";
    } catch (err) {
        console.error('[Call] Start failed:', err?.message || err);
        isCallActive = false;
        talkBtn.innerText = "Start Call";
        talkBtn.classList.remove('listening');
        talkBtn.setAttribute('aria-pressed', 'false');
        statusDiv.innerText = "Call start nahi ho payi. Dobara try karo.";
    } finally {
        isStartingCall = false;
        talkBtn.disabled = false;
    }
}

function endCall() {
    const wasActive = isCallActive;
    isCallActive = false;
    isStartingCall = false;
    talkBtn.disabled = false;
    talkBtn.innerText = "Start Call";
    talkBtn.classList.remove('listening');
    talkBtn.setAttribute('aria-pressed', 'false');
    if (wasActive) {
        statusDiv.innerText = "Call ended.";
    }

    stopCurrentAudio();
    clearTimeout(recognitionRestartTimer);
    recognitionRestartTimer = null;
    recognitionRestartAttempts = 0;

    if (recognition) {
        try {
            recognition.stop();
        } catch (e) {}
        recognition = null;
    }

    if (micMediaStream) {
        micMediaStream.getTracks().forEach(track => track.stop());
        micMediaStream = null;
    }

    if (ws && ws.readyState === WebSocket.OPEN) {
        ws.send(JSON.stringify({ type: 'user_interrupt' }));
    }
}

function appendLog(sender, text) {
    if (!text) return;
    chatLog.style.display = 'block';
    const div = document.createElement('div');
    const label = document.createElement('span');
    label.className = sender === 'You' ? 'user-txt' : 'agent-txt';
    label.textContent = sender + ':';
    div.appendChild(label);
    div.appendChild(document.createTextNode(' ' + text));
    div.style.marginBottom = "8px";
    chatLog.appendChild(div);
    while (chatLog.children.length > 100) chatLog.removeChild(chatLog.firstChild);
    chatLog.scrollTop = chatLog.scrollHeight;
}

talkBtn.addEventListener('click', () => {
    if (isCallActive) {
        endCall();
    } else {
        startCall();
    }
});

// Start connection on load
connectWebSocket();
