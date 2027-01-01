import { MsEdgeTTS, OUTPUT_FORMAT } from 'msedge-tts';

/**
 * Clean text for natural speech output:
 * - Strip markdown formatting (**bold**, *italics*, # headers, backticks)
 * - Strip emojis and special characters that TTS might read aloud
 * - Normalize multiple spaces and punctuation
 */
export function cleanTextForSpeech(raw) {
    if (!raw) return '';
    return raw
        .replace(/\*\*(.*?)\*\*/g, '$1')
        .replace(/\*(.*?)\*/g, '$1')
        .replace(/`([^`]+)`/g, '$1')
        .replace(/#+\s*/g, '')
        .replace(/[\u{1F600}-\u{1F64F}\u{1F300}-\u{1F5FF}\u{1F680}-\u{1F6FF}\u{1F1E0}-\u{1F1FF}\u{2600}-\u{26FF}\u{2700}-\u{27BF}]/gu, '')
        .replace(/\[([^\]]+)\]\([^)]+\)/g, '$1')
        .replace(/\s+/g, ' ')
        .trim();
}

// Sirf ye voices allowed hain (client kuch bhi bhej de, bahar ki voice nahi chalegi)
export const ALLOWED_VOICES = new Set([
    'hi-IN-SwaraNeural',
    'hi-IN-MadhurNeural',
    'en-IN-NeerjaNeural',
    'en-IN-PrabhatNeural',
]);

// Roman Hinglish pehchanne wale shabd (English me aam taur par nahi aate)
const HINGLISH_WORDS = new Set([
    'hai', 'hain', 'aap', 'aapka', 'aapki', 'ji', 'kya', 'nahi', 'chahiye',
    'bohot', 'bahut', 'mehenga', 'mehngi', 'raha', 'rahi', 'kijiye', 'lijiye',
    'sakta', 'sakti', 'dunga', 'dungi', 'karunga', 'karungi', 'namaste',
    'bhai', 'sahab', 'kaise', 'kaisa', 'kyunki', 'lekin', 'abhi', 'shaam',
    'subah', 'baat', 'kaam', 'paisa', 'fayda', 'keemat', 'kisht', 'bharosa',
    'samajh', 'theek', 'bilkul', 'zaroor', 'dhanyavaad', 'shukriya',
]);

/**
 * Language detect karke male voice chuno:
 * Devanagari / Hinglish -> hi-IN-MadhurNeural, English -> en-IN-PrabhatNeural.
 * Client ne allowlist wali voice maangi ho to wahi use karo.
 */
function selectVoice(text, requestedVoice) {
    if (requestedVoice && ALLOWED_VOICES.has(requestedVoice)) return requestedVoice;
    if (/[\u0900-\u097F]/.test(text)) {
        return 'hi-IN-MadhurNeural';
    }
    const words = text.toLowerCase().match(/[a-z]+/g) || [];
    if (words.some((w) => HINGLISH_WORDS.has(w))) {
        return 'hi-IN-MadhurNeural';
    }
    return 'en-IN-PrabhatNeural';
}

const TTS_TIMEOUT_MS = 10_000;

/**
 * Generate audio buffer using Microsoft Edge TTS.
 * Poori operation (connect + synthesis + stream) par 10 second ki sakht
 * deadline hai, taaki ek atki hui TTS request poora turn na roke.
 */
export async function generateTTSBuffer(text, targetVoice = null) {
    const cleaned = cleanTextForSpeech(text);
    if (!cleaned) return null;

    const voice = selectVoice(cleaned, targetVoice);
    const tts = new MsEdgeTTS();
    let stream = null;
    let timeoutId = null;

    const operation = (async () => {
        // Always pass empty object `{}` as 3rd param to prevent voiceLocale undefined error in msedge-tts
        await tts.setMetadata(voice, OUTPUT_FORMAT.AUDIO_24KHZ_48KBITRATE_MONO_MP3, {});

        const result = await tts.toStream(cleaned);
        stream = result.audioStream;

        return await new Promise((resolve, reject) => {
            const chunks = [];
            let finished = false;

            const cleanup = () => {
                stream.off('data', onData);
                stream.off('end', onDone);
                stream.off('close', onDone);
                stream.off('error', onError);
            };
            const onData = (chunk) => chunks.push(chunk);
            const onDone = () => {
                if (finished) return;
                finished = true;
                cleanup();
                resolve(Buffer.concat(chunks));
            };
            const onError = (err) => {
                if (finished) return;
                finished = true;
                cleanup();
                reject(err);
            };

            stream.on('data', onData);
            stream.on('end', onDone);
            stream.on('close', onDone);
            stream.on('error', onError);
        });
    })();

    // Timeout ke baad operation late fail ho to unhandled rejection na bane.
    operation.catch(() => {});

    try {
        const buffer = await Promise.race([
            operation,
            new Promise((_, reject) => {
                timeoutId = setTimeout(() => {
                    try { stream?.destroy?.(new Error('TTS timeout')); } catch {}
                    try { tts.close?.(); } catch {}
                    reject(new Error(`TTS timed out after ${TTS_TIMEOUT_MS}ms`));
                }, TTS_TIMEOUT_MS);
            }),
        ]);
        return buffer && buffer.length > 0 ? buffer : null;
    } catch (error) {
        // Transcript log nahi karna; sirf error ki wajah kaafi hai.
        console.error('[TTS Service] Error generating audio:', error?.message || error);
        return null;
    } finally {
        if (timeoutId) clearTimeout(timeoutId);
        try { tts.close?.(); } catch {}
    }
}
