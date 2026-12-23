import { Groq } from 'groq-sdk';
import { config } from '../config/env.js';
import { cleanTextForSpeech } from './tts.service.js';

let groq = null;
try {
    if (config.GROQ_API_KEY && config.GROQ_API_KEY !== 'your_groq_api_key_here') {
        groq = new Groq({ apiKey: config.GROQ_API_KEY });
    }
} catch (e) {
    console.error('[LLM Service] Failed to initialize Groq SDK:', e.message);
}

/**
 * Clean chunk text to remove reasoning tokens or formatting
 */
function cleanChunk(text) {
    if (!text) return '';
    return text
        .replace(/<think>[\s\S]*?<\/think>/gi, '')
        .replace(/<thought>[\s\S]*?<\/thought>/gi, '')
        .replace(/<\/?(?:think|thought)(?:\s[^>]*)?>/gi, '')
        .replace(/\*\*/g, '')
        .replace(/[*#_~]/g, '');
}

const THINK_TAGS = ['think', 'thought'];
const SENTENCE_ABBREVIATIONS = new Set([
    'rs', 'mr', 'mrs', 'ms', 'dr', 'prof', 'sr', 'jr', 'st', 'vs', 'etc',
    'approx', 'fig', 'no', 'vol', 'pp', 'e.g', 'i.e', 'u.s', 'u.k',
]);

function partialTagSuffix(text, tags) {
    const lower = text.toLowerCase();
    let longest = '';
    for (const tag of tags) {
        for (let length = 1; length < tag.length; length += 1) {
            const suffix = tag.slice(0, length);
            if (lower.endsWith(suffix) && suffix.length > longest.length) {
                longest = text.slice(-suffix.length);
            }
        }
    }
    return longest;
}

function partialOpeningTagSuffix(text) {
    const index = text.lastIndexOf('<');
    if (index === -1) return '';
    const suffix = text.slice(index);
    const lower = suffix.toLowerCase();
    const couldBeOpening = THINK_TAGS.some((tag) => {
        const opening = `<${tag}`;
        return opening.startsWith(lower)
            || new RegExp(`^<${tag}(?:\\s[^>]*)?$`, 'i').test(suffix);
    });
    return couldBeOpening ? suffix : '';
}

/**
 * Stateful filter for reasoning tags that may be split across stream chunks.
 * Example: "<thi" + "nk>secret</thi" + "nk>Namaste" -> "Namaste".
 */
export function createThinkFilter() {
    let pending = '';
    let hiddenTag = null;

    return {
        push(delta) {
            pending += delta || '';
            let visible = '';

            while (pending) {
                if (hiddenTag) {
                    const closingTag = `</${hiddenTag}>`;
                    const closeIndex = pending.toLowerCase().indexOf(closingTag);
                    if (closeIndex === -1) {
                        // Sirf utna tail rakho jo agle chunk ke closing tag ko
                        // poora kar sakta hai; baaki reasoning text discard karo.
                        pending = partialTagSuffix(pending, [closingTag]);
                        break;
                    }
                    pending = pending.slice(closeIndex + closingTag.length);
                    hiddenTag = null;
                    continue;
                }

                const openingMatch = pending.match(/<(think|thought)(?:\s[^>]*)?>/i);
                if (!openingMatch) {
                    const partial = partialOpeningTagSuffix(pending);
                    visible += pending.slice(0, pending.length - partial.length);
                    pending = partial;
                    break;
                }

                visible += pending.slice(0, openingMatch.index);
                pending = pending.slice(openingMatch.index + openingMatch[0].length);
                hiddenTag = openingMatch[1].toLowerCase();
            }

            return visible;
        },
        flush() {
            // Adhoora think/thought block kabhi user tak nahi bhejna.
            const visible = hiddenTag ? '' : pending;
            pending = '';
            hiddenTag = null;
            return visible;
        },
    };
}

function isAbbreviationPeriod(text, periodIndex) {
    const before = text.slice(0, periodIndex);
    const match = before.match(/([A-Za-z]+(?:\.[A-Za-z]+)*)$/);
    if (!match) return false;
    const token = match[1].toLowerCase();
    return SENTENCE_ABBREVIATIONS.has(token) || /^[a-z]$/.test(token);
}

/**
 * Complete sentences nikalo, lekin decimals aur abbreviations par mat todo.
 * Streaming ke dauran buffer ke bilkul end wala punctuation agle chunk tak
 * roka jata hai, taaki "3." + "5" ya "Rs." + " 4,999" galat na toote.
 */
export function extractCompleteSentences(buffer, flush = false) {
    const sentences = [];
    let start = 0;

    for (let i = 0; i < buffer.length; i += 1) {
        const char = buffer[i];
        if (!'.!?।\n'.includes(char)) continue;

        let end = i + 1;
        if (char === '.') {
            // Ellipsis ko ek hi boundary maano.
            while (end < buffer.length && buffer[end] === '.') end += 1;
            const isEllipsis = end - i > 1;
            const previous = buffer[i - 1] || '';
            const next = buffer[end] || '';

            if (!isEllipsis && /\d/.test(previous) && /\d/.test(next)) continue;
            if (!isEllipsis && isAbbreviationPeriod(buffer, i)) continue;
            i = end - 1;
        }

        // Closing quote/bracket sentence ke saath rakho.
        while (end < buffer.length && '"\'”’)]'.includes(buffer[end])) end += 1;

        const next = buffer[end] || '';
        // Sirf '.' ko agle chunk ka intezaar chahiye (decimal/abbreviation
        // ambiguity); ! ? । aur newline buffer-end par bhi pakke boundary hain.
        const hasBoundaryAfter = end >= buffer.length
            ? flush || char !== '.'
            : /\s/.test(next) || char === '।' || char === '\n';
        if (!hasBoundaryAfter) continue;

        const sentence = buffer.slice(start, end).trim();
        if (sentence) sentences.push(sentence);
        start = end;
        i = end - 1;
    }

    const remainder = flush ? '' : buffer.slice(start);
    if (flush) {
        const sentence = buffer.slice(start).trim();
        if (sentence) sentences.push(sentence);
    }
    return { sentences, remainder };
}

/**
 * Stream LLM completions chunk by chunk, splitting on sentence boundaries.
 * Supports cancellation via abortSignal.
 */
export async function* getLLMStream(messages, abortSignal = null) {
    if (!groq) {
        yield "API key is missing. Please set GROQ_API_KEY in the environment variables.";
        return;
    }

    const candidateModels = [...new Set([
        config.GROQ_MODEL || 'llama-3.3-70b-versatile',
        'llama-3.3-70b-versatile',
        'openai/gpt-oss-120b',
        'openai/gpt-oss-20b'
    ])];

    let completion = null;
    let selectedModel = candidateModels[0];

    for (const model of candidateModels) {
        if (abortSignal?.aborted) return;
        try {
            const reqOptions = (abortSignal && abortSignal instanceof AbortSignal) ? { signal: abortSignal } : undefined;
            // Hindi/Devanagari jawab beech me na kate, isliye kam se kam 250.
            const maxTokens = model.includes('gpt-oss') ? 300 : 250;
            completion = await groq.chat.completions.create({
                messages: [
                    { role: "system", content: config.SYSTEM_PROMPT },
                    ...messages
                ],
                model: model,
                temperature: 0.6,
                max_tokens: maxTokens,
                stream: true,
            }, reqOptions);
            selectedModel = model;
            break;
        } catch (err) {
            if (abortSignal?.aborted) return;
            const status = err.status ?? err.statusCode ?? err.response?.status;
            console.warn(`[LLM Service] Model ${model} failed (status ${status ?? 'unknown'}):`, err.message);
            // 4xx = request/key/model ki galti, dusre model par retry bekaar hai
            if (status >= 400 && status < 500) break;
        }
    }

    if (!completion) {
        yield "I'm having trouble connecting to my brain right now.";
        return;
    }

    try {
        const thinkFilter = createThinkFilter();
        let sentenceBuffer = "";

        for await (const chunk of completion) {
            if (abortSignal?.aborted) {
                console.log('[LLM Service] Stream aborted by client barge-in');
                return;
            }

            const delta = chunk.choices[0]?.delta?.content || "";
            if (!delta) continue;

            sentenceBuffer += thinkFilter.push(delta);
            const extracted = extractCompleteSentences(sentenceBuffer);
            sentenceBuffer = extracted.remainder;

            for (const sentence of extracted.sentences) {
                const cleaned = cleanTextForSpeech(cleanChunk(sentence));
                if (cleaned.length > 0) {
                    yield cleaned;
                }
            }
        }

        sentenceBuffer += thinkFilter.flush();
        const extracted = extractCompleteSentences(sentenceBuffer, true);
        for (const sentence of extracted.sentences) {
            const cleaned = cleanTextForSpeech(cleanChunk(sentence));
            if (cleaned.length > 0) {
                yield cleaned;
            }
        }
    } catch (error) {
        if (abortSignal?.aborted) return;
        console.error("[LLM Service] Streaming Error:", error?.message || error);
        yield "I'm having a brief connection hitch, could you repeat that?";
    }
}
