import express from 'express';
import { WebSocketServer } from 'ws';
import http from 'http';
import path from 'path';
import { fileURLToPath } from 'url';
import { config } from './config/env.js';
import { getLLMStream } from './services/llm.service.js';
import { generateTTSBuffer, ALLOWED_VOICES } from './services/tts.service.js';

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);

const app = express();
const server = http.createServer(app);
const wss = new WebSocketServer({ server, maxPayload: 64 * 1024 }); // 64 KB cap

// Serve static frontend
app.use(express.static(path.join(__dirname, '../public')));

wss.on('connection', (ws) => {
    console.log('[WebSocket] Client connected for real-time voice streaming');
    let conversationHistory = [];
    let currentAbortController = null;
    let messageTimes = []; // per-connection rate limit ke liye

    const sendError = (message) => {
        if (ws.readyState === ws.OPEN) {
            ws.send(JSON.stringify({ type: 'error', message }));
        }
    };

    ws.on('message', async (message) => {
        try {
            const data = JSON.parse(message.toString());

            // Handle barge-in interrupt signal
            if (data.type === 'user_interrupt') {
                if (currentAbortController) {
                    console.log('[WebSocket] User interrupted agent - aborting ongoing generation');
                    currentAbortController.abort();
                    currentAbortController = null;
                }
                return;
            }

            // Client sends transcribed text (STT done on client with noise suppression)
            if (data.type === 'user_speech') {
                // Rate limit: ek connection se 60 second me max 20 messages
                const now = Date.now();
                messageTimes = messageTimes.filter((t) => now - t < 60_000);
                if (messageTimes.length >= 20) {
                    sendError('Bahut zyada messages aa rahe hain, thoda ruk kar bolo.');
                    return;
                }
                messageTimes.push(now);

                const text = String(data.text || '').trim().slice(0, 500); // 500 char cap
                if (!text || text.length < 2) return;

                // Voice allowlist: bahar ki voice ignore, language se auto-detect hoga
                const voice = ALLOWED_VOICES.has(data.voice) ? data.voice : null;

                if (config.DEBUG_TRANSCRIPT) {
                    console.log('[User Speech]:', text);
                }

                // Cancel any previous in-flight generation
                if (currentAbortController) {
                    currentAbortController.abort();
                }
                currentAbortController = new AbortController();
                const signal = currentAbortController.signal;

                conversationHistory.push({ role: 'user', content: text });

                // Keep history compact for fast context and low token latency
                if (conversationHistory.length > 20) {
                    conversationHistory = conversationHistory.slice(conversationHistory.length - 20);
                }

                // Stream LLM response
                const llmStream = getLLMStream(conversationHistory, signal);
                let assistantResponse = "";

                for await (const sentence of llmStream) {
                    if (signal.aborted || ws.readyState !== ws.OPEN) {
                        break;
                    }

                    if (config.DEBUG_TRANSCRIPT) {
                        console.log('[Agent sentence]:', sentence);
                    }
                    assistantResponse += sentence + " ";

                    // Generate audio for this sentence with natural voice
                    const audioBuffer = await generateTTSBuffer(sentence, voice);
                    if (audioBuffer && ws.readyState === ws.OPEN && !signal.aborted) {
                        ws.send(audioBuffer);
                    }
                }

                if (!signal.aborted && ws.readyState === ws.OPEN) {
                    const fullReply = assistantResponse.trim();
                    if (fullReply) {
                        conversationHistory.push({ role: 'assistant', content: fullReply });
                    }
                    // Signal that agent response audio chunks are done
                    ws.send(JSON.stringify({ type: 'agent_response_end', text: fullReply }));
                }
            }
        } catch (error) {
            console.error('[WebSocket] Message handling error:', error?.message || error);
            sendError('Kuch gadbad ho gayi, dobara boliye.');
        }
    });

    ws.on('close', () => {
        if (currentAbortController) {
            currentAbortController.abort();
        }
        console.log('[WebSocket] Client disconnected');
    });

    ws.on('error', (err) => {
        console.error('[WebSocket] Socket error:', err?.message || err);
    });
});

server.listen(config.PORT, config.HOST, () => {
    console.log(`====================================================`);
    console.log(`Real-Time Voice Agent running at http://${config.HOST}:${config.PORT}`);
    console.log(`WebSocket server active on ws://${config.HOST}:${config.PORT}`);
    console.log(`====================================================`);
});
